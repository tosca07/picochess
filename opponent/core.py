"""Coordinate the external session with PicoChess. Keep the local game separate."""


import chess
import chess.pgn

from board_position import board_fen_after_move
from dgt.api import Dgt, Event, Message
from dgt.util import ClockSide, EBoard, Mode, TimeMode
from timecontrol import TimeControl
from utilities import DispatchDgt
from .menu import ClockMenu
from .session import private_write, require

DEVICES = {"ser", "i2c", "web"}


class ExternalOpponent:
    def __init__(self, session, main, display):
        self.session = session
        self.main = main
        self.display = display
        self.state = main.state
        self.menu = self.state.dgtmenu
        self.physical = main.board_type != EBoard.NOEBOARD
        self.previous_clock = None
        self.clock_menu = ClockMenu(self)
        self.session.handler = self

    async def text(self, value, duration=20):
        await DispatchDgt.fire(self.state.dgttranslate.text("B%02d_default" % duration, value))

    async def restore_display(self):
        if self.session.correct:
            await self.text("Set pieces")
        else:
            await DispatchDgt.fire(Dgt.DISPLAY_TIME(force=True, wait=False, devs=DEVICES))

    async def enter(self):
        s = self.session
        state = self.state
        require(state.interaction_mode in (Mode.NORMAL, Mode.EXTERNAL)
                and state.variant == "chess" and not state.done_computer_fen
                and not state.position_checkpoint_restore_pending)
        self.clock_menu.stack.clear()
        self.previous_clock = self.display.time_control
        s.active = True
        self.main.shared["event_api"].suspend()
        self.main.shared["external_changed"]()
        self.main._invalidate_engine_search_results()
        state.user_move_revision += 1
        self.main.cancel_brain_hint_timer(resume_paused_clock=False)
        state.stop_fen_timer()
        if state.interaction_mode == Mode.NORMAL:
            await state.stop_clock()
        state.interaction_mode = Mode.EXTERNAL
        self.menu.set_mode(Mode.EXTERNAL)
        self.menu.enter_top_menu()
        await state.picotutor.set_analysis_enabled(False)
        stopped = await self.main.stop_search_with_outcome()
        if not stopped.analysis_stop_completed or stopped.engine_idle is False:
            if not s.busy:
                await self.leave()
            raise ValueError("Engine still busy")
        state.best_sent_depth.reset()
        self.display._reset_moves_and_score()
        await self.display.force_leds_off()
        await self.text("Recover" if s.syncing else "External")
        if s.syncing and s.selected in s.clients:
            await s.action("sync", {})

    async def leave(self):
        s = self.session
        require(s.active and not s.busy)
        await self.display.force_leds_off()
        self.display._reset_moves_and_score()
        self.display.time_control = self.previous_clock
        self.display._requested_clock_side = ClockSide.NONE
        await self.display._set_clock()
        self.menu.set_mode(Mode.NORMAL)
        self.menu.enter_top_menu()
        self.state.interaction_mode = Mode.NORMAL
        self.menu.set_dgt_fen("")
        s.snapshot = None
        s.active = False
        self.main.shared["event_api"].suspended = False
        await self.state.picotutor.set_analysis_enabled(True)
        await self.text("Normal")

    async def control(self, command, data):
        async with self.session.lock:
            if command == "enter":
                require(not self.session.active)
                await self.enter()
            elif command == "leave":
                await self.leave()
            else:
                if command == "move":
                    require(not self.physical and data["game_id"] == self.session.saved.get("game_id")
                            and data["revision"] == self.session.saved["revision"])
                await self.session.action(command, data)
                if command == "move":
                    await self.provisional()
                elif command == "search":
                    await self.text("Searching")
                else:
                    await self.text("Sent" if command != "select" else "Selected")

    async def event(self, event):
        s = self.session
        if isinstance(event, Event.SET_INTERACTION_MODE) and event.mode == Mode.EXTERNAL:
            try:
                await self.control("enter", {})
            except ValueError:
                self.menu.set_mode(self.state.interaction_mode)
                await self.text("Busy")
            return True
        if not s.active:
            return False
        if isinstance(event, (Event.EXIT, Event.REBOOT, Event.RESTART, Event.SHUTDOWN)):
            return False
        if isinstance(event, Event.FEN) and self.physical:
            async with s.lock:
                await self.scan(event.fen)
        elif isinstance(event, Event.SET_INTERACTION_MODE):
            self.menu.set_mode(Mode.EXTERNAL)
        return True

    async def scan(self, fen):
        s = self.session
        if not s.playing or s.pending:
            return
        if fen == s.board.board_fen():
            s.correct = False
            await self.display.force_leds_off()
            self.display.play_move = chess.Move.null()
            await DispatchDgt.fire(Dgt.DISPLAY_TIME(force=True, wait=False, devs=DEVICES))
            return
        if not s.correct and chess.COLOR_NAMES[s.board.turn] == s.snapshot["user_color"]:
            for move in s.board.legal_moves:
                if board_fen_after_move(s.board, move) == fen:
                    await s.action("move", dict(uci=move.uci()))
                    await self.provisional()
                    return
        await self.text("Set pieces")

    async def provisional(self):
        clock = self.session.clock()
        clock["running"] = chess.COLOR_NAMES[not self.session.board.turn]
        await self.set_clock(clock)

    async def set_clock(self, clock):
        times = {color: clock[chess.COLOR_NAMES[color] + "_ms"] / 1000 for color in chess.COLORS}
        self.display.time_control = TimeControl(mode=TimeMode.BLITZ, internal_time=times)
        side = ClockSide.NONE
        if clock["running"]:
            white = clock["running"] == "white"
            side = ClockSide.LEFT if white != self.menu.get_flip_board() else ClockSide.RIGHT
        self.display._requested_clock_side = side
        await self.display._set_clock(side=side)

    async def update(self, change):
        s = self.session
        if change != "clock":
            self.clock_menu.stack.clear()
        if change in ("disconnected", "cancelled"):
            await self.text("Offline" if s.syncing else "Cancelled")
            return
        data = s.snapshot
        await self.set_clock(s.clock())
        if change == "finished":
            await self.display.force_leds_off()
            await self.text(data["result"])
            return
        if data.get("draw_offer") and data["draw_offer"] != data["user_color"]:
            await self.text("Draw?")
        if s.pending:
            return
        s.correct = self.physical and self.menu.get_dgt_fen() != s.board.board_fen()
        if change == "position" and s.board.move_stack and data["user_color"] == chess.COLOR_NAMES[s.board.turn]:
            before = s.board.copy()
            move = before.pop()
            if s.correct:
                await self.display._process_computer_move(Message.COMPUTER_MOVE(
                    move=move, ponder=None, game=before, wait=False, is_user_move=False))
            if self.main.pico_talker:
                talker = self.main.pico_talker
                await talker.talk(talker.say_last_move(s.board.copy()), talker.COMPUTER)
        elif s.correct:
            await self.text("Set pieces")
        elif change == "position" and not s.board.move_stack:
            await self.text(data["user_color"].title())


def record_game(directory, board, data):
    game = chess.pgn.Game.from_board(board)
    game.headers.update(White=data["white"], Black=data["black"], Result=data["result"],
                        Event="Online game", Site=data["game_id"])
    control = data["time_control"]
    game.headers["TimeControl"] = "%d+%d" % (control["initial_ms"] // 1000, control["increment_ms"] // 1000)
    private_write(directory / (data["request"] + ".pgn"), str(game) + "\n")
