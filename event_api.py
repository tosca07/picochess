"""Experimental read-only PicoChess event protocol. All state belongs to the web loop."""

import asyncio
import json
from ipaddress import ip_address

from tornado.web import HTTPError
from tornado.websocket import WebSocketClosedError, WebSocketHandler

from dgt.api import Message
from pgn import ModeInfo, game_with_legal_pending_move


class EventFeed:
    """Translate display messages into public events, retaining state for late observers."""

    def __init__(self):
        self.suspended = False
        self.clients = set()
        self.sequence = 0
        self.game_id = 0
        self.position_id = 0
        self.board = None
        self.pending = None
        self.analysis = {}
        self.result = None

    def snapshot(self):
        board = self.board
        return {
            "fen": board.fen() if board is not None else None,
            "initial_fen": board.root().fen() if board is not None else None,
            "moves": [m.uci() for m in board.move_stack] if board is not None else [],
            "pending_move": self.pending.peek().uci() if self.pending else None,
            "analysis": self.analysis.copy(),
            "result": self.result,
        }

    def envelope(self, event, data):
        return {
            "version": 1,
            "event": event,
            "sequence": self.sequence,
            "game_id": self.game_id,
            "position_id": self.position_id,
            "data": data,
        }

    def emit(self, event, data):
        self.sequence += 1
        for client in tuple(self.clients):
            if client.topics is None or event in client.topics or event.split(".")[0] + ".*" in client.topics:
                client.send(self.envelope(event, data))

    def suspend(self):
        self.suspended = True
        for client in tuple(self.clients):
            client.close(1008, "External mode")
        self.clients.clear()
        self.analysis.clear()

    def publish(self, message, tutor):
        if self.suspended:
            return
        if isinstance(message, Message.WEB_ANALYSIS):
            self.update_analysis(message.analysis)
            return
        if isinstance(message, Message.COMPUTER_MOVE):
            if message.is_user_move:
                return
            announced = message.game.copy()
            announced.push(message.move)
            if self.pending is not None:
                if self.pending.fen() == announced.fen():
                    return
                self.emit("game.move_cancelled", {"uci": self.pending.peek().uci()})
            self.pending = announced
            self.emit("game.move_announced", {"uci": self.pending.peek().uci(), "fen": message.game.fen()})
            return
        if isinstance(message, Message.GAME_ENDS):
            board = message.game
            if self.pending is not None:
                board = game_with_legal_pending_move(board, self.pending.peek().uci(), ModeInfo.variant)
                self.pending = None
            if self.board is None or board.fen() != self.board.fen():
                self.position_id += 1
                self.board = board
                self.analysis.clear()
            self.result = message.result.name.lower()
            self.emit("game.ended", self.snapshot())
            return

        if isinstance(message, Message.STARTUP_INFO):
            board = message.info.get("game")
            if board is None:
                return
            event = "game.started"
        elif isinstance(message, Message.START_NEW_GAME):
            board = message.game
            event = "game.started" if message.newgame else "game.position_set"
        elif isinstance(message, (Message.TAKE_BACK, Message.ALTERNATIVE_MOVE, Message.SWITCH_SIDES)):
            board = message.game
            event = "game.takeback" if isinstance(message, Message.TAKE_BACK) else "game.position_set"
        elif isinstance(message, (Message.USER_MOVE_DONE, Message.REVIEW_MOVE_DONE)):
            board = message.game
            event = "game.move"
        elif isinstance(message, Message.COMPUTER_MOVE_DONE) and self.pending is not None:
            board = self.pending
            event = "game.move"
        else:
            return

        if self.pending is not None and event != "game.move":
            self.emit("game.move_cancelled", {"uci": self.pending.peek().uci()})
        if event == "game.started":
            self.game_id += 1
        self.position_id += 1
        self.pending = None
        self.result = None
        self.board = board
        self.analysis.clear()
        if event == "game.move" and not board.move_stack:
            event = "game.position_set"
        if event != "game.move":
            self.emit(event, self.snapshot())
            return

        before = board.copy(stack=1)
        move = before.pop()
        self.emit("game.move", {
            "uci": move.uci(), "san": before.san(move), "fen_before": before.fen(), "fen": board.fen(),
            "opening": ModeInfo.opening_name or None, "eco": ModeInfo.opening_eco or None,
        })
        if tutor and self.clients:
            verdict = tutor.get_eval_moves().get((board.ply(), move, board.turn))
            if verdict:
                self.emit("tutor.evaluation", {
                    "uci": move.uci(), "nag": verdict["nag"], "depth": verdict.get("depth"),
                    "centipawn_loss": verdict.get("CPL"), "best_move_san": verdict.get("best_move"),
                })

    def update_analysis(self, payload):
        if not payload or payload.get("clear"):
            source = (payload or {}).get("source")
            if source:
                self.analysis.pop(source, None)
            else:
                self.analysis.clear()
            self.emit("analysis.cleared", {"source": source})
            return
        source = payload["source"]
        lines = [
            {"depth": line.get("depth"), "score_cp": None if line.get("mate") else line.get("score"),
             "mate": line.get("mate") or None, "pv_san": line.get("pv", [])}
            for line in payload.get("lines") or [payload]
        ]
        data = {"source": source, "fen": payload["fen"], "score_pov": "white", "lines": lines}
        self.analysis[source] = data
        self.emit("analysis.updated", data)


class ObserverSocket(WebSocketHandler):
    """Each observer has a bounded queue and one in-flight write."""

    def initialize(self, feed):
        self.feed = feed
        self.topics = None
        self.queue = asyncio.Queue(maxsize=32)
        self.writer = None

    def prepare(self):
        if self.feed.suspended:
            raise HTTPError(403)
        if not ip_address(self.request.remote_ip).is_loopback or self.request.host_name not in (
            "localhost", "127.0.0.1", "::1", "[::1]"
        ):
            raise HTTPError(403)

    def open(self):
        if self.feed.suspended:
            self.close(1008, "External mode")
            return
        self.feed.clients.add(self)
        self.send(self.feed.envelope("state.snapshot", self.feed.snapshot()))
        self.writer = asyncio.create_task(self.write_events())

    def send(self, event):
        try:
            self.queue.put_nowait(event)
        except asyncio.QueueFull:
            self.feed.clients.discard(self)
            self.close(1013, "Reconnect for a fresh snapshot")

    async def write_events(self):
        try:
            while True:
                await self.write_message(await self.queue.get())
        except WebSocketClosedError:
            pass
        finally:
            self.feed.clients.discard(self)

    def on_message(self, message):
        try:
            request = json.loads(message)
            if isinstance(request, dict) and request.get("action") == "subscribe":
                topics = request.get("topics")
                if isinstance(topics, list) and all(isinstance(topic, str) for topic in topics):
                    self.topics = set(topics)
                    self.send(self.feed.envelope("state.snapshot", self.feed.snapshot()))
                    return
        except ValueError:
            pass
        self.close(1008, "Expected a subscription")

    def on_close(self):
        self.feed.clients.discard(self)
        if self.writer:
            self.writer.cancel()
