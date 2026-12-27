# External opponents in PicoChess

**Status — architecture proposal for [issue #679](https://github.com/JohanSjoblom/picochess/issues/679).**
The first targets are FICS and Lichess. The configuration, endpoint and JSON
examples below are drafts for connector developers. The existing
[Observer API](../event-api.md) is available today.

The aim is to sit down at an electronic board, select an opponent and a time
control, and play a human opponent using only the board and DGT clock. A web
client can offer the same controls. A future connector could also let two
PicoChess users play each other.

Keep this document with the implementation. As each part ships, update its
status and examples here so that connector authors can follow the same link
from the development branch through to master.

## Architecture and ownership

An engine answers a request to calculate a move. An online platform can assign
colours, accept or reject a move, change the clocks and end a game at any time.
The old pseudo-engine design split this information between UCI and
`online_game.txt`. A single session protocol lets PicoChess recover all of it
together after an interruption.

```mermaid
flowchart LR
    Board[DGT board and clock] <--> Core[PicoChess game and session logic]
    Web[Web client] <-->|Human controls| Core
    Core <-->|Opponent WebSocket| Connector[Selected connector]
    Connector <-->|Provider protocol| Platform[Chess platform]
```

| Component | Responsibility |
|---|---|
| PicoChess | Interaction mode, physical move recognition, session state, fair play, menus, clocks, displays and PGN recording |
| Connector | Provider credentials, login, matchmaking, platform communication, reconnection and translation into common session messages |
| Platform | Official game identity, players, colours, position, move acceptance, time control, clocks and result |

PicoChess developers maintain the common interface and a simulator. Dirk can
develop the FICS and Lichess connectors independently. A change to a provider's
login procedure or matchmaking options should require changes only in its connector.

Keep UCI for chess engines and the web client API for human interaction. The
existing [relay](../relay/README.md) demonstrates move forwarding through the
web API. Online play also needs session ownership, move confirmation and
recovery on a standalone DGT Pi.

Introduce `Mode.EXTERNAL` alongside `Mode.REMOTE`. Evaluate migration of Remote
and removal of the old online engine paths once the new mode covers their use
cases. Preserve existing modes during the MVP.

## Selecting an opponent

In External mode, **Opponent** replaces **Engine** in the same menu position on
the clock and in the web client. Give it a distinct label and appearance. It
lists only configured external opponents. Preserve the user's engine, level,
book, time control and Tutor preferences separately from the last connector and
match preference.

The proposed `picochess.ini` entries are shown below.

```ini
event-api = true
external-opponents = lichess, fics
```

The list defines expected connector IDs and display order. Show disconnected
entries as offline. Distinguish a local service connection from the connector's
login and availability on the platform.

Each connector runs independently, for example under systemd, launchd or
Windows Services. Developers can also start it manually. The connector retries
the connection and registers again whenever PicoChess restarts. PicoChess
neither launches the executable nor stores provider credentials.

### Connector-defined menus

The connector supplies a hierarchy of labels and stable selection IDs.
PicoChess renders it, handles navigation and returns the selected ID. For
example, a connector could register with the following menu.

```json
{
  "version": 1,
  "event": "opponent.register",
  "data": {
    "id": "lichess",
    "name": "Lichess",
    "menu": [
      {
        "id": "casual",
        "label": "Casual game",
        "short_label": "Casual",
        "items": [
          {"id": "c10_5", "label": "10+5"},
          {"id": "c15_10", "label": "15+10"}
        ]
      }
    ]
  }
}
```

The connector can replace the menu when choices change. Preserve a selection
by ID only while it remains available. Require a fresh selection if it
disappears. A short label helps on small clock displays.

Selecting a preference prepares a game. **New Game** explicitly starts a search
or repeats the previous search after a finished game. Starting PicoChess,
reconnecting a service or resetting the physical pieces must never start
matchmaking by itself. In particular, guard the usual physical start-position
`NEW_GAME` behaviour in External mode.

## Session protocol

Use a dedicated local JSON WebSocket, provisionally `/api/v1/opponent`.
The existing `/api/v1/events` endpoint stays read-only. The session must work
with no browser connected. Keep protocol translation separate from internal
PicoChess messages so those messages can change independently.

Allow one registration per configured ID. Only the selected connector can
supply state for its active game. An ID identifies a connector but does not
authenticate it. Agree on local authentication before granting game authority.

| Direction | Proposed messages | Purpose |
|---|---|---|
| Connector → PicoChess | `opponent.register`, `opponent.menu`, `opponent.status` | Identify service, update options and report availability |
| PicoChess → connector | `opponent.select`, `opponent.search`, `opponent.cancel` | Choose a preference, start or cancel matchmaking |
| PicoChess → connector | `opponent.move`, `opponent.resign`, `opponent.sync` | Submit a move, resign or request current state |
| Connector → PicoChess | `opponent.game_state` | Confirm play, restore a session or report the result |

The interaction mode describes how the user is playing. A separate session
state describes progress within that mode.

| State | Behaviour |
|---|---|
| Disconnected | Show connector availability and wait for registration |
| Ready | Allow preference selection and an explicit search |
| Searching | Allow cancellation and wait for game assignment |
| Playing | Follow authoritative updates and reconcile the board |
| Synchronising | Block move submission while recovering the active game |
| Finished | Record the result and allow a deliberate new game or mode change |

### Complete authoritative snapshots

Use the same snapshot for game start, ordinary updates, recovery and game end.
For example, the following position follows 1. e4 e5 2. Nf3 Nc6.

```json
{
  "version": 1,
  "event": "opponent.game_state",
  "data": {
    "game_id": "abc123",
    "revision": 4,
    "status": "playing",
    "user_color": "white",
    "white": "Johan",
    "black": "Dirk",
    "initial_fen": "startpos",
    "moves": ["e2e4", "e7e5", "g1f3", "b8c6"],
    "clock": {"white_ms": 584200, "black_ms": 591400, "running": "white"},
    "time_control": {"initial_ms": 600000, "increment_ms": 5000},
    "result": null
  }
}
```

Here `startpos` denotes the standard starting position. Replaying the UCI move
strings from the initial position restores castling rights, en passant,
repetition history and the PGN move list.

Check the source, game identity, update order and legality of the complete
history before applying a snapshot. Ignore stale updates. Repeated snapshots
must not duplicate moves, announcements, increments or saved results. A clock
correction or game end can arrive without a new move, so a revision cannot
simply count plies.

## Physical moves and corrections

Track three things separately. The platform confirms the official history.
A submitted local move may still be awaiting confirmation. The physical board
may lag behind the official position while the user executes an opponent move.

Reuse the [existing move processing cycle](picochess_move_cycle.md), including
board stabilisation and legal move recognition. Submit a recognised legal move
immediately, with no extra delay, touch-move enforcement or clock-button press.
Once submitted, lock that move against local sliding corrections.

For example, if the board settles on e3 long enough for PicoChess to submit
e2e3, moving the pawn on to e4 cannot replace that submission. If the platform
accepts e3, guide the user back to e3.

| Situation | PicoChess behaviour |
|---|---|
| Local move pending | Show provisional feedback and wait before committing it to official history |
| Move accepted | Commit once and reconcile the clocks |
| Acceptance and opponent reply arrive together | Apply both plies and announce the opponent move once |
| Move rejected | Restore the confirmed position using Set Pieces |
| Opponent moves | Announce the move and wait for the user to reproduce it on the board |
| Pieces displaced or a move taken back physically | Guide the player back to the required placement |
| Platform ends the game | Accept the result even during confirmation, correction or recovery |

Disable takebacks for the MVP. Board correction affects placement only.
Restoring the starting position during play must preserve the active game.

## Clocks

Use integer milliseconds on the wire. The platform determines both remaining
times, the running side, increments and timeout results. The connector handles
provider-specific timing conventions. Use PicoChess's existing time control
and clock drivers to count down locally between updates.

- Switch provisionally on local submission and reconcile on confirmation.
- Start the user's countdown when the opponent move arrives. Time spent
  reproducing it on the board counts against the user.
- Physical confirmation must never trigger a second clock switch or increment.
- Board correction and local pause controls cannot stop the official clock.
- Display zero at local flag fall and await the platform result.
- During disconnection, mark displayed times as estimates. Resynchronise on
  recovery. Avoid applying the legacy online time deduction a second time.

## Restart and recovery

Remember the active connector and game ID separately from menu preferences.
The connector restores its provider session and retrieves the latest official
state. The same procedure covers loss of internet access, a connector crash,
a PicoChess restart and a full reboot.

1. Restore the External mode restrictions before normal engine activity can
   resume. Block local submissions and indicate that recovery is in progress.
2. Reconnect to the selected connector and request the active game snapshot.
3. Verify the game identity and rebuild the history, colours, clocks and result.
   Resolve any uncertain submission from the official history. Never blindly
   resend a move after losing its acknowledgement.
4. If the game ended, record the result once. Otherwise guide the player to
   the required physical position and resume play when synchronised.

If recovery fails, keep the session visibly unresolved. A lost connection
alone is insufficient evidence that a game ended.

## Fair play

Apply one competition-style policy to casual and rated games throughout
External mode, including matchmaking, board correction and recovery.
Enforce it at the action and data sources as well as in the menus.

- Stop playing and analysis searches, invalidate outstanding engine results
  and clear cached hints, evaluations and analysis displays on entry.
- Disable PicoTutor, Watcher, Coach, book moves, opening identification,
  commentary, move annotations and all hints, including king-lift gestures.
- Suspend ordinary Observer API game data, including snapshots on new
  connections. Other connectors receive no active game information.
- Keep board and clock displays, neutral move announcements, connection
  status, board correction and unannotated PGN recording available.
- Block transitions to assisted modes during an active or recovering game.
  After the official result the user can leave External mode and analyse
  the game. Restore saved preferences through normal mode activation.

## Validation and open questions

Start with an independent simulator so PicoChess and the real connectors can
progress in parallel. Exercise the same interface from a DGT clock and the web
client. Verify physical timing on real boards before retiring legacy paths.

| Test | Expected outcome |
|---|---|
| Start services in either order | Menus become available without an automatic search |
| Play both colours, including an immediate reply | Each move enters history once and clocks follow the platform |
| Slide, displace pieces or reset the board | No duplicate submission, takeback or unintended search |
| Disconnect after sending a move and restart | Recover accepted and rejected cases without replaying the submission |
| Receive stale, duplicate or wrong-game updates | Preserve the current session and correct history |
| Opponent resigns during correction or an outage | Restore the final result once |
| Request hints or reconnect an observer during recovery | No assistance or observer game data is exposed |
| Leave after game end | Restore previous local playing preferences |

Before freezing the protocol, agree with connector authors on the following.

- How should a local connector authenticate and reclaim its ID after restart?
- How should submissions and rejections be identified, and how should
  revisions survive a connector restart or a clock-only update?
- Which draw, abort and challenge actions belong in the first version?
- How should a user resolve a session if the provider cannot recover it?
- What clock correction threshold works reliably on physical DGT clocks?
