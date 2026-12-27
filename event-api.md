# Experimental PicoChess Event API

The [external opponent proposal](docs/online-opponent.md) describes a separate
bidirectional interface for online play. The observer endpoint below is read-only.

## Enable the Event API

For a single session, start PicoChess with `--web-server 8080 --event-api`.
For permanent activation, add `event-api = true` to `picochess.ini` and check
the existing `web-server` setting. A configuration using port 8080 looks like this.

```ini
web-server = 8080
event-api = true
```

If you run PicoChess as a service, restart it between games with
`sudo systemctl restart picochess.service`. Connect on the same machine at
`ws://127.0.0.1:8080/api/v1/events`. Use the actual web port. For port 80,
the URL is `ws://127.0.0.1:80/api/v1/events`.

## Observer protocol

For a runnable client, complete JSON messages and prompts for AI coding assistants,
see the [observer development guide](event-api-development.md).

Each connection starts with `state.snapshot` followed by all events.
A null FEN means startup is still in progress.

The only accepted request replaces the connection's subscriptions and returns a fresh snapshot.

```json
{"action":"subscribe","topics":["game.*","tutor.evaluation"]}
```

Every JSON message contains `version`, `event`, `sequence`, `game_id`, `position_id` and `data`.
Sequence numbers increase across all topics, so filtered streams can have gaps.
The snapshot includes all changes through its sequence. Replace local state on
reconnect. IDs are local to the running server. A takeback gets a fresh position ID.

- `state.snapshot`, `game.started`, `game.position_set`, `game.takeback` and
  `game.ended` supply the complete position, initial FEN, UCI move history,
  pending move, cached analysis and result.
- `game.move_announced` and `game.move_cancelled` describe a pending engine move.
  Advance the board on `game.move`, which carries UCI, SAN, both FENs and opening information.
- `tutor.evaluation` supplies the available Watcher verdict for the played move.
  A zero centipawn loss is a valid measurement. Missing values are null.
- `analysis.updated` carries engine or Tutor lines in SAN with White's score
  in centipawns or mate. Match the analysis FEN to the position being evaluated.
  `analysis.cleared` clears the specified source or both when the source is null.

## Run the reference observers

With the API enabled, run each example in its own
terminal from the repository root using the PicoChess virtual environment. For a
different web port, pass the full WebSocket URL as the last argument to either script.

### Text commentary

```sh
venv/bin/python examples/event_api/commentator.py
```

The [commentator](examples/event_api/commentator.py) uses python-chess to recognise
captures, castling, promotions, royal forks and mate from the positions before and
after a move. Try 1. f3 e5 2. g4 Qh4# to see mate recognition. When Watcher
supplies a verdict, the observer matches it by game, position and move.
The current API can omit unmarked moves from Tutor feedback. A live analysis
line may describe a different move from the one played.

### Animated board

```sh
venv/bin/python examples/event_api/board.py
```

Open [the board](http://127.0.0.1:8765/) on the same machine. The
[local server](examples/event_api/board.py) subscribes to game events over WebSocket
and forwards them to the [browser](examples/event_api/board.html) using EventSource.
A dashed outline marks the pending engine move. Confirm the move on the physical
board to see the piece move. Try a takeback or reload the page mid-game.
The board redraws from the supplied FEN, so the browser can recover the current
position without replaying past animations.

Both examples target standard chess and run as independent processes. They use
the public protocol and can be copied to a separate directory. The commentator
needs Tornado and python-chess. The board needs Tornado and the adjacent HTML file.

## Start observers automatically on Raspberry Pi or Linux

Each observer runs as a separate process. You can manage a narrator, a Battle Chess
display or your own application as an independent systemd service. Each service
can have its own dependencies, settings, logs and restart policy.

The two examples share a systemd template. Save the following unit as
`/etc/systemd/system/pico-observer@.service` using `sudoedit`. Adjust `User`,
the installation path and the WebSocket port to match your setup. You can check
the account and paths with `systemctl cat picochess.service`.

```ini
[Unit]
Description=PicoChess observer %i
After=picochess.service

[Service]
User=pi
WorkingDirectory=/opt/picochess
ExecStart=/opt/picochess/venv/bin/python3 /opt/picochess/examples/event_api/%i.py ws://127.0.0.1:8080/api/v1/events
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Systemd replaces `%i` with the name after `@`. Run either or both enable commands
to start the selected observers now and at boot.

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now pico-observer@commentator.service
sudo systemctl enable --now pico-observer@board.service
```

Follow the commentary with `journalctl -fu pico-observer@commentator.service`.
Open [the animated board](http://127.0.0.1:8765/) in a local browser. To open it
at desktop login, add `xdg-open http://127.0.0.1:8765/` to your desktop's startup
applications.

PicoChess can take a while to open its web port. Systemd retries the commentator
every five seconds when it exits, including after a PicoChess restart. An open
board page reconnects automatically and receives the latest position.

To stop an observer and disable automatic startup, use its service name.

```sh
sudo systemctl disable --now pico-observer@commentator.service
sudo systemctl disable --now pico-observer@board.service
```

For a third-party application, copy the template into a separate unit such as
`pico-narrator.service`. Set `ExecStart` to the application's own launch command
and use its working directory and runtime. An observer that handles reconnection
itself can use `Restart=on-failure`. On other platforms, use the same commands
you tested in a terminal with your operating system's startup manager.
