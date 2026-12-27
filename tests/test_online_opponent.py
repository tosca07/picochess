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
        for changes in [dict(moves=["0000"]), dict(moves=["e7e6"]), dict(game_id="two"), dict(request="expired")]:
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
        self.session.handler = AsyncMock()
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
        accepted.close()
