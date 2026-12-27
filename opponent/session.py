"""Platform-independent online game state. All mutations run on the shared loop."""

import asyncio
import json
import os
from pathlib import Path
import re
import secrets
import time

import chess
import chess.pgn


def require(condition):
    if not condition:
        raise ValueError("Invalid opponent message or action")


def label(value, size=64):
    require(isinstance(value, str) and 0 < len(value) <= size and value.isprintable())
    require(not any(c in value for c in '<>"\\'))
    return value


def identifier(value):
    require(re.fullmatch(r"[a-zA-Z0-9._:-]+", label(value, 128)))
    return value


def number(value, maximum=2**53):
    require(type(value) is int and 0 <= value <= maximum)
    return value


def parse_menu(items, leaves, depth=0):
    require(isinstance(items, list) and depth < 5 and len(items) <= 64)
    result = []
    for item in items:
        require(isinstance(item, dict))
        key = identifier(item["id"])
        entry = dict(id=key, label=label(item["label"]))
        if "short_label" in item:
            entry["short_label"] = label(item["short_label"], 11)
        if "items" in item:
            entry["items"] = parse_menu(item["items"], leaves, depth + 1)
        else:
            require(key not in leaves and len(leaves) < 256)
            leaves.add(key)
        result.append(entry)
    return result


def validate_snapshot(data):
    identifier(data["game_id"])
    number(data["revision"])
    label(data["white"])
    label(data["black"])
    require(data["user_color"] in ("white", "black"))
    require(data["status"] in ("playing", "finished"))
    finished = data["status"] == "finished"
    require(data["result"] in ("1-0", "0-1", "1/2-1/2", "*") if finished else data["result"] is None)
    require(data.get("draw_offer") in (None, "white", "black"))
    clock = data["clock"]
    for key in ("white_ms", "black_ms"):
        number(clock[key], 2**31)
    for key in ("initial_ms", "increment_ms"):
        number(data["time_control"][key], 2**31)
    root = data["initial_fen"]
    require(isinstance(root, str) and len(root) < 128)
    board = chess.Board() if root == "startpos" else chess.Board(root)
    require(board.is_valid())
    moves = data["moves"]
    require(isinstance(moves, list) and len(moves) <= 1024)
    for uci in moves:
        require(isinstance(uci, str))
        move = board.parse_uci(uci)
        require(move)
        board.push(move)
    require(clock["running"] is None if finished else clock["running"] in (None, chess.COLOR_NAMES[board.turn]))
    return board


def private_write(path, text):
    temporary = path.with_suffix(".tmp")
    with open(
        temporary, "w", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)
    ) as stream:
        stream.write(text)
    os.replace(temporary, path)


def record_game(directory, board, data):
    game = chess.pgn.Game.from_board(board)
    game.headers.update(White=data["white"], Black=data["black"], Result=data["result"],
                        Event="Online game", Site=data["game_id"])
    control = data["time_control"]
    game.headers["TimeControl"] = "%d+%d" % (control["initial_ms"] // 1000, control["increment_ms"] // 1000)
    private_write(directory / (data["request"] + ".pgn"), str(game) + "\n")


class Session:
    def __init__(self, names, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.tokens = {}
        for name in names:
            require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", name))
            path = self.directory / (name + ".token")
            if not path.exists():
                private_write(path, secrets.token_urlsafe(32))
            self.tokens[name] = path.read_text().strip()
            require(len(self.tokens[name]) >= 32)
        self.path = self.directory / "session.json"
        self.saved = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.clients = {}
        self.catalog = {}
        self.lock = asyncio.Lock()
        self.snapshot = None
        self.board = chess.Board()
        self.pending = None
        self.submitted_at = None
        self.active = bool(self.saved.get("request"))
        self.syncing = self.active
        self.started = time.monotonic()
        self.correct = False
        self.handler = None

    @property
    def selected(self):
        return self.saved.get("connector")

    @property
    def busy(self):
        return bool(self.saved.get("request"))

    @property
    def playing(self):
        return self.busy and bool(self.saved.get("game_id")) and not self.syncing

    @property
    def phase(self):
        if self.syncing:
            return "synchronising"
        if self.busy:
            return "playing" if self.playing else "searching"
        if self.snapshot:
            return "finished"
        if not self.selected:
            return "select opponent"
        return self.catalog.get(self.selected, {}).get("status", "disconnected")

    async def persist(self, **changes):
        saved = dict(self.saved, **changes)
        await asyncio.to_thread(private_write, self.path, json.dumps(saved))
        self.saved = saved

    def send(self, command, **data):
        require(self.selected in self.clients)
        self.clients[self.selected].send(command, dict(
            request=self.saved.get("request"), game_id=self.saved.get("game_id"), **data))

    def register(self, client, data):
        name = identifier(data["id"])
        token = data["token"]
        require(name in self.tokens and name not in self.clients and isinstance(token, str))
        require(secrets.compare_digest(token.encode(), self.tokens[name].encode()))
        self.update_menu(name, data)
        self.clients[name] = client
        return name

    def update_menu(self, name, data):
        leaves = set()
        menu = parse_menu(data["menu"], leaves)
        title = label(data.get("name", self.catalog.get(name, {}).get("name", name)))
        self.catalog[name] = dict(name=title, menu=menu, leaves=leaves,
                                  status=self.catalog.get(name, {}).get("status", "ready"))

    def choices(self):
        result = []
        for name in self.tokens:
            item = self.catalog.get(name, {})
            result.append(dict(id=name, name=item.get("name", name), menu=item.get("menu", []),
                               status=item.get("status", "offline")))
        return result

    def clock(self):
        clock = self.snapshot["clock"].copy()
        running = clock["running"]
        now = time.monotonic()
        if self.pending and not self.syncing:
            switch = max(self.started, self.submitted_at)
            if running:
                key = running + "_ms"
                clock[key] = max(0, clock[key] - int((switch - self.started) * 1000))
            clock["running"] = chess.COLOR_NAMES[not self.board.turn]
            key = clock["running"] + "_ms"
            clock[key] = max(0, clock[key] - int((now - switch) * 1000))
        elif running:
            key = running + "_ms"
            clock[key] = max(0, clock[key] - int((now - self.started) * 1000))
        return clock

    async def action(self, command, data):
        require(self.active)
        if command == "select":
            name, key = data["id"], data["selection"]
            require(not self.busy and name in self.clients and self.catalog[name]["status"] == "ready"
                    and key in self.catalog[name]["leaves"])
            await self.persist(connector=name, selection=key)
            self.send("select", selection=key)
        elif command == "search":
            item = self.catalog.get(self.selected)
            key = self.saved.get("selection")
            require(not self.busy and item and item["status"] == "ready" and key in item["leaves"])
            await self.persist(request=secrets.token_hex(16), game_id=None, revision=-1)
            self.snapshot = self.pending = None
            self.correct = False
            self.send("search", selection=key)
        elif command == "sync":
            require(self.busy)
            self.send("sync", revision=self.saved["revision"])
        elif command == "cancel":
            require(self.busy and not self.saved.get("game_id"))
            self.send("cancel")
        else:
            require(self.playing)
            if command == "move":
                require(not self.pending and not self.correct)
                require(chess.COLOR_NAMES[self.board.turn] == self.snapshot["user_color"])
                move = self.board.parse_uci(data["uci"])
                require(move)
                self.send("move", uci=move.uci(), revision=self.snapshot["revision"])
                self.pending = move
                self.submitted_at = time.monotonic()
            else:
                require(command in ("resign", "draw_offer", "draw_accept", "draw_decline"))
                offer = self.snapshot.get("draw_offer")
                if command.startswith("draw_"):
                    require(not offer if command == "draw_offer" else offer and offer != self.snapshot["user_color"])
                self.send(command, revision=self.snapshot["revision"])

    async def receive(self, name, command, data):
        require(name == self.selected)
        if not self.busy or data["request"] != self.saved["request"]:
            return None
        if command == "cancelled":
            require(not self.saved.get("game_id"))
            await self.persist(request=None)
            self.syncing = False
            return "cancelled"
        require(command == "game_state")
        game_id = self.saved.get("game_id")
        if game_id and game_id != data["game_id"]:
            return None
        revision = number(data["revision"])
        if revision < self.saved["revision"] or (revision == self.saved["revision"] and not self.syncing):
            return None
        received_at = time.monotonic()
        board = await asyncio.to_thread(validate_snapshot, data)
        previous = self.snapshot
        if previous:
            for field in ("initial_fen", "user_color", "white", "black", "time_control"):
                require(data[field] == previous[field])
            require(data["moves"][:len(previous["moves"])] == previous["moves"])
        finished = data["status"] == "finished"
        if finished:
            await asyncio.to_thread(record_game, self.directory, board, data)
        await self.persist(game_id=data["game_id"], revision=revision,
                           request=None if finished else data["request"])
        changed = not previous or data["moves"] != previous["moves"]
        rejected = data.get("rejected") is True
        recovering = self.syncing
        if changed or recovering or finished or rejected:
            self.pending = None
        self.snapshot = data
        self.board = board
        self.started = received_at
        self.syncing = False
        if finished:
            return "finished"
        if changed:
            return "position"
        if rejected:
            return "rejected"
        return "recovered" if recovering else "clock"
