"""Loopback test peer for PicoChess's External mode. No account or network platform."""

import argparse
import asyncio
import json
from pathlib import Path
import random
import time

import chess
from tornado.websocket import WebSocketClosedError, websocket_connect


class Simulator:
    def __init__(self, token, reject_first=False):
        self.token = token
        self.reject = reject_first
        self.game = None
        self.board = chess.Board()
        self.tick = time.monotonic()

    async def send(self, command, **data):
        await self.socket.write_message(dict(version=1, event="opponent." + command, data=data))

    def advance(self):
        now = time.monotonic()
        clock = self.game["clock"]
        if clock["running"]:
            key = clock["running"] + "_ms"
            clock[key] = max(0, clock[key] - int((now - self.tick) * 1000))
            if not clock[key]:
                self.finish("0-1" if clock["running"] == "white" else "1-0")
        self.tick = now

    def finish(self, result):
        self.game.update(status="finished", result=result)
        self.game["clock"]["running"] = None

    def play(self, move):
        self.board.push(move)
        self.game["moves"].append(move.uci())
        self.game["clock"]["running"] = chess.COLOR_NAMES[self.board.turn]
        if self.board.is_game_over():
            self.finish(self.board.result())

    async def publish(self, rejected=False):
        self.game["revision"] += 1
        await self.send("game_state", rejected=rejected, **self.game)

    async def handle(self, command, data):
        if command in ("registered", "select"):
            return
        if command == "search":
            side = data["selection"]
            self.board.reset()
            self.tick = time.monotonic()
            self.game = dict(request=data["request"], game_id=data["request"], revision=0,
                             initial_fen="startpos", moves=[], user_color=side,
                             white="Player" if side == "white" else "Simulator",
                             black="Player" if side == "black" else "Simulator",
                             clock=dict(white_ms=300000, black_ms=300000, running="white"),
                             time_control=dict(initial_ms=300000, increment_ms=0),
                             status="playing", result=None)
        if not self.game or data["request"] != self.game["request"]:
            print("Unknown search. Keep the simulator running during PicoChess restart tests.")
            return
        game = self.game
        self.advance()
        if game["status"] == "playing":
            if command == "move":
                if self.reject:
                    self.reject = False
                    await self.publish(rejected=True)
                    return
                self.play(self.board.parse_uci(data["uci"]))
            elif command == "resign":
                self.finish("0-1" if game["user_color"] == "white" else "1-0")
            elif command in ("draw_offer", "draw_accept"):
                self.finish("1/2-1/2")
            elif command == "draw_decline":
                game.pop("draw_offer", None)
            if game["status"] == "playing" and game["clock"]["running"] != game["user_color"]:
                self.play(random.choice(list(self.board.legal_moves)))
                if len(game["moves"]) in (3, 4):
                    game["draw_offer"] = "black" if game["user_color"] == "white" else "white"
        await self.publish()

    async def run(self, url):
        while True:
            try:
                self.socket = await websocket_connect(url)
                await self.send("register", id="simulator", token=self.token, name="Simulator",
                                menu=[dict(id="rapid", label="5+0", items=[
                                    dict(id=side, label=side.title()) for side in ("white", "black")])])
                while True:
                    message = await self.socket.read_message()
                    if message is None:
                        break
                    frame = json.loads(message)
                    await self.handle(frame["event"].removeprefix("opponent."), frame["data"])
            except (OSError, WebSocketClosedError):
                pass
            await asyncio.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="ws://127.0.0.1:8080/api/v1/opponent")
    parser.add_argument("--reject-first", action="store_true")
    args = parser.parse_args()
    simulator = Simulator(Path(".opponents/simulator.token").read_text().strip(), args.reject_first)
    asyncio.run(simulator.run(args.url))
