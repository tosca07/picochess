# Picochess Agent Notes

## Purpose

This file captures repo-wide architecture, design decisions, policies, and
behavioral constraints for AI-assisted work.

All AI coding assistants, including Codex, Claude Code, and GitHub Copilot,
must read and respect this file before working in the repository. Before
changing files in a subdirectory, also read and respect any applicable local
`AGENTS.md` files along that path.

Keep shared AI guidance about architecture, design, project information, and
policies in `AGENTS.md` files. Update them when those decisions change.
Start with this top-level file. Add local `AGENTS.md` files only for rules
specific to a subsystem. Keep `CLAUDE.md` and
`.github/copilot-instructions.md` as short entry points to this shared guidance
rather than maintaining separate copies of project rules.

## Optional MCP Server For Code Navigation

When `code-index` is available, prefer `get_symbol_body` for method bodies and
callers, and `search_code_advanced` for call sites. Run `build_deep_index` before
the first symbol lookup in a fresh session and rebuild when the index is stale.
Use `rg` and focused source reads for exact matches or when the server is
unavailable. Use `picochess` for live integration testing.

For setup, see [CONTRIBUTING-AI.md](CONTRIBUTING-AI.md#optional-code-navigation).
Install or register the server only when the user requests it.

## MCP Server For Integration Testing

The experimental MCP server lives in `mcp-server/`. Read
[`mcp-server/README.md`](mcp-server/README.md) for setup, available tools, and
limitations. Compatible AI clients can use it to inspect a running PicoChess,
play moves, and exercise game, analysis, engine, and Tutor workflows through
the same HTTP and WebSocket interfaces as the browser.
[`docker-testing.md`](docker-testing.md) describes Docker containers that run a
`noeboard` PicoChess for `aarch64` and `x86_64` for this purpose.

Consider these tools for integration testing alongside the regression checks
below. They require a running PicoChess instance; `make_move` requires
`board-type = noeboard`. With a physical eboard, moves are made on the board.
Use a test game for actions that replace or end games, overwrite save slots,
or change persistent settings. MCP checks complement unit tests and do not
replace physical board/clock testing.

## Emulated E-Boards

[`tools/dgt_bt_poc/README.md`](tools/dgt_bt_poc/README.md) describes emulated
DGT boards (USB and Bluetooth) and Bluetooth LE boards (ChessLink, Chessnut,
iChessOne) that run PicoChess's unmodified drivers in a Linux VM, amd64 or
arm64 (a Lima VM on Apple Silicon). Use them for installer, service and
eboard-connection changes; they do not cover real radio, the DGTPi clock or
Raspberry Pi kernels.

## Wayland And Artwork

Preserve the current X11 and Wayland split for retro/MAME artwork handling.

- Keep X11 backward compatible. `xdotool` remains the X11 window-control path.
  Wayland work must not break the old X11 behavior.
- The NOEBOARD XWayland and native labwc overlays are exceptions to the next
  two rules. With artwork active and a supported overlay, launch MAME with
  `-window` and let the desktop manage fullscreen. On native labwc, entering
  fullscreen uses `wlrctl`, and returning to windowed mode takes effect when
  the MAME engine restarts. Native MAME fullscreen captures the pointer and
  interferes with normal mouse and touchscreen events on the overlay.
- Otherwise MAME startup window mode is controlled by `rwindow` passed as `-window` or
  `-nowindow`, on X11 and Wayland alike: `-nowindow` starts MAME fullscreen
  (confirmed on X11). Do not add a key-based fullscreen toggle after
  startup; the old X11 Alt+F11 fallback only toggled MAME's FPS readout and
  was removed. This startup behavior must not depend on `ydotool` or
  `xdotool`.
- The runtime Retro Window toggle focuses the MAME window by name
  (`xdotool search --class mess` on X11, `wlrctl toplevel focus app_id:mess`
  on Wayland, Alt+Tab only when `wlrctl` is missing) and then sends
  Alt+Enter, MAME's fullscreen toggle. If focusing fails, the command must
  stop with a nonzero exit before any key event, so the kiosk never gets
  Alt+Enter.
- `rdisplay = true` is the guard for artwork-related window switching.
  `rwindow` only controls whether MAME starts windowed or fullscreen.
- Runtime artwork window control uses `window-control-backend` with values
  `auto|xdotool|ydotool|swaymsg|none`. Prefer that override instead of trying
  to infer too much from the service environment.
- Do not assume `picochess.service` can reliably detect a desktop Wayland
  session from environment variables alone. Avoid service-level Wayland
  changes unless there is a clear deployment need.
- `install-ydotool.sh` is the preferred helper for Wayland users who need
  runtime window switching. It may add `trixie-backports`, add the install
  user to the `input` group, and enable `ydotool.service`.
- Honor `YDOTOOL_SOCKET` when using `ydotool`, so custom socket setups can
  work without changing the default-socket behavior.
- Raspberry Pi OS Trixie defaults to Wayland with `labwc`, not Sway. Do not
  assume `swaymsg` is the default backend on Raspberry Pi.
- Local NOEBOARD artwork gestures are independent of physical scan handling.
  A deliberate web drag and return with any piece shows the current artwork.
  Only enable switching when the helper identifies both windows. The MAME
  overlay returns to the web client or advances the artwork view in place.
  Keep GTK and desktop commands outside the shared asyncio loop.
- Every physical or software `Message.DGT_FEN` carries `timestamp`, the local
  monotonic time in seconds at message creation. Use this for scan intervals
  so time spent in display queues does not affect gesture detection.
- Preserve the artwork-switch and coach/evaluation timing split:
  a board-driven switch requires consecutive changed physical scans showing
  one piece lifted and returned to its original square, with the rest of the
  board unchanged and 120 ms to 15 s between the scans. Repeated scans,
  software positions, and reconnects must not trigger the switch.
- Before the `set pieces` message is shown, a confirmed lift-and-return of any
  piece switches artwork/web, including the king. This keeps window switching
  available when the human player only has a king left.
- A king lift-and-return triggers coach/evaluation only after the user has held
  the king long enough for the `set pieces` message to be shown. If the king is
  returned before that message, treat it as an artwork/window switch instead.
- Post-`set pieces` non-king corrective lift-and-return should continue to
  switch artwork/web.

## External Opponents

See [docs/online-opponent.md](docs/online-opponent.md) for the participant
protocol, DGT controls and simulator. Keep provider implementations outside
PicoChess. In `Mode.EXTERNAL`, the selected connector supplies authoritative
game snapshots. Only an explicit search starts matchmaking. A physical reset
or takeback requires board correction, and a submitted move stays pending
until resolved by the platform. Keep local analysis, hints, Tutor and ordinary
observers disabled throughout play and recovery. The physical start-position
and takeback rules below apply to local play.

## Start Position And `NEW_GAME` Rules

Preserve the current distinction between physical eboard start-position scans
and explicit takeback handling.

- On a physical eboard, a return to the standard start position is still
  treated as `NEW_GAME`.
- This includes the case where a user takes back all moves one-by-one until the
  board reaches the start position on the eboard.
- Picochess deliberately does not use ply-counter logic to distinguish
  “last takeback back to start” from “user reset pieces for a new game” on the
  eboard path. Do not add that complexity unless the policy is intentionally
  changed.
- Explicit takeback from the web/menu path remains normal takeback even when
  the move stack becomes empty; it does not fire `NEW_GAME` just because the
  game returns to move 0.
- Takeback to a non-starting base position remains normal takeback and must not
  fall through to `NEW_GAME`.
- Start-position restore guards for lift-and-return and post-`set pieces`
  correction must continue to route through `Event.FEN` so same-position
  handling, including artwork/window switching, is preserved.

## DGT Takeback Play-Mode Rule

Preserve the existing physical DGT eboard takeback behavior.

- Physical eboard takeback may be repeated for any number of plies.
- After a physical takeback sequence, Picochess may infer play mode from the
  resulting side to move, leaving the position ready for the user to move.
- This is intentional: a typical correction flow is to take back the engine
  move, take back the user move, then enter a better user move.
- Do not force physical takeback to preserve the previous
  `PlayMode.USER_WHITE` or `PlayMode.USER_BLACK`.
- If the user wants the engine to move after a physical takeback sequence, the
  existing switch-sides mechanism is the explicit control for that.
- This rule is separate from web/menu explicit takeback behavior and from scan
  side-to-move correction.

## Eboard Type Changes

- The web and DGT menus save the selected eboard type for the next PicoChess
  start. Keep the active board type tied to the interface initialized at startup.
- On Windows and macOS, prompt the user to stop and start PicoChess through
  its control panel when the saved type differs from the active type.
- On Linux and Raspberry Pi, a changed eboard type fires `Event.RESTART`,
  which runs the reboot cleanups and then exits with status 75 instead of
  rebooting (issue #573). `RestartForceExitStatus=75` in `picochess.service`
  makes systemd start PicoChess again without sudo. After the cleanup,
  `picochess.py` ends the process with `os._exit()`: a board search thread,
  for example for a missing Chessnut board, would otherwise keep it alive and
  systemd would never restart it. When the main process
  exits, systemd also ends the `rfcomm` child, so the next start pairs and
  connects the board from scratch.
- Before firing `Event.RESTART`, the web and DGT menus check with
  `systemctl show` that `picochess.service` has that setting and that its
  `MainPID` is this process. If either check fails (an older unit file or a
  manually started PicoChess), keep running with the active board and show the
  same "stop and start PicoChess" message as on Windows and macOS.
- Leave the legacy kiosk browser open across the restart: it reconnects when
  PicoChess is back.
- The DGT Pi keeps the full reboot for eboard changes until a service restart
  has been tested with its clock. System Restart, updates and engine updates
  keep their own reboot or restart paths.

## Async Architecture

Picochess has been ported from a thread-based design to one shared `asyncio`
event loop used throughout the program. Preserve that architecture.

- Do not add new threads for normal Picochess work.
- Do not add blocking calls in the main flow, event handlers, analysis timers,
  engine routing, web handling, or display handling.
- Long-running or waiting work must run as async tasks and must yield with
  `await`, `asyncio.sleep()`, queues, events, or other non-blocking async
  primitives.
- Engine analysis and engine-thinking work should follow the existing pattern
  used by the two UCI analysis sisters: they run as background async tasks and
  expose cached state for the main loop to read.
- If a library API is blocking, isolate it behind an async boundary rather than
  leaking blocking behavior into `mainloop.py` or `picochess.py`.

## Engine Ponder And Legacy Ponder-Hit State

PicoChess V4 does not use a meaningful classic UCI ponder-hit transition in
its primary modern-engine path.

- `PlayingContinuousAnalysis` normally uses `engine.analysis()` to obtain the
  engine move and live thinking information. It does not start a classic UCI
  ponder search and later send `ponderhit`.
- The `ponder_hit` calculation, parameter, logging, and related comments still
  present in `mainloop.py` are legacy plumbing. Do not build new behavior or
  tests around a supposed V4 ponder-hit optimization.
- `Mode.BRAIN`, stored ponder moves such as `pb_move`, and the user-facing
  Brain mode are broader PicoChess concepts. Do not assume their names prove
  that a protocol-level UCI ponder/ponder-hit exchange is taking place.
- MAME/retro catalog entries normally declare `ponder/brain = n`, and Brain
  mode is rejected when the selected engine does not advertise Ponder support.
  Do not require MAME workflows to exercise engine pondering.
- Removing the remaining legacy state may be done as a focused cleanup, but it
  is not currently a priority. Before deleting it, audit the nonstandard
  `engine.play(..., ponder=...)` fallback used when the normal analysis info
  loop is disabled, along with mode-menu compatibility and existing tests.

## Clock Timing Pitfalls

Clock drift regressions have occurred before. Preserve these timing-specific
rules when changing DGT board or web clock code.

- Do not reintroduce blocking delay on the `DGT_RETURN_SERIALNR` keepalive path
  in `dgt/board.py`; that previously caused web clock drift.
- The web clock in `server.py` intentionally keeps fractional elapsed-time
  carry between `_runclock()` ticks. Do not replace it with per-tick rounding
  or "subtract exactly 1 second per callback" logic.

## PicoTalker Web Audio Routing

Native/SoX PicoTalker audio has a special remote web-client path. Preserve this
routing when changing audio, server, or web-client code.

- `PicoTalkerDisplay` owns the sound queue and plays one clip at a time.
- `web-audio-backend-remote` is the persistent setting for using a remote web
  browser as the PicoTalker speaker.
- `web-audio-backend-remote` defaults to `False` for backward compatibility and
  to avoid enabling remote streaming implicitly.
- Backend web audio is remote-only. Localhost web clients do not enable this
  path, and local Pi audio remains controlled by the normal voice, volume, and
  audio-backend settings.
- Audio routing scenarios in `PicoTalkerDisplay.sound_player()`:
  1) `web-audio-backend-remote` disabled: local native/SoX playback only.
  2) `web-audio-backend-remote` enabled, but no remote client connected:
     local native/SoX playback only.
  3) `web-audio-backend-remote` enabled and remote client connected:
     emit `WebAudio` and skip local playback for that clip.
- Scenario 3 emission is intentionally sequential (`await`), not fire-and-forget,
  to preserve clip order.
- Encoding audio files for the web and native/SoX playback may use
  `asyncio.to_thread()`, but the shared async loop must not be blocked.
- Backend web audio takes priority over browser speech synthesis; browser TTS is
  only a fallback when the backend stream is not active.
- SoX playback must not block the talker queue indefinitely. Calls to `play`
  should discard stdio, use a bounded timeout, and terminate the process or
  process group on timeout.
- Keep native and SoX backend behavior separate. SoX changes should not alter
  native playback except when native playback already falls back to SoX.

## Audio Debug Runbook (Trixie/PipeWire)

Use this short runbook before changing audio code:

- Verify runtime path first, then change code. Do not assume where sound is
  played from.
- Startup clips may play locally before a remote web client websocket is
  connected; this is expected.
- After a remote websocket is connected and
  `web-audio-backend-remote=true`, move clips should route to `WebAudio` only.
- CPU starvation can look like fading/clipping. Avoid max-load defaults for
  fresh installs by keeping explicit `engine-level` values in example ini files.
  For `a-stockf`, use a level that keeps startup `Threads=1` (for example
  `Elo@2200`).

When debugging routing, use these log markers:

- `audio routing clip=... target=web|local`
- `web audio emitted clip=...`
- `web audio broadcast websocket_clients=...`
- `websocket client state: has_remote=...`

Known test pitfall:

- Phone Bluetooth loopback can mislead tests. If the phone is paired to the Pi,
  web audio from the phone may be routed back to Pi speakers/jack, which can
  look like local backend playback even when routing is correct.

## Analysis Cycle CPU Rules

`analyse()` has two analysis outputs:

- Clock/DGT output through `send_analyse()`, depth-gated by
  `best_sent_depth`.
- Web client output through `send_web_analysis()`, tagged as engine or tutor
  analysis.

Analysis routing has four main cases:

- Engine is playing and tutor is on:
  - On the engine turn, use engine `PlayingContinuousAnalysis` for
    engine-thinking information.
  - On the user turn, stop selected-engine `ContinuousAnalysis`; PicoTutor is
    the only deep analyser. Keep the latest clock/DGT snapshot delivered by the
    completed playing search rather than replacing it with Tutor output. Send
    current Tutor information to the web client without continuously refreshing
    the web Engine line.
- Engine is playing and tutor is off:
  - On the user turn, use engine `ContinuousAnalysis` for clock updates.
  - On the engine turn, use engine `PlayingContinuousAnalysis`.
- Engine is not playing and tutor is on:
  - Tutor `best_engine` `ContinuousAnalysis` drives clock and web client
    output.
- Engine is not playing and tutor is off:
  - Engine `ContinuousAnalysis` drives clock and web client output.

CPU-saving invariant: the design is intentionally built around only one deep,
clock-driving analyser at a time. That analyser is either the selected main
engine or the tutor `best_engine`; do not let both run deep analysis for the
same cycle.

- `picotutor` `best_engine` `ContinuousAnalysis` for tutor-driven analysis paths,
  including the user turn in playing modes when Tutor is active.
- Engine `ContinuousAnalysis` for tutor-off analysis paths, especially when the
  engine is not playing and Picochess analyses both sides.
- Engine `PlayingContinuousAnalysis` for the engine-thinking path when it is
  the engine turn, regardless of whether tutor is on or off.

Ignore `picotutor` `obvious_engine` for this invariant; it is shallow helper
analysis.

## Startup CPU Rules

Picochess normally starts in `Mode.NORMAL`. Preserve the startup CPU-saving
behavior for that default path:

- On initial startup in `Mode.NORMAL`, do not spend CPU on deep analysis while
  the board is the untouched standard starting position and `game_started` is
  still `False`.
- The startup-idle guard should be tied to the playing-mode lifecycle
  (`eng_plays()` and `game_started`), not to a broad "starting position is never
  worth analysing" rule.
- Starting analysis after the user clicks play/pause is intentional: the
  play/pause action marks the game as started, even if no move has been made.
- Starting analysis after a user move is intentional.
- Switching from startup `Mode.NORMAL` into a non-playing analysis mode is also
  an explicit user action. `Mode.PONDER`, `Mode.ANALYSIS`, and `Mode.KIBITZ`
  may start analysis immediately after such a switch, including from the
  standard starting position.
- Do not add a blanket start-position suppression for non-playing modes just to
  save CPU. In `Mode.PONDER`, the starting position may be a deliberate analysis
  position or a base for flexible setup. In `Mode.ANALYSIS` and `Mode.KIBITZ`,
  positions are entered move-by-move, but entering those modes is still
  user-initiated rather than startup-automatic.

## Engine Search Result Ownership

`state.engine_search_revision` identifies which playing search still owns its
result. It is separate from `state.game_generation`, which tracks game lifecycle
changes. A search can become obsolete within the same game.

- `think()` increments the search revision and captures it locally before
  starting work. Starting another search supersedes the earlier revision.
- `_invalidate_engine_search_results()` increments it when an accepted user
  move or sliding correction supersedes the current search, and before
  discarding a MAME search for New Game. Leaving a playing mode for a
  non-playing mode also increments it.
- Immediately after `result_queue.get()`, compare the captured revision with
  the current value. A mismatch means return immediately, including for a
  `None` result. Do this before engine health probes, cached failure or
  resignation results, clock/web feedback, events, or changes to shared flags.
- Preserve the revision on `Event.BEST_MOVE` and keep the event handler's
  existing revision and position checks. Those checks protect event delivery;
  they do not replace the earlier check before result-processing side effects.
- A matching revision passes this ownership check; it does not replace normal
  position, legality, or engine-failure handling. Do not use game generation or
  FEN equality as a substitute for search revision, since an obsolete search
  may belong to the same game and even the same position.

## `mainloop.py` Analysis Driver

`analyse()` in `mainloop.py` is the main Picochess policy layer around
`UciEngine` analysis. It is called periodically by the background analysis
timer and decides which already-running analysis buffer should be read, where
that information should be displayed, and whether the engine analyser should be
started or stopped for the next cycle.

Keep this boundary intact when changing analysis behavior:

- `UciEngine` owns engine communication, `ContinuousAnalysis`, and
  `PlayingContinuousAnalysis`.
- `mainloop.py` owns mode policy, tutor-versus-engine routing, clock/web
  output decisions, PGN replay side effects, and `best_sent_depth` filtering.
- `analyse()` should usually call `get_analysis()` or `get_thinking_analysis()`
  to read buffered data. Those calls are not the place to start another deep
  analyser.
- `UciEngine` exposes cached analysis snapshots to callers. See
  `uci/AGENTS.md` before changing `uci/engine.py` analysis internals.
- `_start_or_stop_analysis_as_needed()` is the reconciliation point for the
  selected engine analyser. It uses `need_engine_analyser()` and
  `state.get_move_check_board()` to start engine `ContinuousAnalysis` with
  `FLOAT_ENGINE_MAX_ANALYSIS_DEPTH`, or to stop it when tutor, PGN mode,
  engine-thinking, startup-idle, or stale-position rules say it is not needed.
- Tutor analysis is managed by `picotutor`; `_start_or_stop_analysis_as_needed()`
  only starts or stops the selected main engine analyser.
- Do not start engine `ContinuousAnalysis` while the playing engine is thinking
  about its move. Use `get_thinking_analysis()` / `PlayingContinuousAnalysis`
  for that path.
- In the normal user-turn path with Tutor active, `analyse()` reads Tutor output
  for the web Tutor line and leaves selected-engine `ContinuousAnalysis`
  stopped. The web Engine line retains the final snapshot published directly by
  `PlayingContinuousAnalysis` when the engine selected its move. With Tutor off,
  selected-engine `ContinuousAnalysis` supplies current engine analysis normally.
- `best_sent_depth` is a clock/DGT display optimization, not an analysis or CPU
  control. It remembers the depth, half-move number, and continuation move from
  the latest accepted clock analysis. When analysis restarts after a move, it
  prevents the new shallow results from immediately overwriting the deeper,
  still-useful continuation already shown on the clock. If no usable
  continuation is cached, new analysis is accepted immediately. As subsequent
  half-moves are entered, the comparison reduces the cached depth threshold by
  one per half-move so that fresh analysis can progressively replace it.
- Keep `best_sent_depth` limited to clock/DGT output. Web analysis is an
  independent, ungated stream intended to show the current Tutor or selected
  engine search growing in real time, with the correct source tag.
- Web analysis may publish up to three MultiPV lines from the selected source.
  Keep the compatibility fields and all clock/DGT output tied to the first PV;
  additional PVs belong only to the web ANALYSES tab.
- Once `WEB_ANALYSIS` is active, do not rebroadcast the clock/DGT
  `NEW_DEPTH`/`NEW_PV`/`NEW_SCORE` assembly as a second web payload. That
  legacy PV1 payload would overwrite MultiPV state and make the row flicker.
- Selected-engine MultiPV is enabled in the non-playing analysis workflows
  `Mode.PONDER`, `Mode.ANALYSIS`, `Mode.KIBITZ`, and `Mode.PGNREPLAY`. Do not
  make `ContinuousAnalysis` default to MultiPV 3, because it is also used in
  playing-mode and Tutor lifecycles. Tutor may expose the first three lines
  from its already-wider analysis without changing its requested width.
- On `aarch64`, the selected main engine's `ContinuousAnalysis` is capped at
  depth 30 whenever `eng_plays()` is false, including REMOTE and OBSERVE, to
  avoid indefinite Pi CPU load. All other selected-main-engine
  `ContinuousAnalysis` paths are capped at depth 40. Keep PicoTutor's
  separately configured depth policy unchanged.
- In `Mode.KIBITZ` and `Mode.ANALYSIS`, an entered move may match a move in the
  analysis calculated for the preceding position. Picochess then reuses that
  deeper continuation for the clock/DGT display, including its reply, score,
  and depth, while the Tutor or selected engine restarts analysis for the new
  position. The web ANALYSIS `T` or `E` line shows that fresh search growing
  from a lower depth, so it may temporarily report a lower depth than the
  physical clock. This difference is intentional; do not reset
  `best_sent_depth` merely to make the two displays agree. A deviation from the
  analysed lines and the existing position/lifecycle reset paths still clear
  the optimization.
- PGN replay autoplay currently piggybacks on this once-per-second analysis
  cycle. Analysis refresh calls that are only for engine switching must pass
  `allow_autoplay=False`.

## `picotutor.py` Analysis Driver

`PicoTutor` also uses `UciEngine`, so it has its own analyser lifecycle guard:
`_start_or_stop_as_needed()`. Treat it as the tutor-side equivalent of
`mainloop.py`'s `_start_or_stop_analysis_as_needed()`.

The tutor-side rule is:

- `set_mode()` and `set_analysis_enabled()` must reconcile tutor analysis by
  calling `_start_or_stop_as_needed()`.
- `_start_or_stop_as_needed()` must be the common path that starts tutor
  analysis when `_should_run_tutor()` is true and stops it otherwise.
- `_should_run_tutor()` should stay cheap and policy-focused: tutor analysis
  runs only when analysis is enabled, coach or watcher is on, and PicoTutor is
  either analysing both sides or it is the user's turn on the tutor board.
- PicoTutor analyses standard chess only. `tutor_analysis_allowed()` in
  `analysis_policy.py` combines that rule with the PONDER exclusion. With a
  chess variant selected, the selected engine supplies clock and web analysis;
  switching back to standard chess resyncs Tutor to the current game before its
  analysis resumes. Coach and Watcher menu settings stay unchanged.
- `PicoTutor.start()` may start `best_engine` deep analysis and the shallow
  `obvious_engine` helper when tutor is active. The architecture rule is that
  tutor `best_engine` replaces the selected engine's deep `ContinuousAnalysis`
  in tutor-driven paths.
- `PicoTutor.get_analysis()` should read the tutor `best_engine` buffer only if
  tutor analysis is enabled and the analyser is already running. It should not
  be used as a back door to start tutor analysis.
- When an announced engine move is still pending on a physical eboard and the
  user requests an alternative, roll the announced move back out of PicoTutor
  before starting the replacement search. Push the replacement into PicoTutor
  when it is announced so Tutor analysis owns the resulting user turn; a
  fallback resync must use the replacement position, not the still-unadvanced
  physical-board game.

If `UciEngine` analysis internals are updated again, preserve both lifecycle
guards: `mainloop.py` decides whether the selected main engine analyser should
run, and `picotutor.py` decides whether the tutor analyser should run. The CPU
saving behavior depends on those two decisions staying coordinated.

## `picotutor.py` Color-Side State

PicoTutor is designed to understand both sides of the board. Important tutor
analysis state is keyed by chess color (`chess.WHITE` / `chess.BLACK`) rather
than being stored as one global "user" value.

Preserve this color-side design:

- Keep important analysis snapshots, move lists, histories, PVs, hints, and
  alternative-best-move state separated by color.
- `analyse_both_sides=True` allows the tutor to evaluate both White and Black.
  This is required for non-playing analysis modes such as `Mode.ANALYSIS`,
  `Mode.KIBITZ`, and similar modes where there is no normal user-versus-engine
  split.
- `user_color` still matters when the engine is playing. With
  `analyse_both_sides=False`, tutor evaluates the user side and keeps the
  engine side in history with a fake/dummy tuple so pop/history logic remains
  color-consistent.
- Do not collapse color-keyed tutor state back into user-only state. That would
  break tutor-driven analysis modes where the tutor must analyse both sides.
- When adding new tutor state that follows analysis, move history, PV, hint, or
  evaluation data, prefer the existing `{color: ... for color in
  [chess.WHITE, chess.BLACK]}` pattern unless the value is truly global.

## Tutor Evaluations And PGN Save

Tutor move evaluations are persisted in `PicoTutor`, not recomputed during PGN
save. `get_user_move_eval()` both produces live feedback and records
PGN-facing evaluation data in `evaluated_moves`.

- `MIN_WATCHER_EVAL_DEPTH` is the inclusive quality gate for authoritative
  Tutor move evaluations. Its current value is 10, twice the obvious Tutor
  depth of 5: depth 10 is accepted and depths 0-9 are insufficient. Keep
  insufficient-depth results out of WATCHER, saved PGN NAGs/comments, and the
  up to three Tutor PV sidelines added to PGN nodes. Authoritative marked moves
  such as `!` and `!!` remain visible in WATCHER even when their CPL is zero.
- Preserve the retro/MAME exception to the minimum WATCHER evaluation depth.
  An exact deep-line `??` below `MIN_WATCHER_EVAL_DEPTH` must still be returned
  while playing a retro engine because the pre-send automatic-takeback path
  depends on that verdict. Mark it as insufficient-depth so it is not treated
  as an authoritative WATCHER row or saved PGN annotation. Do not extend this
  exception to non-retro engines or to other low-depth evaluation symbols.

Preserve this data flow:

- `evaluated_moves` is reset only for a new game and then accumulates evaluated
  move data during play or analysis.
- Its key is `(halfmove_nr, move, turn)`, where `turn` is the board turn after
  the move. PGN saving uses the move and turn as a checksum before annotating a
  node.
- Values may include NAG, CPL, score, mate, best move, user move,
  `deep_low_diff`, and `score_hist_diff`.
- `PgnDisplay.add_picotutor_evaluation()` consumes `picotutor.get_eval_moves()`
  at save time and writes tutor NAGs/comments into the PGN.
- Do not move this evaluation persistence into `PgnDisplay` or try to
  recompute tutor evaluations while saving. PGN saving should consume the tutor
  snapshot gathered during the actual game or analysis session.
- Keep `get_eval_mistakes()` based on the same stored data so the web UI and
  saved PGN stay consistent.

## Position Setup And PGN Save/Load

Position setup and persisted PGNs must preserve Picochess game history while
also honoring the timing-sensitive setup sequence required by MAME.

- `Position -> Scan` treats the physical eboard placement as a fresh position
  root. The placement supplies no move history.
- Browser `Position -> Set Pos` normally promotes the selected PGN prefix,
  including its move stack, into the live Picochess game.
- MAME Set Pos preserves the selected PGN prefix only when its Lua interface
  reports the `edit` capability. With `pos` but without `edit`, use the selected
  final FEN as a fresh live-game root so the adapter is not asked to
  batch-replay history.
- Scan and Set Pos with MAME use the eager setup sequence documented in
  `uci/AGENTS.md`; do not defer that position setup to the first search.
- As a temporary safety guard, browser Set Pos is rejected for a MAME engine
  while it is the engine's turn in a playing mode. The request returns `Set Pos
  is only for your turn` and requests the current engine move when the engine is
  still thinking. If an announced engine move is already pending on the
  physical board, reject Set Pos without requesting an alternative. This guard
  may be removed only after MAME setup explicitly cancels and awaits the old
  playing search without emitting a stale engine-failure result.
- An accepted Scan establishes a fresh root with no earlier history to restore.
  Clear any cached browser MAME-history snapshot instead of preserving the
  scanned FEN as a restore anchor.
- MAME Scan announces `please wait` while that eager engine setup completes,
  followed by `new position` and one `POSOK`. It does not announce `set
  pieces`, because the scanned eboard placement is already the target.
- With a physical eboard, Set Pos immediately arms
  `set_position_ack_pending` when the physical placement differs. Announce
  `please wait` during backend and engine setup, then announce `new position`
  followed by `set pieces` once setup is ready for the user. Keep the pending
  state until the board matches and emit one `POSOK` acknowledgement when
  synchronization completes. MAME engine selection also arms this guard when
  the last physical scan differs from its start position. Intermediate scans are
  setup input until the target is reached, even if they look like legal moves.

Explicit user-requested PGN saving is also a position-storage operation:

- Honor `Save Game` even when the move stack is empty. A custom root position
  without moves is still useful saved state, especially after MAME Set Pos.
- Build normal-chess saves with `chess.pgn.Game.from_board()`. It records a
  non-standard root with `SetUp "1"` and `FEN`, whether or not moves follow.
- An unfinished saved game retains `Result "*"` and the terminal `*` marker.
- Preserve the shared-header merge used by PGN saving. The constructed game
  does not independently contain all live user, engine, time-control, and
  other Picochess headers.
- Automatic end-of-game saving may retain its existing move-stack and mode
  guards. The empty-stack rule above applies to the explicit user Save Game
  action.

PGN loading has separate position, history, and mode rules:

- `PicoStop` absent means load all applicable mainline moves; a positive value
  loads that many half-moves; `PicoStop "0"` deliberately loads no moves and
  leaves the board at the PGN root.
- For ordinary Read Game, publish the PGN only through the loaded ply so
  browser live move entry and MCP agree with the live FEN. Consume `PicoStop`
  on this live copy so it does not truncate a later saved continuation.
  Keep the original game and stop tag in `state.loaded_pgn_game` for replay.
- A custom `FEN` must not by itself suppress moves. Start from the FEN and apply
  the mainline according to `PicoStop`, regardless of the selected engine.
- Read Game applies the selected mainline moves for modern engines and MAME
  engines that report `edit`. For MAME with `pos` but without `edit`, it first
  calculates the requested final position and then makes that FEN a fresh live
  root, keeping the backend, Tutor, and engine stackless together. The browser
  may still receive the preserved prefix through the presentation-only history
  projection described below.
- Normal Read Game with MAME uses the same eager `ucinewgame`, position, and
  readiness synchronization as Scan and Set Pos. Non-MAME loading keeps the
  normal python-chess-controlled command path.
- After a MAME process is reopened following a playing-engine failure,
  immediately repeat that eager synchronization. Preserve history for an
  `edit` interface. For `pos` without `edit`, synchronize the reopened process
  from the current final FEN and rebase the live game at the automatic-takeback
  completion or, as a fallback, immediately before the next search. This lets
  the takeback transaction consume its expected move before history is cleared.
- For pos-without-edit MAME, preserve the selected prefix on the server when
  Set Pos installs its validated board. Read Game truncates at its selected
  position; recovery composes any existing prefix before rebasing again.
- `web_history.py` projects that prefix plus the raw live PGN for browser
  transport only. Scope (game identity and rebase revision), matching root,
  variant and legal PGN validation guard the join. Keep backend caches raw.
- Activate that projection only when the selected engine is MAME, supports
  `pos`, lacks `edit`, and has a preserved snapshot in the current history
  scope. For modern engines, edit-capable MAME engines, missing snapshots, or
  stale game identity/revision, return the original raw message unchanged.
- Treat the projected PGN as a browser presentation model only. The backend
  starting position and move stack remain authoritative and must exactly match
  the engine; never alter either one merely to reproduce the longer browser
  history or its displayed move numbers.
- The browser receives one live presentation tree. Only its current endpoint
  permits live move entry under the existing board authority rules; historical
  navigation remains review and Set Pos explicitly promotes a selected node.
- New Game, Scan, root Set Pos and successful engine selection clear the prefix.
  Read Game establishes a new history scope. Engine recovery retains history.
- Server-side PGN saving, Tutor and engine boards do not use the projection.
- A successful explicit engine selection also clears preserved MAME history.
  A failed selection that falls back to the existing engine and automatic MAME
  crash recovery retain it.
- An unfinished loaded PGN (`*`, `?`, or no result) returns to the previous
  playing mode when possible, otherwise `Mode.NORMAL`, and must update
  `game_started`. A valid custom FEN does not override unfinished status.
- A completed custom-FEN PGN opens in `Mode.KIBITZ`. An explicit built-in replay
  request takes precedence and uses `Mode.PGNREPLAY`.
- Selecting a game or historical node only in the browser remains review-local;
  `Position -> Set Pos` is still required to promote that browser position to
  the backend. This is distinct from backend `Read Game`, which updates the
  live Picochess game directly.

## PONDER Position Checkpoints

Position checkpoints extend `Mode.PONDER`; they do not extend browser Explore.
The checkpoint mechanism is backend state and is deliberately board-independent,
but its demonstrated user-facing value is temporary analysis on a physical
eboard. In NOEBOARD/web-only use, browser Explore already provides the normal
disposable legal-variation workflow and should remain the primary control.

- Treat browser Explore as the browser-local equivalent of temporary PONDER
  analysis: it preserves the backend game while the browser follows a
  disposable legal variation. The contextual PONDER return command is still
  exposed in NOEBOARD for functional symmetry, testing, and any broader
  backend-analysis workflows users may discover.
- Keep browser Explore and PONDER checkpoints independent. Browser Explore may
  remain active while the backend and physical eboard are being used in
  `Mode.PONDER`.
- The current checkpoint implementation may continue to work in NOEBOARD mode.
  In that case logical restoration completes immediately; there is no physical
  `set pieces` synchronization phase.

- Every real transition from another interaction mode into `Mode.PONDER`
  automatically creates a fresh checkpoint and records the previous mode.
  Re-selecting PONDER while already there must not replace the checkpoint.
- Do not expose a separate Save Checkpoint command. The web UI exposes one
  contextual return command in the Mode menu only while PONDER has a compatible
  checkpoint, with or without a physical eboard.
- There is one session checkpoint. Restoring may reuse it while physical
  synchronization is in progress; leaving PONDER ends and clears it.
- Preserve the exact game position, move stack, active variant board, play
  mode, game lifecycle state, and stopped clock values.
- Treat restore as a single-owner transaction. Duplicate return commands and
  repeated matching eboard scans must not emit multiple `POSOK` messages or
  start more than one return-mode transition.
- An ordinary mode change out of PONDER means that the user accepts the current
  analysis position. Synchronize Tutor to that retained position, clear the
  checkpoint, and continue the requested transition without a confirmation
  prompt.
- The contextual return command restores the logical checkpoint first. With a
  physical eboard, then enter a protected physical-sync state: no board scan or
  analyser output may escape while the pieces still show the later PONDER
  position. Complete restoration only when the physical board matches, then
  emit `PICOTUTOR_MSG("POSOK")` and automatically return to the interaction
  mode saved by the checkpoint. With NOEBOARD, synchronization finishes
  immediately and the same contextual return control remains available.
- New Game, loading another game, changing variant, setting a live position
  outside PONDER, and ending a real game outside PONDER clear the checkpoint.
  Flexible setup and game-ending positions inside PONDER preserve it.
- `Mode.ANALYSIS` and `Mode.KIBITZ` have no checkpoint-specific behavior and
  continue to preserve and save their normal PGN move stacks.

Treat this lifecycle as a temporary analysis session. `Temporary analysis
active` means both that the backend has entered `Mode.PONDER` and that its
automatic checkpoint exists. Entering PONDER and saving must remain one ordered
backend transition, not independent browser requests. The return command is the
explicit rollback path; an ordinary mode change is the implicit commit path.

Selecting a historical PGN node in the web client is browser review only.
`Position -> Set Pos` is the explicit promotion path: it replaces the active
game with the selected PGN prefix and its move stack, so the original suffix is
no longer part of the live session. That is a new-continuation workflow, not a
temporary full-loaded-game checkpoint.

## PGN Replay Architectures

There are two PGN replay mechanisms. They serve a similar purpose but are not
the same code path.

- `Mode.PGNREPLAY` is the built-in replay mode added to step through a loaded
  PGN game. It uses PicoTutor's PGN game state to find the next move, supports
  autoplay, and may eventually replace the historical replay engine.
- The selected `"PGN Replay"` engine is the legacy replay engine. It behaves
  like a UCI engine from Picochess's point of view, but its purpose is to return
  moves from a PGN file rather than calculate chess moves.
- The legacy PGN replay engine does not provide normal analysis. Do not expect
  it to feed the analysis cycle like a real chess engine.
- When asking `UciEngine` for a new move from the legacy PGN replay engine, keep
  the special error/end-of-game handling. An engine error, `bestmove 0000`, or
  `ABORT`-like result may mean "the PGN game is ended", not necessarily "the
  engine crashed".
- Picochess reads PGN replay-engine metadata from the configured
  `pgn_game_file` so it can track headers, total halfmoves, and the PGN result.
  Preserve that metadata path when changing engine startup or level switching.
- Built-in `Mode.PGNREPLAY` end handling is separate from the legacy replay
  engine's `PGN_GAME_END` path. Do not merge those branches unless the legacy
  engine is intentionally removed.
- `Mode.PGNREPLAY` must not overwrite the normal `last_game.pgn`; it saves replay
  output separately as `last_replay.pgn`.
- Keep `allow_autoplay=False` on analysis refreshes that are only meant to
  restart analysis after engine changes. Those refreshes must not accidentally
  advance built-in PGN replay.

## Mode.PONDER Analysis Rules

- `Mode.PONDER` is analysis-only. It does not save a PGN move stack.
- In `Mode.PONDER`, analysis must always come from the currently selected main
  engine. A pending physical checkpoint restore temporarily suppresses stale
  analysis until the eboard matches the restored position.
- Tutor analysis must never be used in `Mode.PONDER`, even if watcher/coach is
  enabled.
- Do not push, pop, or reset Tutor for ordinary PONDER moves. Keep Tutor frozen
  at the checkpoint anchor. If a checkpoint is saved after the PONDER position
  has already changed, synchronize Tutor to that new anchor once; if PONDER is
  left without restoring, synchronize Tutor to the retained live position
  before the destination mode may enable it. Compare both FEN and move stack
  when deciding whether that synchronization is necessary.
- Entering `Mode.PONDER` must prevent tutor analysis from starting and must
  clear any stale tutor analysis shown in the web client.
- Web client and clock analysis shown in `Mode.PONDER` must reflect the
  selected engine, not tutor.
- In PONDER, `Position -> Side to move` and the quick switch-sides command
  change the current analysis position without clearing the checkpoint. They
  deliberately reset the current move stack and en-passant state.
- Takeback is always allowed in PONDER. The normal MAME, online-engine, and
  takeback-lock restrictions apply to playing modes, not flexible analysis.

## Pending Moves During Engine Selection

A standard engine switch in the same game and variant keeps an announced
physical-board move pending, including when startup falls back to the old
engine. Preserve the clock move, LEDs and web confirmation until the board
matches. Restore the clock move after setup only if still pending. Discard
the previous engine's predicted reply.

## Selecting A MAME Engine Starts A New Game

Switching to a MAME/retro emulation engine intentionally starts a new game
instead of continuing the current position and move history. This also applies
when switching from one MAME engine to another. For standard chess, the board
returns to the starting position with White to move and the user playing White.

- When a MAME selection resets the game, immediately guard a known mismatch
  on a connected placement-reporting board. Delay the Set Pieces prompt for
  four seconds and release input silently if the board matches before then.
  Skip this check for move-only Citrine and OSA boards and for noeboard. A later
  engine selection cancels the previous check and clears its correction state.
- This is expected behavior, not an engine-switch regression. AI agents doing
  manual, browser, or MCP testing must account for this reset and must not flag
  it as a bug or add tests that require the current game to survive selection
  of a MAME engine.
- Keep this behavior even when the selected MAME engine supports position
  setup. Explicit Scan, Set Pos, and Read Game are separate workflows; their
  position/history rules do not imply that engine selection preserves a game.
- MAME position setup can be slow on some hardware, particularly Raspberry Pi
  3, because adapters may set pieces one by one through Lua. Automatically
  restoring the current position during engine selection adds timing and
  compatibility risks. Do not change this policy or add a continue-game option
  unless the project owner explicitly requests it.
- A failed engine selection that falls back to the previous engine and
  automatic MAME crash recovery are separate paths. Do not apply this
  intentional new-game reset to recovery.

The decision in [issue #521](https://github.com/JohanSjoblom/picochess/issues/521)
is to retain the existing behavior and document it, with no code change.

## Non-Playing Mode Engine Switch Rules

- `eng_plays()` is false outside `NORMAL`, `BRAIN`, and `TRAINING`.
- When `NEW_ENGINE` happens in a mode where `eng_plays()` is false, analysis
  should continue after the engine switch.
- In `Mode.PONDER`, that means the newly selected engine must restart analysis
  and become the visible analysis source.
- Stale engine analysis from the previous engine should be cleared for the web
  client and clock display before fresh analysis arrives.
- The `best_sent_depth` optimization must be reset on engine switch so the new
  engine can send fresh depth updates immediately.

## Engine Manufacturer Menus

- Parse strict `; Manufacturer: <name>` directives in every engine INI, not
  only `retro.ini`. This also applies to future engine catalogs read through
  the common INI loader.
- Manufacturer grouping is decided independently for each catalog. If no
  engine in a catalog has manufacturer metadata, preserve the original flat
  engine list.
- If at least one engine in a catalog has manufacturer metadata, group entries
  without metadata under `Other`.
- Presentation sorting and grouping must retain stable indexes into the
  original engine catalogs; engine selection and persisted paths depend on
  those indexes.
- Keep the web menu and DGT/clock menu behavior aligned for Modern, Retro, and
  Special/Favorites catalogs.

## Engine Favorites

- `favorites.ini` remains the legacy Special catalog. Do not rename it or use
  it to persist the user's starred engines.
- Persist user favorites separately as the ordered `engine-favorites` list of
  exact INI section names (`profile_id`). Unknown saved IDs are ignored.
- Resolve duplicate profile IDs by catalog order (Modern, Retro, Special); the
  first occurrence wins. Different IDs remain distinct even when they point to
  the same executable.
- Favorites is a flat read-only selection list on the DGT clock. Edit it with
  the web star control without changing engines or resetting the game.
- Keep the dynamic Favorites list in user order and omit its empty DGT menu
  entry. Empty legacy `retro.ini` and `favorites.ini` files retain their
  existing Modern fallback behavior.

## Tutor Behavior Outside PONDER

- Non-`PONDER` modes keep their existing tutor behavior.
- If tutor is active in other non-playing modes such as `ANALYSIS`, `KIBITZ`,
  `OBSERVE`, or `PGNREPLAY`, tutor may remain the active analysis source.
- A selected-engine change in those tutor-driven modes should not be treated as
  a tutor policy change.
- A brief display reset is acceptable there; avoid adding complex branching just
  to preserve the previous display continuously.

## PGN Replay Guard

- Forced analysis refresh after `NEW_ENGINE` also applies to non-playing modes
  such as `PGNREPLAY`.
- Do not let that forced refresh trigger PGN autoplay side effects.
- Calls to `analyse()` made only to refresh analysis after `NEW_ENGINE` should
  use `allow_autoplay=False`.

## Engine Resource Updates

- Keep Linux runtime selection in `install-engines.sh` so fresh installs and
  staged updates use the same archives. Older glibc or libstdc++ selects
  v4.2.0 for small on both architectures and large including MAME on aarch64.
  Retain the four historical assets listed in `install-engines.md` during cleanup.
  Keep the updater's MAME startup check even for historical builds.
- On older x86_64 runtimes, resolve a requested `large` package before backup
  or download. Default to `small` interactively and reject unattended `large`.
  Confirmed x86_64 large uses the same current engine and MAME archives as Trixie.
  The main installer can run before cloning the repository. Keep its early
  selection function in sync with the standalone engine installer.
- Reject detected runtimes below glibc 2.34 or GLIBCXX_3.4.30 before
  installing engines. Web and DGT engine updates must check the unattended
  large selection before moving any resources. Only the main loop requests
  reboot, after successful backup and scheduling of the engine update.

- In `install-picochess.sh`, default/explicit `small` is for a fast initial
  installation. It must not back up, replace or downgrade existing engine
  resources. Only explicit `large` (including the legacy `lite` alias) requests
  the main installer's broad backup and reinstall. `noengines` skips both.
- `install-engines.sh` installs missing resource directories. A clean reinstall
  using `move-engines-to-backup.sh` requires manual restoration of user data.
  Roll back partial backup moves before returning failure. Keep the previous
  backup separate so optional resources cannot leak into a later small backup.
  Restore-all requires the architecture directory and skips absent optional
  resources. Explicit single-resource restores still require the requested backup.
- `update-engines.py` is the preservation workflow for existing Linux engine
  installations. Stage downloads before replacing live directories; preserve
  ROMs and artwork absent from the package, software-list subfolders, MAME
  settings, locally added engine binaries and their `engines.ini` entries,
  and selected retro/favorites menu entries, including older entries absent
  from the package. Refresh those menu entries from packaged catalog metadata
  without expanding or reducing the user's selection. Packaged engine and
  artwork files replace installed files at the same path, including Stockfish
  and LC0; do not add version-based exceptions for local builds. Packaged ROMs
  also replace installed ROMs at the same path; keep all other installed ROMs
  and recommend `./mess -verifyroms` after updating. Preserve installed
  per-entry comment lines in retro/favorites menus, including `; Comments:`
  notes, and include packaged comments for those selected entries.
- Keep unique backups of replaced directories and roll back a failed directory
  replacement. Do not silently overwrite previous update backups, prune ROMs,
  or replace a user's retro selection with the pack's default/full catalog.
- Packaged engine settings may be refreshed; retain their previous versions in
  the backup. Keep the preservation updater separate from clean installation.
- The Windows and macOS installers install official prebuilt Lc0 as an
  optional `Lc0` resource: the Windows CPU OpenBLAS build and, on macOS, the
  universal binary with `Backend = blas` (Apple Accelerate). Keep OpenBLAS
  as the installer default; an NVIDIA build is an explicit user choice in
  `update-engine-resources.md`. Install the same catalog entries as Linux. On
  Windows the extra entries are copies of `lc0.exe`, because symlinks need
  administrator rights; macOS uses symlinks. Validate every entry with a real
  search before installing, append catalog sections after Stockfish, and
  treat a failed Lc0 step as a warning that leaves Stockfish usable.
- Release archives are pinned by SHA-256 in the Linux, macOS and Windows
  installers and verified before unpacking. Publish `SHA256SUMS` with every
  release, and update the pinned values whenever an asset is added or
  re-uploaded under an existing tag; never add a bypass for the check.
- LC0 network weights are shared across architectures and operating systems.
  Install the complete archive only when the weights directory is missing.
  Do not inspect or repair individual networks. Refreshing weights requires
  moving the whole directory to backup first; existing collections are reused.

## Reference Branches

- `web-client-424` is a permanent side branch for accessibility reference
  material, especially older web-client behavior that may help users with poor
  eyesight on 7" 1024x600 touch screens.
- Do not merge `web-client-424` into `master` or feature branches. When it is
  useful, inspect it with `git diff` or copy only specific design ideas or files
  and adapt them to the current codebase.

## Touch Points

- `mainloop.py`
  - tutor/engine routing policy
  - `engine_mode()`
  - `analyse()`
  - `NEW_ENGINE` handling
- `picotutor.py`
  - tutor analysis enable/disable gate
- `server.py`
  - web analysis clear/reset handling
- `dgt/display.py`
  - clock-side cached analysis reset
- `web/picoweb/static/js/app.js`
  - frontend handling for cleared analysis sources

## Regression Checks

- Installer tests must explicitly isolate the repository path after parsing:
  `install-picochess.sh` assigns its own `REPO_DIR`. Mock privilege commands must
  record intended actions, never execute backup or installation scripts.
- Run unit tests through the repository virtual environment. Use
  `venv/bin/tox -e unit` for the full unit suite, or `venv/bin/python -m
  unittest ...` for focused unittest runs. Do not start with the system
  `python`/`python3`, because it may miss Picochess test dependencies such as
  `chess`, `configobj`, `flask`, and `asyncssh`.
- In `PONDER`, verify analysis comes from the selected engine and never tutor.
- In `PONDER`, switch engines mid-analysis and verify web and clock restart from
  the new engine cleanly.
- In tutor-active non-`PONDER` modes, verify existing tutor behavior still
  works.
- Good coverage modes for that regression are `KIBITZ` and `PGNREPLAY`.
