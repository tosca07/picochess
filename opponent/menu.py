"""Small clock navigation tree built from the current participant catalogue."""

from .session import require


def entries(session):
    if session.syncing:
        return [("Sync", "sync")]
    if session.playing:
        data = session.snapshot
        offer = data.get("draw_offer")
        choices = [("Resign", [("Confirm", "resign")])]
        if not offer:
            choices.insert(0, ("Offer draw", "draw_offer"))
        elif offer != data["user_color"]:
            choices = [("Accept", "draw_accept"), ("Decline", "draw_decline")] + choices
        return choices
    if session.busy:
        return [("Cancel", "cancel")]

    def branch(name, items):
        return [(item.get("short_label", item["label"]),
                 branch(name, item["items"]) if "items" in item else (name, item["id"]))
                for item in items]

    services = []
    for item in session.choices():
        children = branch(item["id"], item["menu"]) if item["status"] == "ready" else []
        services.append((item["name"], children or [(item["status"], None)]))
    return [("Opponent", services), ("New game", "search"), ("Normal", "leave")]


class ClockMenu:
    def __init__(self, handler):
        self.handler = handler
        self.stack = []

    async def button(self, button):
        if button not in (0, 1, 3, 4):
            return
        try:
            if not self.stack:
                if button != 4:
                    return
                self.stack.append((entries(self.handler.session), 0))
            elif button == 0:
                self.stack.pop()
                if not self.stack:
                    await self.handler.restore_display()
                    return
            else:
                items, index = self.stack[-1]
                if button in (1, 3):
                    self.stack[-1] = items, (index + (1 if button == 3 else -1)) % len(items)
                else:
                    action = items[index][1]
                    if isinstance(action, list):
                        require(action)
                        self.stack.append((action, 0))
                    elif action:
                        self.stack.clear()
                        if isinstance(action, tuple):
                            await self.handler.control("select", dict(id=action[0], selection=action[1]))
                        else:
                            await self.handler.control(action, {})
                        return
            items, index = self.stack[-1]
            await self.handler.text(items[index][0], 0)
        except (KeyError, ValueError):
            self.stack.clear()
            await self.handler.text("Unavailable")
