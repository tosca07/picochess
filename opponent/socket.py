"""Authenticated, local-only participant connection for a single connector."""

import asyncio
from ipaddress import ip_address
import json
import logging

from tornado.web import HTTPError
from tornado.websocket import WebSocketClosedError, WebSocketHandler

from .session import require

logger = logging.getLogger(__name__)


class OpponentSocket(WebSocketHandler):
    def initialize(self, session):
        self.session = session
        self.name = None

    def prepare(self):
        if not ip_address(self.request.remote_ip).is_loopback or self.request.headers.get("Origin"):
            raise HTTPError(403)

    def send(self, command, data):
        if not self.ws_connection or self.ws_connection.is_closing():
            raise ValueError("Connector offline")
        future = self.write_message(dict(version=1, event="opponent." + command, data=data))
        future.add_done_callback(self.written)

    def written(self, future):
        if not future.cancelled() and future.exception():
            self.close()

    async def on_message(self, message):
        try:
            require(isinstance(message, str) and len(message) <= 65536)
            frame = json.loads(message)
            require(frame["version"] == 1 and isinstance(frame["data"], dict))
            event, data = frame["event"], frame["data"]
            require(isinstance(event, str) and event.startswith("opponent."))
            async with self.session.lock:
                await self.process(event[9:], data)
        except (ValueError, KeyError, TypeError, RecursionError, AttributeError, WebSocketClosedError):
            self.close(1008, "Invalid participant message")
        except Exception:
            logger.exception("Opponent update failed")
            self.close(1011, "Session error")

    async def process(self, command, data):
        session = self.session
        if self.name is None:
            require(command == "register")
            self.name = session.register(self, data)
            self.send("registered", {"id": self.name})
        elif command == "menu":
            session.update_menu(self.name, data)
            if session.handler and session.active and not session.busy:
                session.handler.clock_menu.stack.clear()
        elif command == "status":
            require(data["status"] in ("ready", "connecting", "offline"))
            session.catalog[self.name]["status"] = data["status"]
            if session.busy and session.selected == self.name and data["status"] != "ready":
                session.syncing = True
                if session.handler:
                    await session.handler.update("disconnected")
        else:
            require(session.handler is not None)
            change = await session.receive(self.name, command, data)
            if change:
                await session.handler.update(change)
            return
        if session.selected == self.name:
            if session.handler and session.syncing and session.catalog[self.name]["status"] == "ready":
                await session.action("sync", {})
            elif not session.busy and session.saved.get("selection") not in session.catalog[self.name]["leaves"]:
                await session.persist(selection=None)

    def on_close(self):
        if self.name:
            asyncio.create_task(self.disconnect())

    async def disconnect(self):
        async with self.session.lock:
            if self.session.clients.get(self.name) is self:
                if self.session.handler and self.session.active and not self.session.busy:
                    self.session.handler.clock_menu.stack.clear()
                del self.session.clients[self.name]
                del self.session.catalog[self.name]
                if self.session.selected == self.name and self.session.busy:
                    self.session.syncing = True
                    if self.session.handler:
                        await self.session.handler.update("disconnected")
