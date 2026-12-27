import json
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock

from tornado.testing import AsyncHTTPTestCase, gen_test
from tornado.web import Application
from tornado.websocket import websocket_connect

from opponent.session import Session
from opponent.socket import OpponentSocket


def registration(session):
    return dict(id="test", token=session.tokens["test"], menu=[dict(id="fast", label="5+0")])


def snapshot(session, moves, revision=1):
    return dict(game_id="one", request=session.saved["request"], revision=revision,
                status="playing", result=None, user_color="white", white="Alice", black="Bob",
                initial_fen="startpos", moves=moves, time_control=dict(initial_ms=300000, increment_ms=0),
                clock=dict(white_ms=300000, black_ms=300000, running="black" if len(moves) % 2 else "white"))


class TestSession(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        session = self.session = Session(["test"], directory.name)
        session.register(Mock(), registration(session))
        session.active = True
        await session.action("select", dict(id="test", selection="fast"))
        await session.action("search", {})
        await session.receive("test", "game_state", snapshot(session, []))

    async def test_clock_navigation_and_cancellation(self):
        from opponent.menu import ClockMenu
        s = self.session
        end = dict(snapshot(s, [], 2), status="finished", result="*")
        end["clock"]["running"] = None
        await s.receive("test", "game_state", end)
        handler = Mock(session=s, text=AsyncMock(), control=s.action)
        menu = ClockMenu(handler)
        s.update_menu("test", dict(menu=[dict(id="rated", label="Rated", items=[
            dict(id="slow", label="15+10")])]))
        for _ in range(5):
            await menu.button(4)
        self.assertEqual(s.saved["selection"], "slow")
        self.assertFalse(s.busy)
        for key in (4, 3, 4):
            await menu.button(key)
        self.assertEqual(s.phase, "searching")
        for key in (4, 4):
            await menu.button(key)
        self.assertTrue(s.busy)
        await s.receive("test", "cancelled", dict(request=s.saved["request"]))
        self.assertEqual(s.phase, "ready")

    async def test_confirmation(self):
        s = self.session
        await s.action("move", dict(uci="e2e4"))
        with self.assertRaises(ValueError):
            await s.action("move", dict(uci="e2e3"))
        self.assertEqual(s.board.ply(), 0)
        data = snapshot(s, ["e2e4", "e7e5"], 2)
        self.assertEqual(await s.receive("test", "game_state", data), "position")
        self.assertIsNone(s.pending)
        self.assertEqual(s.board.ply(), 2)
        self.assertIsNone(await s.receive("test", "game_state", data))

    async def test_recovery(self):
        s = self.session
        await s.action("move", dict(uci="e2e4"))
        restored = Session(["test"], s.directory)
        self.assertTrue(restored.syncing)
        self.assertEqual(restored.tokens, s.tokens)
        await restored.receive("test", "game_state", snapshot(s, ["e2e4"], 2))
        self.assertTrue(restored.playing)
        self.assertEqual(restored.board.ply(), 1)
        self.assertIsNone(restored.pending)

    async def test_invalid(self):
        s = self.session
        for changes in [dict(game_id="two"), dict(request="expired")]:
            self.assertIsNone(await s.receive("test", "game_state", dict(snapshot(s, [], 2), **changes)))
        for changes in [dict(moves=["0000"]), dict(moves=["e7e6"])]:
            with self.assertRaises(ValueError):
                await s.receive("test", "game_state", dict(snapshot(s, [], 2), **changes))
        self.assertEqual(s.saved["revision"], 1)

    async def test_draw(self):
        s = self.session
        await s.action("draw_offer", {})
        with self.assertRaises(ValueError):
            await s.action("draw_accept", {})
        await s.receive("test", "game_state", dict(snapshot(s, [], 2), draw_offer="black"))
        await s.action("draw_decline", {})
        await s.action("draw_accept", {})
        end = dict(snapshot(s, [], 3), result="1/2-1/2", status="finished")
        end["clock"]["running"] = None
        await s.receive("test", "game_state", end)
        self.assertFalse(s.busy)


class TestSocket(AsyncHTTPTestCase):
    def get_app(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.session = Session(["test"], directory.name)
        self.session.handler = Mock(update=AsyncMock())
        return Application([(r"/api/v1/opponent", OpponentSocket, dict(session=self.session))])

    @gen_test
    async def test_registration(self):
        url = self.get_url("/api/v1/opponent").replace("http:", "ws:")
        for valid in (False, True, True):
            socket = await websocket_connect(url)
            data = registration(self.session)
            if not valid:
                data["token"] = "wrong"
            duplicate = bool(self.session.clients)
            await socket.write_message(dict(version=1, event="opponent.register", data=data))
            reply = await socket.read_message()
            if valid and not duplicate:
                self.assertEqual(json.loads(reply)["event"], "opponent.registered")
                accepted = socket
            else:
                self.assertIsNone(reply)
                socket.close()
        accepted.close()

    @gen_test
    async def test_simulator_both_colours_and_reconnect(self):
        import asyncio
        from examples.event_api.opponent import Simulator

        session = self.session
        session.active = True
        session.tokens["simulator"] = "x" * 40
        peer = Simulator(session.tokens["simulator"], reject_first=True)
        url = self.get_url("/api/v1/opponent").replace("http:", "ws:")
        task = asyncio.create_task(peer.run(url))

        async def until(predicate):
            async with asyncio.timeout(4):
                while not predicate():
                    await asyncio.sleep(.01)

        try:
            await until(lambda: "simulator" in session.clients)
            for color in ("white", "black"):
                async with session.lock:
                    await session.action("select", dict(id="simulator", selection=color))
                    await session.action("search", {})
                await until(lambda: session.playing)
                self.assertEqual(session.board.ply(), int(color == "black"))
                if color == "white":
                    await session.action("move", dict(uci="e2e4"))
                    self.assertEqual(session.clock()["running"], "black")
                    await until(lambda: session.pending is None)
                    self.assertEqual(session.board.ply(), 0)
                    await session.action("move", dict(uci="e2e4"))
                    await until(lambda: session.board.ply() == 2)
                    peer.socket.close()
                    await until(lambda: session.syncing)
                    await until(lambda: session.playing)
                    self.assertEqual(session.board.ply(), 2)
                await session.action("resign", {})
                await until(lambda: session.phase == "finished")
            self.assertEqual(len(list(session.directory.glob("*.pgn"))), 2)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            peer.socket.close()


class TestBoard(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from opponent.core import ExternalOpponent
        from dgt.util import EBoard, Mode
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        session = self.session = Session(["test"], directory.name)
        session.register(Mock(), registration(session))
        main = Mock(board_type=EBoard.DGT, pico_talker=None)
        main.state.interaction_mode = Mode.NORMAL
        main.state.variant = "chess"
        main.state.done_computer_fen = None
        main.state.position_checkpoint_restore_pending = False
        main.state.user_move_revision = 0
        main.state.stop_clock = AsyncMock()
        main.state.picotutor.set_analysis_enabled = AsyncMock()
        main.stop_search_with_outcome = AsyncMock()
        main.shared = {"event_api": Mock(), "external_changed": Mock()}
        self.handler = ExternalOpponent(session, main, AsyncMock())
        self.handler.display._reset_moves_and_score = Mock()
        self.handler.text = AsyncMock()
        await self.handler.control("enter", {})
        await self.handler.control("select", dict(id="test", selection="fast"))
        await self.handler.control("search", {})
        self.handler.menu.get_dgt_fen.return_value = session.board.board_fen()
        await session.receive("test", "game_state", snapshot(session, []))
        await self.handler.update("position")

    async def test_physical_confirmation_and_reset(self):
        s = self.session
        board = s.board.copy()
        board.push_uci("e2e4")
        await self.handler.scan(board.board_fen())
        self.assertEqual(s.pending.uci(), "e2e4")
        self.assertEqual(s.board.ply(), 0)
        board.push_uci("e7e5")
        await self.handler.update(await s.receive("test", "game_state", snapshot(s, ["e2e4", "e7e5"], 2)))
        self.handler.display._process_computer_move.assert_awaited_once()
        ticks = self.handler.display._set_clock.await_count
        await self.handler.scan(board.board_fen())
        self.assertFalse(s.correct)
        self.assertEqual(ticks, self.handler.display._set_clock.await_count)
        await self.handler.scan(board.root().board_fen())
        self.assertEqual(s.board.ply(), 2)
        with self.assertRaises(ValueError):
            await self.handler.control("leave", {})

    async def test_slide_and_rejection(self):
        s = self.session
        board = s.board.copy()
        board.push_uci("e2e3")
        self.handler.menu.get_dgt_fen.return_value = board.board_fen()
        await self.handler.scan(board.board_fen())
        board = s.board.copy()
        board.push_uci("e2e4")
        await self.handler.scan(board.board_fen())
        self.assertEqual(s.pending.uci(), "e2e3")
        await self.handler.update(await s.receive("test", "game_state", dict(snapshot(s, [], 2), rejected=True)))
        self.assertTrue(s.correct)
        self.assertIsNone(s.pending)
        await self.handler.scan(s.board.board_fen())
        self.assertFalse(s.correct)


class TestWebControls(AsyncHTTPTestCase):
    def get_app(self):
        from server import WebServer
        from event_api import EventFeed
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.session = Session(["test"], directory.name)
        self.session.handler = Mock(physical=False, control=AsyncMock())
        self.feed = EventFeed()
        return WebServer().make_app("", "", "", {"event_api": self.feed, "opponents": self.session})

    @gen_test
    async def test_external_restrictions(self):
        from tornado.httpclient import HTTPClientError
        observer = self.get_url("/api/v1/events").replace("http:", "ws:")
        socket = await websocket_connect(observer)
        await socket.read_message()
        self.session.active = True
        self.feed.suspend()
        self.assertIsNone(await socket.read_message())
        socket.close()
        with self.assertRaises(HTTPClientError):
            await self.http_client.fetch(self.get_url("/api/v1/events"))
        for path, body in [("/book", None), ("/channel", "action=new_game"),
                           ("/channel", "action=picotutor&tutor=coach")]:
            with self.assertRaises(HTTPClientError) as error:
                await self.http_client.fetch(self.get_url(path), method="POST" if body else "GET", body=body)
            self.assertIn(error.exception.code, (403, 409))
        page = await self.http_client.fetch(self.get_url("/"))
        self.assertIn(b"External opponent", page.body)
        self.assertNotIn(b"stockfish", page.body)
        response = await self.http_client.fetch(self.get_url("/opponent"))
        self.assertNotIn(self.session.tokens["test"].encode(), response.body)
        self.assertTrue(json.loads(response.body)["active"])
