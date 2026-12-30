# External opponents in PicoChess

**Experimental core implementation for [issue #679](https://github.com/JohanSjoblom/picochess/issues/679).**
PicoChess supports a local opponent service for standard chess. FICS and Lichess
are the first intended providers. Their clients are separate projects. Use the
[local simulator](../examples/event_api/opponent.py) to test without an account.

## Try a game

1. Set the following options in `picochess.ini`, keeping your existing web port.
   Restart PicoChess between games. The first start creates a private token for
   each configured service in the working directory.

   ```ini
   web-server = 8080
   event-api = true
   external-opponents = simulator
   ```

2. From the PicoChess directory, run the simulator as the same user. Adjust the
   port in the URL if needed. Add `--reject-first` to test board correction.

   ```sh
   venv/bin/python examples/event_api/opponent.py --url ws://127.0.0.1:8080/api/v1/opponent
   ```

3. From Normal mode with a standard chess engine and no outstanding move,
   choose **Mode → External**. On the DGT clock use the rightmost button to
   open and select, the second and fourth buttons to cycle, and the leftmost
   button to go back. Choose **Opponent → Simulator → 5+0 → White** or **Black**.
   Reopen the menu and choose **New game**. The browser presents the same
   preferences in a single list.
4. Play on the physical board. With NOEBOARD, click the source and destination
   on the web board. The simulator plays random legal replies, offers a draw
   after its second move and accepts draw offers. Finish the game before
   stopping the simulator. It holds its game in memory and can survive a
   PicoChess restart only while the simulator itself stays running.
5. Choose **Normal** to return to the local game. The confirmed online history
   is separate from the local game. Each finished session writes a plain PGN
   to `.opponents/<request>.pgn`. Transfer just that file when sharing a game.
   The directory also contains private tokens.

The core is opt-in. The web server hosts both WebSockets even on a standalone
DGT Pi. No browser needs to be connected. The regular local engine still
initialises at startup. External mode stops its searches and disables Tutor.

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

`Mode.EXTERNAL` coexists with `Mode.REMOTE`. Remote and the ordinary UCI
engine modes are unchanged. The older `Online`-prefixed pseudo-engines and
`online_game.txt` protocol have been retired; remove those engine entries
before upgrading and configure the corresponding External connectors instead.
The old `online-decrement` option is accepted but ignored for existing INI
files: provider clocks are authoritative. Existing game PGNs are preserved.

## Selecting an opponent

In External mode, **Opponent** replaces **Engine** in the same menu position on
the clock and in the web client. Give it a distinct label and appearance. It
lists only configured external opponents. Preserve the user's engine, level,
book, time control and Tutor preferences separately from the last connector and
match preference.

For two independently installed services the configuration could be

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
    "token": "REPLACE_WITH_CONTENTS_OF_PRIVATE_TOKEN_FILE",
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

Connect to `ws://127.0.0.1:8080/api/v1/opponent` on the configured web port.
Use a native WebSocket client without a browser Origin header. Send UTF-8 JSON
text frames of up to 65,536 characters. Each frame has `version: 1`, a string
`event` prefixed with `opponent.` and an object `data`. Invalid messages can
close the connection with code 1008. Reconnect and register after a disconnect.

Connector IDs use lowercase letters, digits, underscores and hyphens, beginning
with a letter or digit, up to 63 characters. Supply the contents of
`.opponents/<id>.token` in the first registration frame. Give each service
only its own token. On POSIX, new files use mode 0600 and the directory 0700.
On Windows use a private account directory with appropriate access controls.
Only one connection can own each ID. PicoChess replies with `opponent.registered`
and the ID. A registered connector starts in `ready` status.

Menus accept up to five levels, 64 entries per list and 256 unique leaves.
IDs can use letters, digits, dots, underscores, colons and hyphens. Labels are
printable text up to 64 characters, short labels up to 11. Avoid double quotes,
angle brackets and backslashes. Treat labels as plain text.

| Direction | Event suffix | Data and behaviour |
|---|---|---|
| Connector → core | `menu` | Replace `menu` with a complete tree. An invalidated selection must be chosen again. |
| Connector → core | `status` | Set `status` to `connecting`, `ready` or `offline`. Returning to ready triggers recovery of an interrupted game. |
| Core → connector | `select` | Remember the leaf ID in `selection`. |
| Core → connector | `search` | Start matchmaking for `selection`. Persist the unique `request` string before contacting the provider. |
| Core → connector | `cancel` | Attempt to cancel the outstanding search. |
| Connector → core | `cancelled` | Echo `request` once the search has ended without a game. If already paired, return the actual game state. |
| Core → connector | `move` | Submit `uci` against the confirmed `revision`. |
| Core → connector | `resign`, `draw_offer`, `draw_accept`, `draw_decline` | Send the requested action to the provider and report the resulting state. |
| Core → connector | `sync` | Restore by `request`, `game_id` and last known `revision`. A pending search has a null game ID and revision −1. |
| Connector → core | `game_state` | Supply the full authoritative snapshot below. |

From search onwards, echo the exact `request` on every snapshot. Keep the same
`game_id` throughout a game. Order updates by a monotonically increasing integer
`revision` per request, including clock corrections, draw changes and rejections.
After a service restart, use the revision in `sync` to resume numbering. The
first snapshot after reconnect may repeat the last revision. Resolve any
uncertain move with the provider before replying. An unresolved search must
never trigger a second search.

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
    "request": "0123456789abcdef0123456789abcdef",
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

To reject a move, send the unchanged confirmed history with `rejected: true`
and a higher revision. An ordinary clock update preserves the pending move.
Set `draw_offer` to the offering colour or null. Use `status: "finished"`,
a null running side and a result of `1-0`, `0-1`, `1/2-1/2` or `*` for an abort.
The platform decides when the game ends.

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

Run `venv/bin/python -m unittest tests.test_online_opponent` for the focused
suite. Exercise the same workflow on real hardware before retiring legacy paths.
Existing [observers](../event-api.md) disconnect on entry. New observer
connections receive HTTP 403 until the user returns to Normal mode.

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

### Remaining integration questions

- Test real DGT clock correction thresholds and reconnection timing.
- Agree with providers on recovery when a server can no longer identify a game.
  The core currently stays in synchronisation until the service resolves it.
- Evaluate provider-specific challenge workflows and migration of legacy Remote.
