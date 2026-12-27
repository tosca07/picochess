# Copyright (C) 2013-2018 Jean-Francois Romang (jromang@posteo.de)
#                         Shivkumar Shivaji ()
#                         Jürgen Précour (LocutusOfPenguin@posteo.de)
#                         Johan Sjöblom (messier109@gmail.com)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

import base64
import datetime
import html as html_lib
import io
import time
import json
import logging
import os
import re
import ipaddress
import stat
import subprocess
import tempfile
from collections import OrderedDict
from typing import Any, Set, TypedDict
from urllib.parse import urlsplit
import asyncio
import platform
from web_history import history_scope, reset_history, preserve, project_message

import chess  # type: ignore
import chess.pgn as pgn  # type: ignore
import chess.polyglot  # type: ignore
import chess.variant  # type: ignore

import tornado.web  # type: ignore
import tornado.wsgi  # type: ignore
from tornado.websocket import WebSocketHandler  # type: ignore

from utilities import (
    Observable,
    DispatchDgt,
    DisplayMsg,
    hms_time,
    AsyncRepeatingTimer,
    keep_essential_headers,
    ensure_important_headers,
    get_opening_books,
    eboard_change_requires_manual_restart,
    is_latest_eboard_selection,
    new_eboard_selection,
    write_picochess_ini,
    version as pico_version,
)
from audio_volume import set_system_volume
from web.picoweb import picoweb as pw
from web.menu_translate import get_menu_catalog, get_menu_source_map, get_menu_text

from dgt.api import Dgt, DgtApi, Event, Message
from dgt.util import (
    PlayMode,
    Mode,
    ClockSide,
    GameResult,
    PicoCoach,
    PicoComment,
    TimeMode,
    Beep,
    Language,
    Theme,
    flip_board_fen,
    Voice,
)
from dgt.util import EBoard as EBoardType
from timecontrol import TimeControl
from dgt.board import Rev2Info
from dgt.iface import DgtIface
from eboard.eboard import EBoard as EBoardProtocol
from pgn import (
    VARIANT_BOARD_TYPES,
    ModeInfo,
    add_picotutor_variations_to_game,
    game_with_legal_pending_move,
    replay_variant_board,
)
import picotutor_constants as picotutor_c


def _supports_linux_host_integration(system_name: str | None = None) -> bool:
    """Return whether optional Linux host-management features are available."""
    return (system_name or platform.system()) == "Linux"


UploadHandler: type[tornado.web.RequestHandler] | None
pam: Any
if _supports_linux_host_integration():
    import pam as _pam  # type: ignore[import-not-found, import-untyped]
    from upload_pgn import UploadHandler as _LinuxUploadHandler

    pam = _pam
    UploadHandler = _LinuxUploadHandler
else:
    pam = None
    UploadHandler = None


# This needs to be reworked to be session based (probably by token)
# Otherwise multiple clients behind a NAT can all play as the 'player'
client_ips: list[str] = []


logger = logging.getLogger(__name__)
OBOOKSRV_BOOK_FILE = "obooksrv"
OBOOKSRV_BOOK_LABEL = "ObookSrv"
OBOOKSRV_DATA_FILE = os.path.join(os.path.dirname(__file__), "obooksrv", "opening.data")


class _BookMove(TypedDict):
    move: str
    count: int
    whitewins: int
    draws: int
    blackwins: int


class _WeightedBookMove(TypedDict):
    move: str
    count: int


def mame_history_will_be_rebased(shared: dict) -> bool:
    """Return whether the selected MAME can set positions but cannot replay moves."""
    system_info = shared.get("system_info") or {}
    capabilities = system_info.get("mame_capabilities") or {}
    return bool(
        system_info.get("is_mame")
        and capabilities.get("position")
        and not capabilities.get("edit")
    )


def mame_set_position_is_engine_turn(shared: dict) -> bool:
    """Return whether web Set Pos must wait for the selected MAME engine."""
    system_info = shared.get("system_info") or {}
    if not system_info.get("is_mame"):
        return False

    interaction_mode = system_info.get("interaction_mode")
    if isinstance(interaction_mode, Mode):
        interaction_mode = interaction_mode.name.lower()
    else:
        interaction_mode = str(interaction_mode or "").lower()
    if interaction_mode not in ("normal", "brain", "training"):
        return False

    play_mode = system_info.get("play_mode")
    if isinstance(play_mode, PlayMode):
        play_mode = "user_white" if play_mode == PlayMode.USER_WHITE else "user_black"
    else:
        play_mode = str(play_mode or "").lower()
    if play_mode not in ("user_white", "user_black"):
        return False

    live_fen = ((shared.get("last_dgt_move_msg") or {}).get("fen") or "").strip()
    try:
        side_to_move = chess.Board(live_fen).turn
    except (TypeError, ValueError):
        return False

    user_side = chess.WHITE if play_mode == "user_white" else chess.BLACK
    return side_to_move != user_side


def publish_preserved_mame_history(shared: dict, pgn_text: str, selected_fen: str, reason: str) -> bool:
    """Install a prefix for outgoing browser PGNs before a pos-only MAME rebase."""
    pgn_text = str(pgn_text or "").strip()
    if not pgn_text:
        return False
    try:
        snapshot = preserve(shared, pgn_text, selected_fen, reason)
    except (ValueError, TypeError):
        logger.warning("invalid MAME history snapshot: reason=%s", reason)
        reset_history(shared)
        return False
    logger.info("preserving MAME history for browser PGNs: reason=%s", snapshot["reason"])
    return True


def clear_preserved_mame_history(shared: dict) -> bool:
    """Discard obsolete presentation history and invalidate the previous scope."""
    removed = "preserved_mame_history" in shared
    reset_history(shared)
    return removed


INI_LINE_RE = re.compile(r"^\s*(#\s*)?([A-Za-z0-9_-]+)\s*=\s*(.*)$")
INI_COMMENT_RE = re.compile(r"^\s*#\s*(.+)$")
CHANNEL_REMOTE_AUTH_ACTIONS = frozenset(
    {
        "new_engine",
        "set_engine_favorite",
        "engine_menu_sort",
        "new_engine_book",
        "new_time",
        "picotutor",
        "set_mode",
        "lang",
        "beep",
        "set_voice",
        "set_player",
        "sys_shutdown",
        "sys_reboot",
        "sys_exit",
        "sys_update",
        "sys_update_engines",
        "display",
        "eboard",
        "wifi_hotspot",
        "bt_toggle",
        "bt_fix",
        "voice_speed",
        "voice_volume",
        "rspeed",
        "rsound",
        "rdisplay",
        "rwindow",
        "rview",
        "phone_speaker",
        "audio_backend",
    }
)

LINUX_ONLY_CHANNEL_ACTIONS = frozenset(
    {
        "sys_shutdown",
        "sys_reboot",
        "sys_update",
        "sys_update_engines",
        "wifi_hotspot",
        "bt_toggle",
        "bt_fix",
    }
)


def _coach_setting(value) -> str:
    if value in (PicoCoach.COACH_BRAIN, "brain", "Brain", 3):
        return "brain"
    if value in (PicoCoach.COACH_HAND, "hand", "Hand", 4):
        return "hand"
    if value in (PicoCoach.COACH_LIFT, "lift", "Lift", 2):
        return "lift"
    if value in (PicoCoach.COACH_ON, "on", "On", True, 1):
        return "on"
    return "off"


def _coach_event_value(setting: str):
    setting = (setting or "off").lower()
    if setting == "brain":
        return PicoCoach.COACH_BRAIN
    if setting == "hand":
        return PicoCoach.COACH_HAND
    if setting == "lift":
        return PicoCoach.COACH_LIFT
    if setting == "on":
        return PicoCoach.COACH_ON
    return PicoCoach.COACH_OFF


def _comment_setting(value) -> str:
    if value in (PicoComment.COM_ON_ALL, "all", "All"):
        return "all"
    if value in (PicoComment.COM_ON_ENG, "engine", "Engine", "single"):
        return "engine"
    return "off"


def _bounded_tutor_prob(value) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 50


def _bounded_tutor_choice(value, choices: tuple[int, ...]) -> int | None:
    """Accept only an explicitly offered experimental Tutor value."""
    if isinstance(value, bool):
        return None
    value_text = str(value).strip()
    allowed = {str(choice): choice for choice in choices}
    return allowed.get(value_text)


def _bounded_tutor_threads(value) -> int | None:
    raspberry_pi_arch = platform.machine().lower() in ("aarch64", "armv7l")
    choices = picotutor_c.DEEP_THREAD_CHOICES if raspberry_pi_arch else picotutor_c.DESKTOP_DEEP_THREAD_CHOICES
    return _bounded_tutor_choice(value, choices)


def _tutor_settings_from_shared(shared: dict | None) -> dict:
    shared = shared or {}
    watcher = bool(shared.get("tutor_watch_watcher", False))
    if "tutor_coach" in shared:
        coach = _coach_setting(shared.get("tutor_coach"))
    elif shared.get("tutor_watch_coach"):
        coach = _coach_setting(shared.get("tutor_watch_coach_pref", PicoCoach.COACH_ON))
    else:
        coach = "off"
    tutor_threads = picotutor_c.NUM_THREADS
    raspberry_pi_arch = platform.machine().lower() in ("aarch64", "armv7l")
    tutor_thread_choices = (
        picotutor_c.DEEP_THREAD_CHOICES if raspberry_pi_arch else picotutor_c.DESKTOP_DEEP_THREAD_CHOICES
    )
    tutor_multipv = picotutor_c.VALID_ROOT_MOVES
    tutor_depth = picotutor_c.DEEP_DEPTH
    picotutor = shared.get("picotutor")
    if picotutor:
        try:
            tutor_thread_choices = picotutor.get_deep_thread_choices()
            requested_threads = picotutor.get_requested_deep_threads()
            if requested_threads in tutor_thread_choices:
                tutor_threads = requested_threads
        except (AttributeError, TypeError, ValueError):
            pass
        try:
            requested_multipv = picotutor.get_requested_deep_multipv()
            if requested_multipv in picotutor_c.DEEP_MULTIPV_CHOICES:
                tutor_multipv = requested_multipv
        except (AttributeError, TypeError, ValueError):
            pass
        try:
            requested_depth = picotutor.get_requested_deep_depth()
            if requested_depth in picotutor_c.DEEP_DEPTH_CHOICES:
                tutor_depth = requested_depth
        except (AttributeError, TypeError, ValueError):
            pass
    settings = {
        "tutor_watcher": watcher,
        "tutor_coach": coach,
        "tutor_explorer": bool(shared.get("tutor_explorer", False)),
        "tutor_comment": _comment_setting(shared.get("tutor_comment", "off")),
        "tutor_prob": _bounded_tutor_prob(shared.get("tutor_prob", 50)),
        "tutor_threads": tutor_threads,
        "tutor_thread_choices": list(tutor_thread_choices),
        "tutor_multipv": tutor_multipv,
        "tutor_depth": tutor_depth,
    }
    settings["tutor_active"] = bool(settings["tutor_watcher"] or settings["tutor_coach"] != "off")
    return settings


def _store_tutor_coach(shared: dict, coach) -> None:
    coach_setting = _coach_setting(coach)
    shared["tutor_coach"] = coach_setting
    shared["tutor_watch_coach"] = coach_setting != "off"
    if coach_setting != "off":
        shared["tutor_watch_coach_pref"] = _coach_event_value(coach_setting)
    shared["tutor_watch_active"] = bool(shared.get("tutor_watch_watcher") or shared.get("tutor_watch_coach"))


def _store_tutor_comment(shared: dict, comment) -> None:
    shared["tutor_comment"] = _comment_setting(comment)


def _get_ini_path() -> str:
    return os.path.join(os.path.dirname(__file__), "picochess.ini")


def _get_picochess_config():
    from configobj import ConfigObj  # type: ignore[import-untyped]

    return ConfigObj(_get_ini_path(), default_encoding="utf8")


_favorite_save_lock = asyncio.Lock()


def _save_engine_favorite(profile_id: str, favorite: bool) -> list[str]:
    from configobj import ConfigObj  # type: ignore[import-untyped]
    from uci.engine_provider import EngineProvider

    ini_path = os.path.realpath(_get_ini_path())
    original = os.stat(ini_path)
    config = ConfigObj(ini_path, encoding="utf-8", file_error=True, raise_errors=True)
    saved = EngineProvider.parse_starred_ids(config.get("engine-favorites", EngineProvider.starred_profile_ids))
    if favorite and profile_id not in saved:
        saved.append(profile_id)
    elif not favorite and profile_id in saved:
        saved.remove(profile_id)
    value = json.dumps(saved, separators=(",", ":"))
    if config.get("engine-favorites") == value:
        return saved

    config["engine-favorites"] = value
    mode = stat.S_IMODE(original.st_mode)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(ini_path), delete=False) as temporary:
            temporary_path = temporary.name
            config.write(temporary)
            temporary.flush()
            os.chmod(temporary_path, mode)
            os.fsync(temporary.fileno())
        # Other settings may have been saved while the worker flushed the file.
        current = os.stat(ini_path)
        if current.st_mtime_ns != original.st_mtime_ns or not os.path.samestat(original, current):
            raise OSError("picochess.ini changed while saving favorites")
        os.replace(temporary_path, ini_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            os.unlink(temporary_path)
    return saved


def _bounded_voice_speed(value) -> int:
    try:
        return max(0, min(9, int(value)))
    except (TypeError, ValueError):
        return 2


def _bounded_voice_volume(value) -> int:
    try:
        return max(0, min(20, int(value)))
    except (TypeError, ValueError):
        return 14


def _voice_speaker_from_config(config, key: str) -> str:
    _, speaker = _voice_parts_from_config(config, key)
    return speaker


def _voice_parts_from_config(config, key: str) -> tuple[str, str]:
    raw = str(config.get(key, "")).strip()
    if not raw or raw.lower() in ("none", "mute"):
        return "", "mute"
    if ":" in raw:
        lang, speaker = raw.split(":", 1)
        return lang.strip().lower(), speaker.strip()
    return "", raw


def _voice_type_and_ini_key(value: str):
    voice_type_name = (value or "comp").strip().lower()
    voice_map = {
        "user": (Voice.USER, "user-voice"),
        "comp": (Voice.COMP, "computer-voice"),
    }
    return voice_map.get(voice_type_name, voice_map["comp"])


def _get_remote_ip(request) -> str:
    return request.remote_ip or ""


def _is_local_request(request) -> bool:
    return _get_remote_ip(request) in ("127.0.0.1", "::1")


_DEFAULT_PORTS = {"http": 80, "https": 443}


def _origin_key(scheme: str, netloc: str) -> tuple:
    """Scheme, hostname and effective port; raises ValueError for an invalid port."""
    parts = urlsplit("//" + netloc)
    return scheme, parts.hostname or "", parts.port or _DEFAULT_PORTS.get(scheme)


def _is_cross_origin_request(request) -> bool:
    """True when a browser reports that the request was sent by a page of another origin."""
    origin = request.headers.get("Origin")
    if origin is None:
        return False  # non-browser clients (relay, MCP server, curl) send no Origin
    # A reverse proxy must pass Host unchanged; X-Forwarded-Proto gives the scheme of a TLS-terminating
    # proxy. A cross-origin page cannot set that header without a CORS preflight, which Tornado refuses.
    scheme = request.headers.get("X-Forwarded-Proto", request.protocol).split(",")[0].strip().lower()
    try:
        parsed = urlsplit(origin)
        return _origin_key(parsed.scheme.lower(), parsed.netloc) != _origin_key(scheme, request.host)
    except ValueError:
        return True


def _is_private_request(request) -> bool:
    try:
        addr = ipaddress.ip_address(_get_remote_ip(request))
    except ValueError:
        return False
    return addr.is_private or addr.is_loopback or addr.is_link_local


def _display_text_from_label(label: str):
    """Create a DGT display-text object from a plain string."""
    text = str(label or "").strip() or " "
    return Dgt.DISPLAY_TEXT(
        web_text=text,
        large_text=text,
        medium_text=text,
        small_text=text,
        beep=False,
        maxtime=0,
        devs={"ser", "i2c", "web"},
        wait=False,
    )


def _translated_display_text(dgttranslate, text_id: str, fallback_label: str, *args):
    """Return a DGT display-text object, falling back to a plain label if translation is unavailable."""
    if dgttranslate is not None:
        translated = dgttranslate.text(text_id, *args)
        if repr(translated) == DgtApi.DISPLAY_TEXT:
            return translated
    return _display_text_from_label(fallback_label)


def _mode_label(mode: Mode) -> str:
    labels = {
        Mode.NORMAL: "Normal",
        Mode.TRAINING: "Training",
        Mode.BRAIN: "Ponder On",
        Mode.ANALYSIS: "Move Hint",
        Mode.KIBITZ: "Eval.Score",
        Mode.OBSERVE: "Observe",
        Mode.REMOTE: "Remote",
        Mode.ENGINE_MATCH: "Remote",
        Mode.PONDER: "Analysis",
        Mode.PGNREPLAY: "PGN Replay",
    }
    return labels.get(mode, "Mode")


def _mode_text(mode: Mode, dgttranslate):
    """Build the typed mode text used by interaction-mode events."""
    return _translated_display_text(dgttranslate, mode.value, _mode_label(mode))


def _time_control_text(tc_init: dict, dgttranslate):
    """Build the typed time-control text used by time-control events."""
    time_control = TimeControl(**{k: v for k, v in tc_init.items() if k != "internal_time"})
    if time_control.depth > 0:
        text_id = "B00_tc_depth"
    elif time_control.node > 0:
        text_id = "B00_tc_node"
    elif time_control.moves_to_go_orig > 0:
        text_id = "B00_tc_tourn"
    elif time_control.mode == TimeMode.BLITZ:
        text_id = "B00_tc_blitz"
    elif time_control.mode == TimeMode.FISCHER:
        text_id = "B00_tc_fisch"
    else:
        text_id = "B00_tc_fixed"
    return _translated_display_text(dgttranslate, text_id, time_control.get_list_text(), time_control.get_list_text())


def _engine_level_event(level_name: str, dgttranslate):
    """Build the canonical level event fired before a web engine change."""
    selected_level = str(level_name or "").strip()
    if selected_level:
        return Event.LEVEL(
            options={},
            level_text=_translated_display_text(dgttranslate, "B10_level", selected_level, selected_level),
            level_name=selected_level,
        )
    return Event.LEVEL(
        options={},
        level_text=_translated_display_text(dgttranslate, "N07_default", "Default", ""),
        level_name="",
    )


def _engine_change_events(eng: dict, level_name: str, dgttranslate):
    """Mirror the DGT-menu engine-change flow for web-triggered engine switches."""
    level_dict = eng.get("level_dict") or {}
    selected_level = str(level_name or "").strip()
    if selected_level not in level_dict:
        selected_level = ""
    options = level_dict.get(selected_level, {}) if selected_level else {}
    return (
        _engine_level_event(selected_level, dgttranslate),
        Event.NEW_ENGINE(
            eng=eng,
            eng_text=eng.get("text") or _display_text_from_label("Engine"),
            options=options,
            show_ok=True,
        ),
    )


def _engine_menu_payload() -> dict:
    """Serialize engine choices in presentation order without changing catalog indexes."""
    from uci.engine_provider import EngineProvider

    engines = []

    def _entry(engine, category, manufacturer=""):
        return {
            "profile_id": engine.get("profile_id", ""),
            "name": engine.get("name", ""),
            "file": engine.get("file", ""),
            "elo": engine.get("elo", ""),
            "levels": list(engine.get("level_dict", {}).keys()),
            "category": category,
            "manufacturer": manufacturer,
            "is_favorite": engine.get("profile_id", "") in EngineProvider.starred_profile_ids,
        }

    def _extend_category(catalog, category):
        groups = EngineProvider.get_engine_groups(catalog)
        if groups:
            for group in groups:
                engines.extend(
                    _entry(catalog[index], category, group["manufacturer"])
                    for index in group["engine_indexes"]
                )
            return
        engines.extend(
            _entry(catalog[index], category)
            for index in EngineProvider.get_flat_engine_indexes(catalog)
        )

    _extend_category(EngineProvider.modern_engines, "modern")
    _extend_category(EngineProvider.retro_engines, "retro")
    _extend_category(EngineProvider.favorite_engines, "special")
    engines.extend(_entry(engine, "favorites") for engine in EngineProvider.starred_engines)
    return {"engines": engines, "engine_menu_sort": EngineProvider.engine_menu_sort}


def _current_engine_metadata(shared: dict) -> dict:
    """Return the live engine metadata shown by the web Engine Info panel."""
    system_info = shared.get("system_info", {})
    return {
        "engine_name": system_info.get("engine_name", ""),
        "engine_elo": system_info.get("engine_elo", ""),
        "engine_level": shared.get("game_info", {}).get("level_name", ""),
    }


def _current_engine_menu_settings(shared: dict) -> dict:
    """Return stable web-menu identity for the selected engine."""
    from uci.engine_provider import EngineProvider

    selected: dict[str, object] = {}
    dgtmenu = shared.get("dgtmenu")
    if dgtmenu is not None:
        try:
            selected = dgtmenu.get_engine() or {}
        except (AttributeError, IndexError):
            selected = {}

    system_info = shared.get("system_info", {})
    engine_file = str(selected.get("file", "") or "")
    engine_name = str(selected.get("name", "") or system_info.get("engine_name", "") or "")
    match = None
    match_category = ""
    for category, catalog in (
        ("modern", EngineProvider.modern_engines),
        ("retro", EngineProvider.retro_engines),
        ("special", EngineProvider.favorite_engines),
    ):
        for engine in catalog:
            same_file = bool(engine_file) and engine.get("file", "") == engine_file
            same_name = not engine_file and engine_name and engine.get("name", "") == engine_name
            if same_file or same_name:
                match = engine
                match_category = category
                break
        if match is not None:
            break

    if match is not None:
        engine_file = str(match.get("file", engine_file))
        engine_name = str(match.get("name", engine_name))

    return {
        "engine_file": engine_file,
        "engine_name": engine_name,
        "engine_category": match_category,
        "engine_manufacturer": str((match or {}).get("manufacturer", "")),
    }


def _web_time_control_settings(tc_init: dict) -> dict:
    """Serialize the selected time control for exact web-picker matching."""
    if not tc_init:
        return {}

    depth = int(tc_init.get("depth") or 0)
    node = int(tc_init.get("node") or 0)
    moves = int(tc_init.get("moves_to_go") or 0)
    blitz = int(tc_init.get("blitz") or 0)
    fixed = int(tc_init.get("fixed") or 0)
    fischer = int(tc_init.get("fischer") or 0)
    blitz2 = int(tc_init.get("blitz2") or 0)
    mode = tc_init.get("mode")

    if depth:
        return {"mode": "depth", "value": depth}
    if node:
        return {"mode": "nodes", "value": node}
    if moves:
        return {"mode": "tournament", "value": f"{moves} {blitz} {blitz2} {fischer}"}
    if mode == TimeMode.FISCHER:
        return {"mode": "fischer", "value": [blitz, fischer]}
    if mode == TimeMode.BLITZ:
        return {"mode": "blitz", "value": blitz}
    if mode == TimeMode.FIXED:
        return {"mode": "fixed", "value": fixed}
    return {}


def _engine_menu_labels(dgttranslate) -> dict:
    """Return translated labels for the web engine-menu overlay."""
    language = getattr(dgttranslate, "language", "en") if dgttranslate else "en"

    labels = {
        "categories": {
            "modern": get_menu_text(language, "engine.modern"),
            "retro": get_menu_text(language, "engine.retro"),
            "special": get_menu_text(language, "engine.special"),
            "favorites": get_menu_text(language, "engine.favorites"),
            "sort": get_menu_text(language, "engine.sort_order"),
            "info": get_menu_text(language, "engine.info"),
        },
        "sort_options": {
            "file": get_menu_text(language, "engine.file_order"),
            "engine": get_menu_text(language, "engine.engine_name"),
            "manufacturer": get_menu_text(language, "engine.manufacturer"),
        },
    }
    return labels


def _apply_engine_menu_sort(shared: dict, sort_order: str):
    """Persist and apply a valid live Retro-menu presentation order."""
    from uci.engine_provider import EngineProvider

    requested = str(sort_order or "").strip().lower()
    if requested not in ("file", "engine", "manufacturer"):
        return None
    dgtmenu = shared.get("dgtmenu")
    selected = dgtmenu.set_engine_menu_sort(requested) if dgtmenu else EngineProvider.set_engine_menu_sort(requested)
    write_picochess_ini("engine-menu-sort", selected)
    shared.setdefault("system_info", {})["engine_menu_sort"] = selected
    return selected


def _text_to_label(text_obj) -> str:
    """Extract a plain string from a DGT Text object or passthrough if already a str."""
    if text_obj is None:
        return ""
    if isinstance(text_obj, str):
        return text_obj.strip()
    for attr in ("web_text", "large_text", "medium_text"):
        val = getattr(text_obj, attr, None)
        if val and str(val).strip():
            return str(val).strip()
    return ""


def _sorted_opening_books():
    """Return opening books alphabetically by their visible label."""
    def _sort_key(book):
        book_file = str(book.get("file", "")).strip()
        label = _text_to_label(book.get("text")) or os.path.basename(book_file)
        return label.casefold(), book_file.casefold()

    return sorted(get_opening_books(), key=_sort_key)


def _web_book_choices():
    """Return the web book-picker choices including the ObookSrv pseudo-entry."""
    books = [{"index": 0, "file": OBOOKSRV_BOOK_FILE, "label": OBOOKSRV_BOOK_LABEL}]
    for offset, book in enumerate(_sorted_opening_books(), start=1):
        books.append(
            {
                "index": offset,
                "file": book.get("file", ""),
                "label": _text_to_label(book.get("text")),
            }
        )
    return books


def _configured_engine_book_file() -> str:
    """Read the configured engine book from picochess.ini."""
    try:
        _, _, _, entries_map = _load_ini_entries()
    except OSError:
        return ""
    entry = entries_map.get("book")
    if not entry or not entry.get("enabled", True):
        return ""
    return str(entry.get("value", "")).strip()


def _engine_book_choices():
    """Return the real engine-book choices, excluding the ObookSrv pseudo-entry."""
    choices = []
    for index, book in enumerate(_sorted_opening_books()):
        choices.append(
            {
                "index": index,
                "file": book.get("file", ""),
                "label": _text_to_label(book.get("text")),
            }
        )
    return choices


def _select_engine_book(book_file: str):
    """Resolve a real engine-book file to the matching configured book entry."""
    selected_file = str(book_file or "").strip()
    library = _sorted_opening_books()
    if not library:
        return None
    for index, book in enumerate(library):
        if book.get("file", "") == selected_file:
            return {
                "index": index,
                "file": book.get("file", ""),
                "label": _text_to_label(book.get("text")),
                "text": book.get("text"),
                "book": book,
            }
    return None


def _select_web_book(index: int):
    """Resolve a web book-picker index to a concrete web choice."""
    books = _web_book_choices()
    if not books:
        return {"index": 0, "file": "", "label": ""}
    try:
        resolved_index = int(index)
    except (TypeError, ValueError):
        resolved_index = 0
    resolved_index = max(0, min(resolved_index, len(books) - 1))
    return books[resolved_index]


def _update_web_book_selection(shared: dict | None, index: int):
    """Update only the web client's book-explorer selection, not the engine book."""
    selected = _select_web_book(index)
    if shared is not None:
        shared["web_book_file"] = selected.get("file", OBOOKSRV_BOOK_FILE)
    return selected


def _apply_web_analysis_state(shared: dict, analysis, reset_engine_analysis_state=None):
    """Update cached web-analysis state and return the payload to send to clients."""
    if analysis is None:
        shared.pop("analysis_state_tutor", None)
        shared.pop("analysis_state_engine", None)
        shared.pop("analysis_state", None)
        shared.pop("suppress_engine_analysis", None)
        if reset_engine_analysis_state is not None:
            reset_engine_analysis_state()
        shared["analysis_web_enabled"] = True
        return None

    analysis_payload = dict(analysis)
    source = analysis_payload.get("source", "engine")
    if source == "engine" and _web_mode_has_single_engine_pv(shared):
        analysis_payload = _first_engine_analysis_line(analysis_payload)
    shared["suppress_engine_analysis"] = bool(analysis_payload.get("suppress_engine_line"))
    if analysis_payload.get("clear"):
        if source == "tutor":
            shared.pop("analysis_state_tutor", None)
        else:
            shared.pop("analysis_state_engine", None)
            shared.pop("analysis_state", None)
            if reset_engine_analysis_state is not None:
                reset_engine_analysis_state()
    else:
        if "fen" not in analysis_payload and "last_dgt_move_msg" in shared:
            analysis_payload["fen"] = shared["last_dgt_move_msg"].get("fen")
        if source == "tutor":
            shared["analysis_state_tutor"] = analysis_payload
        else:
            # WEB_ANALYSIS is the authoritative rich engine payload.  Drop the
            # legacy NEW_PV/NEW_SCORE cache so reconnects cannot replay a stale
            # single-PV payload immediately after the current MultiPV state.
            shared.pop("analysis_state", None)
            shared["analysis_state_engine"] = analysis_payload
    shared["analysis_web_enabled"] = True
    return analysis_payload


def _web_mode_has_single_engine_pv(shared: dict) -> bool:
    mode = shared.get("game_info", {}).get("interaction_mode")
    return mode in (Mode.NORMAL, Mode.BRAIN, Mode.TRAINING, Mode.ENGINE_MATCH)


def _first_engine_analysis_line(analysis: dict) -> dict:
    """Keep the existing PV1 fields while removing lines from an older MultiPV search."""
    lines = analysis.get("lines")
    if not isinstance(lines, list) or len(lines) <= 1:
        return analysis
    return {**analysis, "lines": lines[:1]}


def _limit_cached_engine_analysis_to_one_line(shared: dict) -> dict | None:
    """Trim the server cache when Play resumes, including for reconnects and SHOW."""
    cached = shared.get("analysis_state_engine")
    if not isinstance(cached, dict):
        return None
    limited = _first_engine_analysis_line(cached)
    if limited is cached:
        return None
    shared["analysis_state_engine"] = limited
    return limited


def _clock_event(shared: dict, text, running: bool = False, game_result: bool = False):
    """Cache clock display state and build the websocket payload."""
    shared["clock_text"] = text
    shared["clock_running"] = bool(running)
    shared["clock_game_result"] = bool(game_result)
    return {
        **({"game_result": True} if game_result else {}),
        "event": "Clock",
        "msg": text,
        "running": shared["clock_running"],
        "menu_active": _clock_menu_active(shared),
    }


def _active_eboard_name() -> str:
    """Display name of the board interface selected at startup."""
    labels = {
        EBoardType.DGT: "DGT",
        EBoardType.CERTABO: "Certabo",
        EBoardType.CHESSLINK: "ChessLink",
        EBoardType.CHESSNUT: "Chessnut",
        EBoardType.ICHESSONE: "iChessOne",
        EBoardType.CITRINE: "Novag Citrine",
        EBoardType.OSA: "Saitek OSA",
        EBoardType.NOEBOARD: "No e-board",
    }
    return labels.get(ModeInfo.get_eboard_type(), "DGT")


def _eboard_status_event(shared: dict, eboard: str, msg: str | None = None):
    """Cache the physical-board status so reconnecting clients can recover it."""
    payload = {"event": "Status", "eboard": eboard}
    if msg is not None:
        payload["msg"] = msg
    shared["eboard_status"] = payload
    return payload


def _clock_menu_active(shared: dict) -> bool:
    """Return whether the physical-clock menu is currently being shown."""
    dgtmenu = shared.get("dgtmenu")
    return bool(dgtmenu and (dgtmenu.inside_main_menu() or dgtmenu.inside_updt_menu()))


def _truthy_web_arg(value: str) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _validate_setup_position_fen(fen: str, uci960_hint: bool = False) -> tuple[chess.Board, bool]:
    fen = (fen or "").strip()
    if not fen:
        raise ValueError("Missing FEN argument")
    if len(fen) > 200:
        raise ValueError("FEN argument is too large")

    chess960_order = [uci960_hint, False, True]
    seen = set()
    statuses = []
    for chess960 in chess960_order:
        if chess960 in seen:
            continue
        seen.add(chess960)
        try:
            board = chess.Board(fen, chess960=chess960)
        except ValueError as exc:
            statuses.append(str(exc))
            continue
        if board.is_valid():
            return board, bool(chess960 or board.has_chess960_castling_rights())
        statuses.append(str(board.status()))

    raise ValueError("Invalid FEN position: " + ", ".join(statuses))


def _build_scanned_setup_board(
    board_fen: str,
    side_to_play: bool,
    castling: str,
    uci960_enabled: bool,
) -> chess.Board:
    board_fen = (board_fen or "").strip()
    if not board_fen or board_fen == "8/8/8/8/8/8/8/8":
        raise ValueError("No valid board position scanned")

    fen = f"{board_fen} {'w' if side_to_play else 'b'} {castling or '-'} - 0 1"
    board = chess.Board(fen, chess960=uci960_enabled)
    board.set_fen(board.fen())  # let python-chess discard impossible castling rights
    if not board.is_valid():
        raise ValueError(f"Invalid scanned board position: {board.status()}")
    return board


def _orient_scanned_board_fen(
    board_fen: str,
    board_reversed: bool,
    eboard_type: EBoardType,
    raw_board_fen: bool,
) -> str:
    return flip_board_fen(board_fen) if board_reversed else board_fen


def _retag_setup_position_side(
    fen: str,
    side_to_play: bool,
    uci960_hint: bool = False,
) -> tuple[chess.Board, bool]:
    board, uci960_enabled = _validate_setup_position_fen(fen, uci960_hint)
    retagged_fen = "{} {} {} - {} {}".format(
        board.board_fen(),
        "w" if side_to_play else "b",
        board.castling_xfen(),
        board.halfmove_clock,
        board.fullmove_number,
    )
    return _validate_setup_position_fen(retagged_fen, uci960_enabled or uci960_hint)


def _cached_setup_position_fen(shared: dict) -> str:
    last = (shared or {}).get("last_dgt_move_msg") or {}
    if last.get("event") == "Game" and last.get("move") == "0000":
        return last.get("fen", "")
    return ""


def _same_position(left: chess.Board, right: chess.Board) -> bool:
    return (
        left.board_fen() == right.board_fen()
        and left.turn == right.turn
        and left.castling_rights == right.castling_rights
        and left.ep_square == right.ep_square
    )


def _board_from_web_pgn_prefix(
    pgn_text: str, selected_fen: str, uci960_hint: bool = False
) -> tuple[chess.Board, bool]:
    pgn_text = (pgn_text or "").strip()
    if not pgn_text:
        raise ValueError("Missing PGN prefix")
    if len(pgn_text) > 200000:
        raise ValueError("PGN prefix is too large")

    game = pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("Invalid PGN prefix")
    if getattr(game, "errors", None):
        raise ValueError("Invalid PGN prefix")

    headers = game.headers
    header_uci960 = str(headers.get("Variant", "")).lower() == "chess960"
    target_board, uci960_enabled = _validate_setup_position_fen(selected_fen, uci960_hint or header_uci960)

    board = game.board()
    for move in game.mainline_moves():
        board.push(move)
    if not _same_position(board, target_board):
        raise ValueError("PGN prefix does not end at the selected FEN")

    board.chess960 = bool(uci960_enabled or header_uci960)
    return board, bool(board.chess960)


def _reject_history_illegal_in_variant(board: chess.Board, variant: str) -> None:
    """Raise ValueError when a Set Pos move history cannot be replayed under the active variant's rules."""
    board_type = VARIANT_BOARD_TYPES.get(variant)
    if board_type is None:
        return
    # The PGN prefix is parsed with standard rules; the live variant board must replay the same moves.
    standard_board = board.root()
    variant_board = board_type(standard_board.fen())
    for move in board.move_stack:
        if not variant_board.is_legal(move):
            move_number = f"{standard_board.fullmove_number}{'.' if standard_board.turn else '...'}"
            raise ValueError(f"Move {move_number} {standard_board.san(move)} is illegal in {variant}")
        variant_board.push(move)
        standard_board.push(move)


def _channel_action_requires_remote_auth(action: str) -> bool:
    """Require remote auth for settings/admin actions exposed through /channel."""
    return action in CHANNEL_REMOTE_AUTH_ACTIONS


async def _require_auth_if_remote(handler, realm: str) -> bool:
    if _is_local_request(handler.request):
        return True
    if pam is None:
        handler.set_status(503)
        handler.finish("Remote authentication is unavailable on this platform")
        return False
    auth_header = handler.request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Basic "):
        handler.set_status(401)
        handler.set_header("WWW-Authenticate", f'Basic realm="{realm}"')
        handler.finish("Authentication required")
        return False
    try:
        auth_decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
        username, password = auth_decoded.split(":", 1)
    except Exception:
        handler.set_status(401)
        handler.set_header("WWW-Authenticate", f'Basic realm="{realm}"')
        handler.finish("Authentication required")
        return False
    # PAM blocks (pam_unix delays failed logins), so keep it off the shared event loop.
    if not await asyncio.to_thread(pam.pam().authenticate, username, password):
        handler.set_status(401)
        handler.set_header("WWW-Authenticate", f'Basic realm="{realm}"')
        handler.finish("Authentication required")
        return False
    handler.current_user = username
    return True


def _parse_ini_entries(lines):
    entries = {}
    pending_help = []
    for idx, line in enumerate(lines):
        if not line.strip():
            pending_help = []
            continue
        match = INI_LINE_RE.match(line)
        if not match:
            comment_match = INI_COMMENT_RE.match(line)
            if comment_match:
                pending_help.append(comment_match.group(1).strip())
            else:
                pending_help = []
            continue
        enabled = match.group(1) is None
        key = match.group(2)
        value = match.group(3).strip()
        help_text = " ".join(pending_help).strip() if pending_help else ""
        data = {
            "key": key,
            "value": value,
            "enabled": enabled,
            "line_index": idx,
            "help": help_text,
        }
        if key not in entries:
            entries[key] = data
        else:
            if enabled or not entries[key]["enabled"]:
                entries[key] = data
        pending_help = []
    return entries


def _load_ini_entries():
    ini_path = _get_ini_path()
    with open(ini_path, "r", encoding="utf-8") as ini_file:
        lines = ini_file.readlines()
    entries_map = _parse_ini_entries(lines)
    entries = sorted(entries_map.values(), key=lambda entry: entry["line_index"])
    return ini_path, lines, entries, entries_map


def _allow_onboard_without_auth() -> bool:
    try:
        _, _, _, entries_map = _load_ini_entries()
    except OSError:
        return True
    entry = entries_map.get("allow-onboard-without-auth")
    if not entry or not entry.get("enabled", True):
        return True
    value = str(entry.get("value", "")).strip().lower()
    return value in ("1", "true", "yes", "on")


class ServerRequestHandler(tornado.web.RequestHandler):
    def initialize(self, shared=None):
        self.shared = shared

    def prepare(self):
        # CSRF guard: localhost skips auth and browsers resend cached Basic auth to cross-site POSTs.
        if self.request.method == "POST" and _is_cross_origin_request(self.request):
            raise tornado.web.HTTPError(403)

    def data_received(self, chunk):
        pass


class OpponentControls(ServerRequestHandler):
    """Human controls. Only the authenticated participant socket can supply game state."""

    def get(self):
        session = self.shared["opponents"]
        self.set_header("Cache-Control", "no-store")
        if session.active and session.handler is None:
            raise tornado.web.HTTPError(503)
        if not session.active:
            self.write({"active": False})
            return
        data = session.snapshot or {}
        self.write(dict(
            active=True, phase=session.phase, services=session.choices(), selected=session.selected,
            selection=session.saved.get("selection"), physical=session.handler.physical,
            correction=session.correct, pending=session.pending.uci() if session.pending else None,
            board=session.board.board_fen() if data else None, turn=chess.COLOR_NAMES[session.board.turn],
            clock=session.clock() if data else None,
            game={key: data.get(key) for key in ("game_id", "revision", "white", "black", "moves",
                                                 "user_color", "result", "draw_offer")},
        ))

    async def post(self):
        if not await _require_auth_if_remote(self, "Control"):
            return
        session = self.shared["opponents"]
        if not session.handler:
            raise tornado.web.HTTPError(503)
        try:
            data = json.loads(self.request.body)
            if not isinstance(data, dict):
                raise ValueError()
            await session.handler.control(data["action"], data)
        except (ValueError, KeyError, TypeError, AttributeError):
            raise tornado.web.HTTPError(409, "Opponent action unavailable")
        self.write({"success": True})


class ChannelHandler(ServerRequestHandler):

    async def process_board_scan(self):
        """Simulate exact DGT menu steps for position setup"""
        try:
            # Get parameters from web sliders
            side_to_play = self.get_argument("sideToPlay", "true").lower() == "true"
            board_reversed = self.get_argument("boardSide", "false").lower() == "true"
            uci960_enabled = self.get_argument("uci960", "false").lower() == "true"

            # Get castling rights from web sliders
            white_castle_king = self.get_argument("whiteCastleKing", "true").lower() == "true"
            white_castle_queen = self.get_argument("whiteCastleQueen", "true").lower() == "true"
            black_castle_king = self.get_argument("blackCastleKing", "true").lower() == "true"
            black_castle_queen = self.get_argument("blackCastleQueen", "true").lower() == "true"

            # Build castling rights string for FEN
            castling = ""
            if white_castle_king:
                castling += "K"
            if white_castle_queen:
                castling += "Q"
            if black_castle_king:
                castling += "k"
            if black_castle_queen:
                castling += "q"
            if not castling:
                castling = "-"

            fen = self.shared.get("dgt_fen")
            if not fen:
                logger.error("No valid board position scanned")
                return None

            fen = _orient_scanned_board_fen(
                fen,
                board_reversed=board_reversed,
                eboard_type=ModeInfo.get_eboard_type(),
                raw_board_fen=bool(self.shared.get("dgt_fen_raw", False)),
            )

            try:
                bit_board = _build_scanned_setup_board(fen, side_to_play, castling, uci960_enabled)
                normalized_fen = bit_board.fen()
                await Observable.fire(
                    Event.SETUP_POSITION(fen=normalized_fen, uci960=uci960_enabled, from_scan=True)
                )
                return normalized_fen

            except Exception as fen_error:
                logger.error(f"FEN validation error: {fen_error}")
                return None

        except Exception as e:
            logger.error(f"Error in process_board_scan: {e}")
            return None

    async def process_console_command(self, raw):
        cmd = raw.lower()

        try:
            # Here starts the simulation of a dgt-board!
            # Let the user send events like the board would do
            if cmd.startswith("fen:"):
                fen = raw.split(":")[1].strip()
                # dgt board only sends the basic fen => be sure it's same no matter what fen the user entered
                fen = fen.split(" ")[0]
                bit_board = chess.Board()  # valid the fen
                bit_board.set_board_fen(fen)
                await Observable.fire(Event.KEYBOARD_FEN(fen=fen))
            # end simulation code
            elif cmd.startswith("go"):
                if "last_dgt_move_msg" in self.shared:
                    fen = self.shared["last_dgt_move_msg"]["fen"].split(" ")[0]
                    await Observable.fire(Event.KEYBOARD_FEN(fen=fen))
            else:
                # Event.KEYBOARD_MOVE tranfers "move" to "fen" and then continues with "Message.DGT_FEN"
                if re.match(r"^([a-h][1-8])\1$", cmd):
                    square = chess.parse_square(cmd[:2])
                    move = chess.Move(square, square)
                else:
                    move = chess.Move.from_uci(cmd)
                await Observable.fire(Event.KEYBOARD_MOVE(move=move))
        except (ValueError, IndexError):
            logger.warning("Invalid user input [%s]", raw)

    async def post(self):
        action = self.get_argument("action")
        if self.shared and self.shared.get("opponents") and self.shared["opponents"].active:
            raise tornado.web.HTTPError(409, "External game controls only")
        logger.info(f"POST recibido con action: {action}")
        dgttranslate = self.shared.get("dgttranslate") if self.shared else None
        dgtmenu = self.shared.get("dgtmenu") if self.shared else None
        if _channel_action_requires_remote_auth(action):
            if not await _require_auth_if_remote(self, "Control"):
                return
        if action in LINUX_ONLY_CHANNEL_ACTIONS and not _supports_linux_host_integration():
            self.set_status(501)
            self.write({"success": False, "error": "This system action is available only on Linux"})
            return

        if action == "broadcast":
            if not await _require_auth_if_remote(self, "Broadcast"):
                return
            try:
                fen = self.get_argument("fen")
                pgn_str = self.get_argument("pgn")
            except tornado.web.MissingArgumentError as e:
                logger.warning("broadcast missing argument: %s", e)
                self.set_status(400)
                return
            result = {
                "event": "Broadcast",
                "msg": "Position from Spectators!",
                "pgn": pgn_str,
                "fen": fen,
            }
            EventHandler.write_to_clients(result)
        elif action == "move":
            try:
                move = chess.Move.from_uci(
                    self.get_argument("source") + self.get_argument("target") + self.get_argument("promotion")
                )
                await Observable.fire(Event.REMOTE_MOVE(move=move, fen=self.get_argument("fen")))
            except (tornado.web.MissingArgumentError, ValueError) as e:
                logger.warning("move action error: %s", e)
                self.set_status(400)
                return
        elif action == "promotion":
            try:
                move = chess.Move.from_uci(
                    self.get_argument("source") + self.get_argument("target") + self.get_argument("promotion")
                )
                await Observable.fire(Event.PROMOTION(move=move, fen=self.get_argument("fen")))
            except (tornado.web.MissingArgumentError, ValueError) as e:
                logger.warning("promotion action error: %s", e)
                self.set_status(400)
                return
        elif action == "clockbutton":
            await Observable.fire(Event.KEYBOARD_BUTTON(button=self.get_argument("button"), dev="web"))
        elif action == "room":
            inside = self.get_argument("room") == "inside"
            await Observable.fire(Event.REMOTE_ROOM(inside=inside))
        elif action == "command":
            await self.process_console_command(self.get_argument("command"))
        elif action == "new_game":
            try:
                pos960 = int(self.get_argument("pos960", "518"))
            except (TypeError, ValueError):
                pos960 = 518
            await Observable.fire(Event.NEW_GAME(pos960=pos960))
        elif action == "tutor_watch":
            active = self.get_argument("active", "false").lower() == "true"
            current = _tutor_settings_from_shared(self.shared)
            if active:
                coach_pref = self.shared.get("tutor_watch_coach_pref", PicoCoach.COACH_ON)
                if coach_pref not in (
                    PicoCoach.COACH_ON,
                    PicoCoach.COACH_LIFT,
                    PicoCoach.COACH_BRAIN,
                    PicoCoach.COACH_HAND,
                ):
                    coach_pref = PicoCoach.COACH_ON
                if not current["tutor_watcher"]:
                    await Observable.fire(Event.PICOWATCHER(picowatcher=True))
                if current["tutor_coach"] != _coach_setting(coach_pref):
                    await Observable.fire(Event.PICOCOACH(picocoach=coach_pref))
            else:
                if current["tutor_watcher"]:
                    await Observable.fire(Event.PICOWATCHER(picowatcher=False))
                if current["tutor_coach"] != "off":
                    await Observable.fire(Event.PICOCOACH(picocoach=PicoCoach.COACH_OFF))
        elif action == "pause_resume":
            await Observable.fire(Event.PAUSE_RESUME())
        elif action == "restore_position_checkpoint":
            system_info = self.shared.get("system_info") or {}
            if str(system_info.get("interaction_mode", "")).lower() != "ponder":
                self.set_status(409)
                self.write({"success": False, "error": "Return requires ANALYSIS mode"})
                return
            if not system_info.get("position_checkpoint_available", False):
                self.set_status(409)
                self.write({"success": False, "error": "No checkpoint is available"})
                return
            await Observable.fire(Event.RESTORE_POSITION_CHECKPOINT())
            self.write({"success": True})
        elif action == "resign_game":
            play_mode = (self.shared.get("game_info") or {}).get("play_mode")
            if play_mode == PlayMode.USER_BLACK:
                result = GameResult.WIN_WHITE
            else:
                result = GameResult.WIN_BLACK
            await Observable.fire(Event.DRAWRESIGN(result=result))
        elif action == "set_position":
            if mame_set_position_is_engine_turn(self.shared):
                pending_engine_move = bool(
                    (self.shared.get("system_info") or {}).get("pending_engine_move")
                )
                if not pending_engine_move:
                    # PAUSE_RESUME means "move now" while the engine is thinking.
                    await Observable.fire(Event.PAUSE_RESUME())
                logger.warning("rejecting MAME Set Pos during engine turn")
                self.set_status(409)
                self.write({"success": False, "error": "Set Pos is only for your turn"})
                return

            try:
                fen = self.get_argument("fen").strip()
                pgn_prefix = self.get_argument("pgn", "").strip()
                uci960_hint = _truthy_web_arg(self.get_argument("uci960", "false"))
                if pgn_prefix:
                    bit_board, uci960_enabled = _board_from_web_pgn_prefix(pgn_prefix, fen, uci960_hint)
                    _reject_history_illegal_in_variant(bit_board, self.shared.get("variant", "chess"))
                    event_game = bit_board
                else:
                    bit_board, uci960_enabled = _validate_setup_position_fen(fen, uci960_hint)
                    event_game = None

                logger.info("Setting position from web client: %s", bit_board.fen())
                await Observable.fire(
                    Event.SETUP_POSITION(fen=bit_board.fen(), uci960=uci960_enabled, game=event_game)
                )
                self.write({"success": True, "fen": bit_board.fen(), "uci960": uci960_enabled})
            except tornado.web.MissingArgumentError:
                logger.warning("set_position action missing fen argument")
                self.set_status(400)
                self.write({"error": "Missing FEN argument"})
                return
            except ValueError as e:
                logger.warning("set_position validation failed: %s", e)
                self.set_status(400)
                self.write({"error": str(e)})
                return
            except Exception:
                logger.exception("Error in set_position action")
                self.set_status(400)
                self.write({"error": "Could not set position"})
                return
        elif action == "pgn_replay":
            await Observable.fire(Event.SET_PGN_REPLAY_TUTOR_REGENERATION(enabled=False))
            await Observable.fire(
                Event.SET_INTERACTION_MODE(
                    mode=Mode.PGNREPLAY,
                    mode_text=_mode_text(Mode.PGNREPLAY, dgttranslate),
                    show_ok=False,
                )
            )
        elif action == "save_game":
            try:
                slot = int(self.get_argument("slot", "1"))
                if slot not in (1, 2, 3):
                    slot = 1
            except (ValueError, TypeError):
                slot = 1
            await Observable.fire(Event.SAVE_GAME(pgn_filename=f"picochess_game_{slot}.pgn"))
        elif action == "load_game":
            try:
                slot = int(self.get_argument("slot", "1"))
                if slot not in (0, 1, 2, 3, 4):
                    slot = 1
            except (ValueError, TypeError):
                slot = 1
            if slot == 0:
                pgn_fn = "last_game.pgn"
            elif slot == 4:
                pgn_fn = "last_replay.pgn"
            else:
                pgn_fn = f"picochess_game_{slot}.pgn"
            if self.get_argument("wait", "0") != "1":
                await Observable.fire(Event.READ_GAME(pgn_filename=pgn_fn, show_headers=False))
                return

            # Observable copies events. A closure keeps the future local to
            # this request and ignores late completion after a timeout.
            completion = asyncio.get_running_loop().create_future()

            def on_complete(game_id):
                if not completion.done():
                    completion.set_result(game_id)

            await Observable.fire(Event.READ_GAME(pgn_filename=pgn_fn, show_headers=False, on_complete=on_complete))
            try:
                game_id = await asyncio.wait_for(completion, timeout=30)
            except asyncio.TimeoutError:
                self.write({"error": "Load timed out. The game may still change."})
                return
            if not game_id:
                self.write({"error": "Could not load the game. Check that the slot contains a valid PGN."})
                return
            self.write({"gameid": game_id})
        elif action == "game_end":
            _result_map = {
                "white": GameResult.WIN_WHITE,
                "black": GameResult.WIN_BLACK,
                "draw": GameResult.DRAW,
            }
            result = _result_map.get(self.get_argument("result", "").strip())
            if result is not None:
                await Observable.fire(Event.DRAWRESIGN(result=result))
        elif action == "new_engine":
            from uci.engine_provider import EngineProvider

            file = self.get_argument("file")
            level = self.get_argument("level", "")
            eng = EngineProvider.resolve_engine(file)
            if eng:
                for event in _engine_change_events(eng, level, dgttranslate):
                    await Observable.fire(event)
        elif action == "set_engine_favorite":
            from configobj import ConfigObjError  # type: ignore[import-untyped]
            from uci.engine_provider import EngineProvider

            profile_id = self.get_argument("profile_id", "")
            value = self.get_argument("favorite", "").strip().lower()
            self.set_header("Content-Type", "application/json")
            if profile_id not in EngineProvider.profiles_by_id:
                self.set_status(400)
                self.write({"success": False, "error": "Unknown engine profile"})
            elif value not in ("1", "true", "yes", "on", "0", "false", "no", "off"):
                self.set_status(400)
                self.write({"success": False, "error": "Invalid favorite state"})
            else:
                try:
                    async with _favorite_save_lock:
                        saved = await asyncio.to_thread(
                            _save_engine_favorite, profile_id, value in ("1", "true", "yes", "on")
                        )
                except (ConfigObjError, OSError, UnicodeError):
                    logger.exception("Could not save engine favorites")
                    self.set_status(500)
                    self.write({"success": False, "error": "Could not save engine favorites"})
                    return
                favorite_ids = EngineProvider.set_starred_ids(saved)
                self.shared.setdefault("system_info", {})["engine_favorites"] = favorite_ids
                EventHandler.write_to_clients(
                    {"event": "SystemInfo", "msg": {"engine_favorites": favorite_ids}}
                )
                dgtmenu = self.shared.get("dgtmenu")
                if dgtmenu is not None:
                    refresh_text = dgtmenu.sync_starred_engines()
                    if refresh_text is not None:
                        await DispatchDgt.fire(refresh_text)
                self.write({"success": True, "engine_favorites": favorite_ids})
        elif action == "engine_menu_sort":
            selected_sort = _apply_engine_menu_sort(self.shared, self.get_argument("val", ""))
            self.set_header("Content-Type", "application/json")
            if selected_sort is None:
                self.set_status(400)
                self.write({"success": False, "error": "Invalid engine menu sort order"})
            else:
                EventHandler.write_to_clients(
                    {"event": "SystemInfo", "msg": {"engine_menu_sort": selected_sort}}
                )
                self.write({"success": True, "engine_menu_sort": selected_sort})
        elif action == "new_engine_book":
            selected = _select_engine_book(self.get_argument("file", ""))
            if selected:
                await Observable.fire(
                    Event.SET_OPENING_BOOK(
                        book=selected["book"],
                        book_text=selected["text"],
                        show_ok=True,
                    )
                )
        elif action == "new_book":
            _update_web_book_selection(self.shared, self.get_argument("index", "0"))
        elif action == "scan_board":
            result_fen = await self.process_board_scan()
            self.write({"success": result_fen is not None, "fen": result_fen})
            self.set_header("Content-Type", "application/json")
        elif action == "set_position_side":
            try:
                side_to_play = self.get_argument("sideToPlay", "true").lower() == "true"
                fen = self.get_argument("fen", "").strip()
                if not fen:
                    fen = _cached_setup_position_fen(self.shared)
                if not fen:
                    raise ValueError("No scanned setup position is available")
                bit_board, uci960_enabled = _retag_setup_position_side(fen, side_to_play)
                logger.info("Setting scanned position side-to-move from web client: %s", bit_board.fen())
                await Observable.fire(
                    Event.SETUP_POSITION(
                        fen=bit_board.fen(),
                        uci960=uci960_enabled,
                        preserve_play_mode=True,
                        side_only=True,
                    )
                )
                self.write({"success": True, "fen": bit_board.fen(), "uci960": uci960_enabled})
                self.set_header("Content-Type", "application/json")
            except ValueError as e:
                logger.warning("set_position_side validation failed: %s", e)
                self.set_status(400)
                self.write({"success": False, "error": str(e)})
                self.set_header("Content-Type", "application/json")
                return
        elif action == "new_time":
            try:
                mode_id = int(self.get_argument("time_mode", "0"))
            except (TypeError, ValueError):
                mode_id = 0
            try:
                time_val = int(self.get_argument("time", "0") or "0")
            except (TypeError, ValueError):
                time_val = 0
            try:
                fischer_val = int(self.get_argument("fischer", "0") or "0")
            except (TypeError, ValueError):
                fischer_val = 0
            tournament_str = self.get_argument("tournament", "") or ""

            if mode_id == 3 and tournament_str:  # tournament: "moves_to_go blitz blitz2 fischer"
                parts = tournament_str.split()
                _mtg = int(parts[0]) if len(parts) > 0 else 0
                _blitz = int(parts[1]) if len(parts) > 1 else 0
                _blitz2 = int(parts[2]) if len(parts) > 2 else 0
                _fisc = int(parts[3]) if len(parts) > 3 else 0
                tc_init = {
                    # TimeControl runs tournaments as BLITZ/FISCHER with moves_to_go, like the DGT menu
                    "mode": TimeMode.FISCHER if _fisc > 0 else TimeMode.BLITZ,
                    "fixed": 0,
                    "blitz": _blitz,
                    "fischer": _fisc,
                    "moves_to_go": _mtg,
                    "blitz2": _blitz2,
                    "depth": 0,
                    "node": 0,
                    "internal_time": None,
                }
            elif mode_id == 4:  # depth
                tc_init = {
                    "mode": TimeMode.FIXED,
                    "fixed": 0,
                    "blitz": 0,
                    "fischer": 0,
                    "moves_to_go": 0,
                    "blitz2": 0,
                    "depth": time_val,
                    "node": 0,
                    "internal_time": None,
                }
            elif mode_id == 5:  # nodes
                tc_init = {
                    "mode": TimeMode.FIXED,
                    "fixed": 0,
                    "blitz": 0,
                    "fischer": 0,
                    "moves_to_go": 0,
                    "blitz2": 0,
                    "depth": 0,
                    "node": time_val,
                    "internal_time": None,
                }
            elif mode_id == 0:  # fixed seconds/move
                tc_init = {
                    "mode": TimeMode.FIXED,
                    "fixed": time_val,
                    "blitz": 0,
                    "fischer": 0,
                    "moves_to_go": 0,
                    "blitz2": 0,
                    "depth": 0,
                    "node": 0,
                    "internal_time": None,
                }
            elif mode_id == 1:  # blitz
                tc_init = {
                    "mode": TimeMode.BLITZ,
                    "fixed": 0,
                    "blitz": time_val,
                    "fischer": 0,
                    "moves_to_go": 0,
                    "blitz2": 0,
                    "depth": 0,
                    "node": 0,
                    "internal_time": None,
                }
            else:  # fischer (mode_id == 2)
                tc_init = {
                    "mode": TimeMode.FISCHER,
                    "fixed": 0,
                    "blitz": time_val,
                    "fischer": fischer_val,
                    "moves_to_go": 0,
                    "blitz2": 0,
                    "depth": 0,
                    "node": 0,
                    "internal_time": None,
                }

            time_text = _time_control_text(tc_init, dgttranslate)
            if dgtmenu:
                dgtmenu.set_time_control(tc_init)
            logger.info("web new_time: mode_id=%d tc_init=%s", mode_id, tc_init)
            await Observable.fire(Event.SET_TIME_CONTROL(tc_init=tc_init, time_text=time_text, show_ok=True))
        elif action == "picotutor":
            tutor = self.get_argument("tutor", "")
            val = self.get_argument("val", "0")
            current = _tutor_settings_from_shared(self.shared)
            if tutor == "watcher":
                active = val not in ("0", "false", "off")
                if current["tutor_watcher"] != active:
                    if dgtmenu:
                        dgtmenu.set_picowatcher(active)
                    await Observable.fire(Event.PICOWATCHER(picowatcher=active))
            elif tutor == "coach":
                _coach_map = {
                    "on": PicoCoach.COACH_ON,
                    "lift": PicoCoach.COACH_LIFT,
                    "brain": PicoCoach.COACH_BRAIN,
                    "hand": PicoCoach.COACH_HAND,
                    "off": PicoCoach.COACH_OFF,
                }
                coach_val = _coach_map.get(val.lower(), PicoCoach.COACH_OFF)
                if current["tutor_coach"] != _coach_setting(coach_val):
                    if dgtmenu:
                        dgtmenu.set_picocoach(coach_val)
                    await Observable.fire(Event.PICOCOACH(picocoach=coach_val))
            elif tutor == "explorer":
                active = val not in ("0", "false", "off")
                if current["tutor_explorer"] != active:
                    if dgtmenu:
                        dgtmenu.set_picoexplorer(active)
                    await Observable.fire(Event.PICOEXPLORER(picoexplorer=active))
            elif tutor == "comment":
                _comment_map = {
                    "engine": PicoComment.COM_ON_ENG,
                    "all": PicoComment.COM_ON_ALL,
                    "off": PicoComment.COM_OFF,
                }
                comment_val = _comment_map.get(val.lower(), PicoComment.COM_OFF)
                if current["tutor_comment"] != _comment_setting(comment_val):
                    if dgtmenu:
                        dgtmenu.set_picocomment(comment_val)
                    await Observable.fire(Event.PICOCOMMENT(picocomment=comment_val))
            elif tutor == "prob":
                prob = _bounded_tutor_prob(val)
                if current["tutor_prob"] != prob:
                    if dgtmenu:
                        dgtmenu.set_comment_factor(prob)
                    await Observable.fire(Event.PICOCOMMENT(picocomment=f"comment-factor:{prob}"))
            elif tutor in ("threads", "multipv", "depth"):
                picotutor = self.shared.get("picotutor")
                if not picotutor:
                    self.set_status(409)
                    self.write({"success": False, "error": "PicoTutor is unavailable"})
                    return
                setting_specs = {
                    "threads": (picotutor.get_deep_thread_choices(), "request_deep_threads"),
                    "multipv": (picotutor_c.DEEP_MULTIPV_CHOICES, "request_deep_multipv"),
                    "depth": (picotutor_c.DEEP_DEPTH_CHOICES, "request_deep_depth"),
                }
                choices, request_method_name = setting_specs[tutor]
                requested_value = _bounded_tutor_choice(val, choices)
                if requested_value is None:
                    self.set_status(400)
                    self.write({"success": False, "error": f"Invalid Tutor {tutor} value"})
                    return
                if not getattr(picotutor, request_method_name)(requested_value):
                    self.set_status(400)
                    self.write({"success": False, "error": f"Tutor {tutor} request rejected"})
                    return
                settings = _tutor_settings_from_shared(self.shared)
                EventHandler.write_to_clients({"event": "TutorSettings", "settings": settings})
                self.write({"success": True, f"tutor_{tutor}": settings[f"tutor_{tutor}"]})
            else:
                logger.warning("web picotutor: unknown tutor=%r", tutor)
        elif action == "set_mode":
            _mode_map = {
                "normal": (Mode.NORMAL, "Normal"),
                "training": (Mode.TRAINING, "Training"),
                "brain": (Mode.BRAIN, "Ponder On"),
                "analysis": (Mode.ANALYSIS, "Move Hint"),
                "kibitz": (Mode.KIBITZ, "Eval.Score"),
                "observe": (Mode.OBSERVE, "Observe"),
                "remote": (Mode.REMOTE, "Remote"),
                "ponder": (Mode.PONDER, "Analysis"),
                "pgnreplay": (Mode.PGNREPLAY, "PGN Replay"),
            }
            mode_name = self.get_argument("mode", "normal").lower()
            mode_val, _ = _mode_map.get(mode_name, (Mode.NORMAL, "Normal"))
            if mode_val == Mode.PGNREPLAY:
                tutor_lines = self.get_argument("tutor_lines", "false").lower() in ("1", "true", "yes", "on")
                await Observable.fire(Event.SET_PGN_REPLAY_TUTOR_REGENERATION(enabled=tutor_lines))
            await Observable.fire(
                Event.SET_INTERACTION_MODE(
                    mode=mode_val,
                    mode_text=_mode_text(mode_val, dgttranslate),
                    show_ok=True,
                )
            )
        elif action == "lang":
            _valid_langs = {"en", "de", "nl", "fr", "es", "it"}
            lang_code = self.get_argument("val", "en").lower()
            if lang_code not in _valid_langs:
                logger.warning("web lang: unknown language code %r", lang_code)
            else:
                dgttranslate = self.shared.get("dgttranslate")
                if dgttranslate:
                    if dgtmenu:
                        dgtmenu.set_language(Language[lang_code.upper()])
                    else:
                        dgttranslate.set_language(lang_code)
                    write_picochess_ini("language", lang_code)
                    self.shared.setdefault("system_info", {})["language"] = lang_code
                    EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"language": lang_code}})
                    logger.info("web lang: language set to %r", lang_code)
                else:
                    logger.warning("web lang: dgttranslate not available in shared")
        elif action == "beep":
            _beep_map = {
                "off": Beep.OFF,
                "some": Beep.SOME,
                "on": Beep.ON,
                "sample": Beep.SAMPLE,
            }
            beep_val_str = self.get_argument("val", "some").lower()
            beep_val = _beep_map.get(beep_val_str)
            if beep_val is None:
                logger.warning("web beep: unknown beep value %r", beep_val_str)
            else:
                dgttranslate = self.shared.get("dgttranslate")
                if dgttranslate:
                    beep_config = dgttranslate.beep_to_config(beep_val)
                    if dgtmenu:
                        dgtmenu.set_beep(beep_val)
                    else:
                        dgttranslate.set_beep(beep_val)
                    write_picochess_ini("beep-config", beep_config)
                    logger.info("web beep: beep set to %r", beep_val_str)
                else:
                    logger.warning("web beep: dgttranslate not available in shared")
        elif action == "set_voice":
            speaker = self.get_argument("speaker", "").strip()
            voice_type_name = self.get_argument("type", "comp").strip().lower()
            voice_type, ini_key = _voice_type_and_ini_key(voice_type_name)
            dgttranslate = self.shared.get("dgttranslate")
            lang = getattr(dgttranslate, "language", "en") if dgttranslate else "en"
            if speaker:
                config = _get_picochess_config()
                speed_factor = _bounded_voice_speed(config.get("speed-voice", "2"))
                voice_str = None if speaker == "mute" else lang + ":" + speaker
                if dgtmenu:
                    voice_language = None if speaker == "mute" else lang
                    voice_speaker = None if speaker == "mute" else speaker
                    dgtmenu.set_voice(voice_type, voice_language, voice_speaker)
                write_picochess_ini(ini_key, voice_str)
                await Observable.fire(Event.SET_VOICE(type=voice_type, lang=lang, speaker=speaker, speed=speed_factor))
                logger.info("web set_voice: type=%r lang=%r speaker=%r", voice_type_name, lang, speaker)
        elif action == "set_player":
            name = self.get_argument("name", "").strip()
            elo = self.get_argument("elo", "").strip()
            if name:
                if "system_info" not in self.shared:
                    self.shared["system_info"] = {}
                self.shared["system_info"]["user_name"] = name
                write_picochess_ini("pgn-user", name)
                logger.info("web set_player: name=%r", name)
            if elo:
                try:
                    elo_int = int(elo)
                    if not (0 <= elo_int <= 3000):
                        elo_int = 1500
                except (TypeError, ValueError):
                    elo_int = 1500
                if "system_info" not in self.shared:
                    self.shared["system_info"] = {}
                self.shared["system_info"]["user_elo"] = str(elo_int)
                write_picochess_ini("pgn-elo", str(elo_int))
                logger.info("web set_player: elo=%r", elo_int)
            # Broadcast the updated values to all connected webclient tabs so
            # the move-list header and player display refresh immediately.
            update = {}
            if name:
                update["user_name"] = name
            if elo:
                update["user_elo"] = str(elo_int)
            if update:
                EventHandler.write_to_clients({"event": "SystemInfo", "msg": update})
        elif action == "phone_speaker":
            enabled = self.get_argument("enabled", "false").lower() in ("1", "true", "yes", "on")
            self.shared["web_audio_backend_remote"] = enabled
            self.shared.setdefault("system_info", {})["web_audio_backend_remote"] = enabled
            write_picochess_ini("web-audio-backend-remote", "true" if enabled else "false")
            EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"web_audio_backend_remote": enabled}})
            logger.info("web phone_speaker: backend stream %s", "enabled" if enabled else "disabled")
        elif action == "audio_backend":
            backend = self.get_argument("backend", "").strip().lower()
            if backend in ("sox", "native"):
                write_picochess_ini("audio-backend", backend)
                logger.info("web audio_backend: backend set to %r; restart required", backend)
            else:
                logger.warning("web audio_backend: unknown backend %r", backend)
        elif action == "take_back":
            await Observable.fire(Event.TAKE_BACK(take_back="TAKEBACK"))
        elif action == "altmove":
            enabled_arg = self.get_argument("enabled", "").lower()
            enabled = enabled_arg in ("1", "true", "yes", "on") if enabled_arg else not (
                dgtmenu.get_game_altmove() if dgtmenu else False
            )
            if dgtmenu:
                dgtmenu.set_alt_move(enabled)
            write_picochess_ini("alt-move", enabled)
            await Observable.fire(Event.ALTMOVES(altmoves=enabled))
        elif action == "contlast":
            enabled_arg = self.get_argument("enabled", "").lower()
            enabled = enabled_arg in ("1", "true", "yes", "on") if enabled_arg else not (
                dgtmenu.get_game_contlast() if dgtmenu else False
            )
            if dgtmenu:
                dgtmenu.set_continue_game(enabled)
            write_picochess_ini("continue-game", enabled)
            await Observable.fire(Event.CONTLAST(contlast=enabled))
        elif action == "sys_shutdown":
            await Observable.fire(Event.SHUTDOWN(dev="web"))
        elif action == "sys_reboot":
            await Observable.fire(Event.REBOOT(dev="web"))
        elif action == "sys_exit":
            await Observable.fire(Event.EXIT(dev="web"))
        elif action == "sys_update":
            await Observable.fire(Event.UPDATE_PICO(tag=""))
            await asyncio.sleep(1)
            await Observable.fire(Event.REBOOT(dev="web"))
        elif action == "sys_update_engines":
            await Observable.fire(Event.UPDATE_ENGINES(dev="web"))
        elif action == "display":
            side = self.get_argument("side", "")
            notation = self.get_argument("notation", "")
            ponder = self.get_argument("ponder", "")
            confirm = self.get_argument("confirm", "")
            capital = self.get_argument("capital", "")
            enginename = self.get_argument("enginename", "")
            if side in ("left", "right"):
                if dgtmenu:
                    dgtmenu.set_clockside(side)
                ModeInfo.set_clock_side(side)
                write_picochess_ini("clockside", side)
            if notation == "short":
                if dgtmenu:
                    dgtmenu.set_short_notation_disabled(False)
                write_picochess_ini("disable-short-notation", False)
            elif notation == "long":
                if dgtmenu:
                    dgtmenu.set_short_notation_disabled(True)
                write_picochess_ini("disable-short-notation", True)
            if ponder:
                try:
                    ponder_interval = max(1, min(8, int(ponder)))
                except (TypeError, ValueError):
                    ponder_interval = 1
                if dgtmenu:
                    dgtmenu.set_ponder_interval(ponder_interval)
                write_picochess_ini("ponder-interval", ponder_interval)
            if confirm == "on":
                # "disable-confirm-message=False" means confirm messages ARE shown
                if dgtmenu:
                    dgtmenu.set_confirm_disabled(False)
                write_picochess_ini("disable-confirm-message", False)
                logger.info("web display: confirm messages enabled")
            elif confirm == "off":
                if dgtmenu:
                    dgtmenu.set_confirm_disabled(True)
                write_picochess_ini("disable-confirm-message", True)
                logger.info("web display: confirm messages disabled")
            if capital == "on":
                if dgtmenu:
                    dgtmenu.set_capital_letters(True)
                write_picochess_ini("enable-capital-letters", True)
                await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
                logger.info("web display: capital letters enabled")
            elif capital == "off":
                if dgtmenu:
                    dgtmenu.set_capital_letters(False)
                write_picochess_ini("enable-capital-letters", False)
                await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
                logger.info("web display: capital letters disabled")
            if enginename == "on":
                if dgtmenu:
                    dgtmenu.set_enginename(True)
                write_picochess_ini("show-engine", True)
                await Observable.fire(Event.SHOW_ENGINENAME(show_enginename=True))
                logger.info("web display: engine name shown")
            elif enginename == "off":
                if dgtmenu:
                    dgtmenu.set_enginename(False)
                write_picochess_ini("show-engine", False)
                await Observable.fire(Event.SHOW_ENGINENAME(show_enginename=False))
                logger.info("web display: engine name hidden")
        elif action == "eboard":
            board_name = self.get_argument("type", "").strip()
            board = EBoardType.__members__.get("NOEBOARD" if board_name == "none" else board_name.upper())
            if board is None:
                self.set_status(400)
                self.write({"error": "Invalid eboard type"})
                return
            ini_value = board.name.lower()
            if not write_picochess_ini("board-type", ini_value):
                self.set_status(500)
                self.write({"error": "Could not save the eboard setting"})
                return
            selection = new_eboard_selection()
            if dgtmenu:
                dgtmenu.set_board_type(board)
            response = {"board_type": ini_value}
            if board != ModeInfo.get_eboard_type():
                manual = await eboard_change_requires_manual_restart(Rev2Info.is_dgtpi)
                if not is_latest_eboard_selection(selection):
                    logger.info("web eboard: a later selection replaced %s", ini_value)
                elif manual:
                    language = dgttranslate.language if dgttranslate else "en"
                    response["restart_message"] = get_menu_text(language, "system.eboard_restart")
                else:
                    await Observable.fire(Event.RESTART(dev="web"))
            self.write(response)
        elif action == "wifi_hotspot":
            try:
                subprocess.Popen(
                    ["sudo", "-n", "/opt/picochess/wifi-hotspot-connect"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception as exc:
                logger.warning("wifi-hotspot-connect failed: %s", exc)
        elif action == "bt_toggle":
            try:
                subprocess.Popen(
                    ["sudo", "-n", "/opt/picochess/pair-phone"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception as exc:
                logger.warning("pair-phone failed: %s", exc)
        elif action == "bt_fix":
            try:
                subprocess.Popen(
                    ["sudo", "-n", "/usr/local/libexec/picochess/Fix_bluetooth.sh"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception as exc:
                logger.warning("Fix_bluetooth.sh failed: %s", exc)
        elif action == "voice_speed":
            speed_factor = _bounded_voice_speed(self.get_argument("val", "2"))
            dgttranslate = self.shared.get("dgttranslate")
            lang = getattr(dgttranslate, "language", "en") if dgttranslate else "en"
            if dgtmenu:
                dgtmenu.set_voice_speed(speed_factor)
            write_picochess_ini("speed-voice", speed_factor)
            await Observable.fire(Event.SET_VOICE(type=Voice.SPEED, lang=lang, speaker="mute", speed=speed_factor))
            logger.info("web voice_speed: factor=%d", speed_factor)
        elif action == "voice_volume":
            vol_factor = _bounded_voice_volume(self.get_argument("val", "14"))
            config = _get_picochess_config()
            speed_factor = _bounded_voice_speed(config.get("speed-voice", "2"))
            if dgtmenu:
                dgtmenu.set_voice_volume(vol_factor)
            write_picochess_ini("volume-voice", str(vol_factor))
            if dgtmenu:
                await asyncio.to_thread(dgtmenu._set_volume_voice, vol_factor)
            else:
                await asyncio.to_thread(set_system_volume, vol_factor, "sox")
            dgttranslate = self.shared.get("dgttranslate")
            lang = getattr(dgttranslate, "language", "en") if dgttranslate else "en"
            await Observable.fire(Event.SET_VOICE(type=Voice.VOLUME, lang=lang, speaker="mute", speed=speed_factor))
            logger.info("web voice_volume: factor=%d (%s%%)", vol_factor, vol_factor * 5)
        elif action == "rspeed":
            val_str = self.get_argument("val", "100").strip()
            try:
                rspeed_factor = 0.0 if val_str == "max" else round(float(val_str) / 100, 2)
            except (TypeError, ValueError):
                rspeed_factor = 1.0
            if dgtmenu:
                dgtmenu.set_retro_speed(rspeed_factor)
            write_picochess_ini("rspeed", rspeed_factor)
            await Observable.fire(Event.RSPEED(rspeed=rspeed_factor))
            await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
            logger.info("web rspeed: factor=%s (%s%%)", rspeed_factor, val_str)
        elif action == "rsound":
            val_str = self.get_argument("val", "off").strip().lower()
            rsound = val_str in ("on", "true", "1")
            rsound_changed = bool(dgtmenu and dgtmenu.get_engine_rsound() != rsound)
            if dgtmenu:
                dgtmenu.set_retro_sound(rsound)
            write_picochess_ini("rsound", rsound)
            if rsound_changed:
                await Observable.fire(Event.RETRO_RESTART())
            await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
            logger.info("web rsound setting saved: %s", rsound)
        elif action == "rdisplay":
            val_str = self.get_argument("val", "off").strip().lower()
            rdisplay = val_str in ("on", "true", "1")
            rdisplay_changed = bool(dgtmenu and dgtmenu.get_engine_rdisplay() != rdisplay)
            if dgtmenu:
                dgtmenu.set_retro_display(rdisplay)
            write_picochess_ini("rdisplay", rdisplay)
            if rdisplay_changed:
                await Observable.fire(Event.RETRO_RESTART())
            await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
            logger.info("web rdisplay setting saved: %s", rdisplay)
        elif action == "rwindow":
            val_str = self.get_argument("val", "on").strip().lower()
            rwindow = val_str in ("on", "true", "1")
            rwindow_changed = bool(dgtmenu and dgtmenu.get_engine_rwindow() != rwindow)
            if dgtmenu:
                dgtmenu.set_retro_window(rwindow)
            write_picochess_ini("rwindow", rwindow)
            if rwindow_changed:
                await Observable.fire(Event.SET_RETRO_WINDOW(windowed=rwindow))
            await Observable.fire(Event.PICOCOMMENT(picocomment="ok"))
            logger.info("web rwindow setting saved: %s", rwindow)
        elif action == "show_artwork":
            if not _is_local_request(self.request):
                self.set_status(403)
                return
            await Observable.fire(Event.SHOW_ARTWORK())
        elif action == "rview":
            await Observable.fire(Event.NEXT_RETRO_VIEW())


class EventHandler(WebSocketHandler):
    """Started by /event HTTP call - Clients are WebDisplay and WebVr classes"""

    clients: Set[WebSocketHandler] = set()

    def initialize(self, shared=None):
        self.shared = shared

    def on_message(self, message):
        logger.debug("WebSocket message " + message)

    def data_received(self, chunk):
        pass

    def real_ip(self):
        return self.request.remote_ip or ""

    @classmethod
    def has_remote_clients(cls) -> bool:
        for client in cls.clients:
            if (client.request.remote_ip or "") not in ("127.0.0.1", "::1"):
                return True
        return False

    def open(self, *args: str, **kwargs: str):
        EventHandler.clients.add(self)
        client_ips.append(self.real_ip())
        if self.shared and self.shared.get("opponents"):
            self.write_message({"event": "ExternalMode", "active": self.shared["opponents"].active})
            if self.shared["opponents"].active:
                return
        # Sync newly connected client with last known board state, if available.
        if self.shared and "last_dgt_move_msg" in self.shared:
            try:
                self.write_message(project_message(self.shared, self.shared["last_dgt_move_msg"]))
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync board state to client: %s", exc)
        # The cached board message may contain PGN headers from before an engine
        # change.  Send the authoritative current headers afterwards so a client
        # that connected after the change cannot restore the stale engine name.
        if self.shared and self.shared.get("headers"):
            try:
                self.write_message({"event": "Header", "headers": dict(self.shared["headers"])})
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync headers to client: %s", exc)
        # If the engine has suggested a move not yet confirmed on the board, send the
        # arrow so this new client shows the same hint as already-connected clients.
        if self.shared and "pending_computer_move" in self.shared:
            pending = self.shared["pending_computer_move"]
            if "move" in pending:
                try:
                    self.write_message({"event": "Light", "move": pending["move"]})
                except Exception as exc:  # pragma: no cover - websocket errors
                    logger.warning("failed to sync pending engine move to client: %s", exc)
        for key in ("analysis_state_engine", "analysis_state_tutor", "analysis_state"):
            if self.shared and key in self.shared:
                try:
                    self.write_message({"event": "Analysis", "analysis": self.shared[key]})
                except Exception as exc:  # pragma: no cover - websocket errors
                    logger.warning("failed to sync analysis to client: %s", exc)
        # Push the current system_info so the overlay tile subtitles are correct
        # immediately, even if the HTTP get_system_info fetch hasn't completed.
        # Filter to only JSON-safe scalar values (plain str/int/float/bool/None).
        if self.shared and "system_info" in self.shared:
            try:
                _si = {
                    k: v
                    for k, v in self.shared["system_info"].items()
                    if isinstance(v, (str, int, float, bool, type(None)))
                }
                if _si:
                    self.write_message({"event": "SystemInfo", "msg": _si})
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync system_info to client: %s", exc)
        if self.shared:
            try:
                self.write_message({"event": "TutorSettings", "settings": _tutor_settings_from_shared(self.shared)})
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync tutor settings to client: %s", exc)
        if self.shared and "clock_text" in self.shared:
            try:
                self.write_message(
                    {
                        "event": "Clock",
                        "msg": self.shared["clock_text"],
                        **({"game_result": True} if self.shared.get("clock_game_result") else {}),
                        "running": bool(self.shared.get("clock_running", False)),
                        "menu_active": _clock_menu_active(self.shared),
                    }
                )
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync clock state to client: %s", exc)
        if self.shared and "eboard_status" in self.shared:
            try:
                self.write_message(dict(self.shared["eboard_status"]))
            except Exception as exc:  # pragma: no cover - websocket errors
                logger.warning("failed to sync eboard status to client: %s", exc)

    def on_close(self):
        EventHandler.clients.remove(self)
        client_ips.remove(self.real_ip())

    @classmethod
    def write_to_clients(cls, msg):
        """This is the main event loop message producer for WebDisplay and WebVR"""
        for client in cls.clients:
            client.write_message(project_message(client.shared or {}, msg))


class DGTHandler(ServerRequestHandler):

    async def get(self, *args, **kwargs):
        action = self.get_argument("action")
        if action == "get_last_move":
            if "last_dgt_move_msg" in self.shared:
                result = dict(self.shared["last_dgt_move_msg"])
                picotutor = self.shared.get("picotutor")
                if picotutor:
                    try:
                        result["mistakes"] = picotutor.get_eval_mistakes()
                    except Exception as exc:  # pragma: no cover - defensive for UI
                        logger.debug("failed to collect tutor mistakes: %s", exc)
                self.write(project_message(self.shared, result))
            else:
                self.write({})


class InfoHandler(ServerRequestHandler):
    def initialize(self, shared=None, theme="dark", theme_resolver=None):
        super().initialize(shared)
        self.theme = theme
        self.theme_resolver = theme_resolver

    async def get(self, *args, **kwargs):
        action = self.get_argument("action")
        if action == "get_web_theme":
            self.set_header("Cache-Control", "no-store")
            theme_setting = (self.shared or {}).get("theme", self.theme)
            theme = await _resolve_web_theme(theme_setting, self.theme, self.theme_resolver)
            self.write({"theme": theme})
            return
        if action == "get_system_info":
            if "system_info" in self.shared:
                self.write(self.shared["system_info"])
        if action == "get_ip_info":
            if "ip_info" in self.shared:
                self.write(self.shared["ip_info"])
        if action == "get_headers":
            if self.shared.get("headers"):
                self.write(dict(self.shared["headers"]))
        if action == "get_clock_text":
            if "clock_text" in self.shared:
                self.write(self.shared["clock_text"])
        if action == "get_clock_state":
            self.write({"running": bool(self.shared.get("clock_running", False))})
        if action == "get_clock_menu_state":
            self.write({"active": _clock_menu_active(self.shared)})
        if action == "get_engines":
            self.set_header("Content-Type", "application/json")
            payload = _engine_menu_payload()
            dgttranslate = self.shared.get("dgttranslate")
            payload["engine_menu_labels"] = _engine_menu_labels(dgttranslate)
            language = getattr(dgttranslate, "language", "en")
            payload["menu_catalog"] = get_menu_catalog(language)
            payload["menu_text"] = get_menu_source_map(language)
            self.write(json.dumps(payload))
        if action == "get_voices":
            # Return available speakers for the current language.
            # Speakers are sub-directories of talker/voices/{lang}/.
            voices_base = os.path.join(os.path.dirname(__file__), "talker", "voices")
            dgttranslate = self.shared.get("dgttranslate")
            if dgttranslate:
                lang = getattr(dgttranslate, "language", "en")
            else:
                lang = str(_get_picochess_config().get("language", "en")).lower()
            lang_dir = os.path.join(voices_base, lang)
            speakers = []
            if os.path.isdir(lang_dir):
                for entry in sorted(os.listdir(lang_dir)):
                    if os.path.isdir(os.path.join(lang_dir, entry)) and not entry.startswith("."):
                        speakers.append(entry)
            self.set_header("Content-Type", "application/json")
            self.write(json.dumps({"lang": lang, "speakers": speakers}))
        if action == "get_current_settings":
            # Return current picker values so the overlay can pre-mark selections.
            settings = {}
            try:
                config = _get_picochess_config()
                dgttranslate = self.shared.get("dgttranslate")
                # Language (live from dgttranslate, fallback to ini)
                settings["language"] = (
                    getattr(dgttranslate, "language", None) or str(config.get("language", "en")).lower()
                )
                settings["menu_text"] = get_menu_source_map(settings["language"])
                settings["menu_catalog"] = get_menu_catalog(settings["language"])
                # Beep (live from dgttranslate)
                beep = getattr(dgttranslate, "beep", None)
                _bmap = {Beep.OFF: "off", Beep.SOME: "some", Beep.ON: "on", Beep.SAMPLE: "sample"}
                settings["beep"] = _bmap.get(beep, "some") if beep is not None else "some"
                # Board type
                settings["board_type"] = str(config.get("board-type", "dgt")).lower()
                # Display settings
                settings["clockside"] = str(config.get("clockside", "left")).lower()
                dsn = config.get("disable-short-notation")
                settings["notation"] = "long" if dsn in (True, "True", "true") else "short"
                pi = config.get("ponder-interval", "1")
                try:
                    settings["ponder_interval"] = str(max(1, min(8, int(pi))))
                except (TypeError, ValueError):
                    settings["ponder_interval"] = "1"
                dcm = config.get("disable-confirm-message")
                settings["confirm"] = "off" if dcm in (True, "True", "true") else "on"
                ecl = config.get("enable-capital-letters")
                settings["capital"] = "on" if ecl in (True, "True", "true") else "off"
                se = config.get("show-engine")
                settings["show_engine"] = "on" if se in (True, "True", "true") else "off"
                from uci.engine_provider import EngineProvider

                settings["engine_menu_sort"] = EngineProvider.engine_menu_sort
                settings["engine_favorites"] = list(EngineProvider.starred_profile_ids)
                settings["engine_menu_labels"] = _engine_menu_labels(dgttranslate)
                # Retro speed (stored as float 0.0–10.0; UI shows as % strings)
                try:
                    rspeed_f = float(config.get("rspeed", 1.0))
                    settings["rspeed"] = "max" if rspeed_f == 0.0 else str(int(round(rspeed_f * 100)))
                except (TypeError, ValueError):
                    settings["rspeed"] = "100"
                # Retro sound / display (stored as bool)
                rsound_raw = config.get("rsound", False)
                settings["rsound"] = "on" if rsound_raw in (True, "True", "true", "1") else "off"
                rdisplay_raw = config.get("rdisplay", False)
                settings["rdisplay"] = "on" if rdisplay_raw in (True, "True", "true", "1") else "off"
                rwindow_raw = config.get("rwindow", True)
                settings["rwindow"] = "on" if rwindow_raw in (True, "True", "true", "1") else "off"
                # Retro engine feature info (live from ModeInfo)
                try:
                    from pgn import ModeInfo as _ModeInfo

                    settings["retro_features"] = _ModeInfo.get_retro_features().strip() or "/"
                except Exception:
                    settings["retro_features"] = "/"
                system_info = self.shared.get("system_info", {})
                settings["is_mame"] = bool(system_info.get("is_mame", False))
                settings["mame_capabilities"] = dict(
                    system_info.get(
                        "mame_capabilities",
                        {"position": False, "edit": False, "info": False},
                    )
                )
                # Voice speed (0–9)
                settings["speed_voice"] = str(_bounded_voice_speed(config.get("speed-voice", "2")))
                # Voice volume (0–20)
                settings["volume_voice"] = str(_bounded_voice_volume(config.get("volume-voice", "14")))
                audio_backend = str(config.get("audio-backend", "sox")).lower()
                settings["audio_backend"] = audio_backend if audio_backend in ("sox", "native") else "sox"
                raw_phone_speaker = self.shared.get(
                    "web_audio_backend_remote",
                    config.get("web-audio-backend-remote", False),
                )
                settings["web_audio_backend_remote"] = str(raw_phone_speaker).lower() in (
                    "1",
                    "true",
                    "yes",
                    "on",
                )
                # Current voice speakers (stored as "lang:speaker"; missing/None means muted)
                comp_voice_lang, comp_voice = _voice_parts_from_config(config, "computer-voice")
                user_voice_lang, user_voice = _voice_parts_from_config(config, "user-voice")
                settings["comp_voice"] = comp_voice
                settings["comp_voice_lang"] = comp_voice_lang
                settings["user_voice"] = user_voice
                settings["user_voice_lang"] = user_voice_lang
                dgtmenu = self.shared.get("dgtmenu")
                settings["continue_game"] = "on" if (
                    dgtmenu.get_game_contlast()
                    if dgtmenu
                    else str(config.get("continue-game", False)).lower() == "true"
                ) else "off"
                settings["alt_move"] = "on" if (
                    dgtmenu.get_game_altmove()
                    if dgtmenu
                    else str(config.get("alt-move", False)).lower() == "true"
                ) else "off"
            except Exception as exc:
                logger.warning("get_current_settings error: %s", exc)
            # Engine metadata comes from shared (live state, not ini).
            settings.update(_current_engine_metadata(self.shared))
            # Engine and time selections come from live state, not ini display labels.
            settings.update(_current_engine_menu_settings(self.shared))
            game_info = self.shared.get("game_info", {})
            settings["time_control"] = _web_time_control_settings(game_info.get("tc_init", {}))
            settings.update(_tutor_settings_from_shared(self.shared))
            self.set_header("Content-Type", "application/json")
            self.write(json.dumps(settings))


class BookHandler(ServerRequestHandler):

    async def _get_obooksrv_moves(self, fen: str):
        # Opening books contain standard chess positions only
        variant = self.shared.get("variant", "chess")
        if variant not in ("chess", "3check", "kingofthehill"):
            return []
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_obooksrv_moves_sync, fen)

    def _get_obooksrv_moves_sync(self, fen: str):
        moves_data: list[_BookMove] = []
        try:
            board = chess.Board(fen)
            with chess.polyglot.open_reader(OBOOKSRV_DATA_FILE) as reader:
                for entry in reader.find_all(board):
                    move_uci = entry.move.uci()
                    weight = entry.weight  # uint16
                    learn = entry.learn  # uint32
                    whitewins = (weight >> 8) & 0xFF
                    draws = weight & 0xFF
                    n_games = learn
                    blackwins = max(0, 100 - whitewins - draws)
                    moves_data.append(
                        {
                            "move": move_uci,
                            "count": n_games,
                            "whitewins": whitewins,
                            "draws": draws,
                            "blackwins": blackwins,
                        }
                    )
            moves_data.sort(key=lambda m: m["count"], reverse=True)
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("obooksrv read failed: %s", exc)
            return None
        return moves_data

    @staticmethod
    def _strip_3check_fen(fen: str) -> str:
        """Strip check counting field from 3check FEN for standard book lookup."""
        parts = fen.split()
        if len(parts) == 7:  # 3check extended format
            return f"{parts[0]} {parts[1]} {parts[2]} {parts[3]} {parts[5]} {parts[6]}"
        return fen

    def _get_polyglot_moves(self, book_file: str, fen: str):
        # Opening books contain standard chess positions only
        variant = self.shared.get("variant", "chess")
        if variant not in ("chess", "3check", "kingofthehill"):
            return []
        moves_data: list[_BookMove] = []
        try:
            # Strip 3check extension if present for standard book lookup
            fen = self._strip_3check_fen(fen)
            board = chess.Board(fen)
            aggregated: dict[str, _WeightedBookMove] = {}
            total_weight = 0

            with chess.polyglot.open_reader(book_file) as reader:
                for entry in reader.find_all(board):
                    move_uci = entry.move.uci()
                    weight = getattr(entry, "weight", 1)
                    total_weight += weight
                    if move_uci not in aggregated:
                        aggregated[move_uci] = {"move": move_uci, "count": 0}
                    aggregated[move_uci]["count"] += weight

            sorted_moves = sorted(aggregated.values(), key=lambda item: item["count"], reverse=True)

            for item in sorted_moves:
                count = item["count"]
                if total_weight > 0:
                    white_pct = int(round(100.0 * count / total_weight))
                else:
                    white_pct = 0
                draws_pct = 0
                black_pct = max(0, 100 - white_pct - draws_pct)
                moves_data.append(
                    {
                        "move": item["move"],
                        "count": count,
                        "whitewins": white_pct,
                        "draws": draws_pct,
                        "blackwins": black_pct,
                    }
                )
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Error reading opening book '%s': %s", book_file, exc)
        return moves_data

    async def get(self, *args, **kwargs):
        """Web-facing API for opening book explorer (independent from engine book)."""
        if self.shared and self.shared.get("opponents") and self.shared["opponents"].active:
            raise tornado.web.HTTPError(403)
        action = self.get_argument("action", "get_book_moves")

        books = _web_book_choices()

        if action == "get_engine_book_list":
            engine_books = _engine_book_choices()
            current = _select_engine_book(_configured_engine_book_file())
            current_index = current["index"] if current else 0
            self.set_header("Content-Type", "application/json")
            self.write({"current_index": current_index, "books": engine_books})
            return

        if action == "get_book_list":
            # The legacy web BOOK tab keeps its own selection state and defaults
            # to the ObookSrv pseudo-entry when no web-specific choice exists.
            current_index = 0
            if books:
                active_file = self.shared.get("web_book_file")
                if active_file:
                    for entry in books:
                        if entry["file"] == active_file:
                            current_index = entry["index"]
                            break

            self.set_header("Content-Type", "application/json")
            self.write({"current_index": current_index, "books": books})
            return

        if action == "set_book_index":
            try:
                index = int(self.get_argument("index"))
            except (TypeError, ValueError):
                index = 0
            if not books:
                current = {"file": "", "label": ""}
            else:
                current = _update_web_book_selection(self.shared, index)

            self.set_header("Content-Type", "application/json")
            self.write({"book": current})
            return

        # Default: get_book_moves
        fen = self.get_argument("fen", None)
        if not fen:
            last = self.shared.get("last_dgt_move_msg")
            if last and "fen" in last:
                fen = last["fen"]
        if not fen:
            fen = chess.STARTING_BOARD_FEN

        if not books:
            self.set_header("Content-Type", "application/json")
            self.write({"book": {"file": "", "label": ""}, "data": []})
            return

        # Determine which book index to use for the web explorer
        try:
            param_index = int(self.get_argument("book_index", ""))
        except (TypeError, ValueError):
            param_index = None

        if param_index is not None:
            index = max(0, min(param_index, len(books) - 1))
        else:
            index = 0
            headers = self.shared.get("headers") or {}
            active_file = headers.get("PicoOpeningBook")
            if active_file:
                for entry in books:
                    if entry["file"] == active_file:
                        index = entry["index"]
                        break

        current_book = books[index]
        book_file = current_book["file"]
        book_label = current_book["label"] or os.path.basename(book_file)

        if book_file == OBOOKSRV_BOOK_FILE:
            moves_data = await self._get_obooksrv_moves(fen)
            if moves_data is None:
                moves_data = []
        else:
            loop = asyncio.get_event_loop()
            moves_data = await loop.run_in_executor(None, self._get_polyglot_moves, book_file, fen)

        self.set_header("Content-Type", "application/json")
        self.write({"book": {"file": book_file or "", "label": book_label or ""}, "data": moves_data})

    async def post(self, *args, **kwargs):
        """Allow POST calls (used by jQuery.post) by delegating to GET logic."""
        await self.get(*args, **kwargs)


async def _resolve_web_theme(theme_setting, fallback_theme, theme_resolver):
    if theme_resolver is None:
        return fallback_theme
    if theme_setting == "auto":
        # A retry can become due during this request. Keep Auto's location I/O
        # off the main loop even when recent requests used cached coordinates.
        return await asyncio.to_thread(theme_resolver.resolve, theme_setting)
    return theme_resolver.resolve(theme_setting)


class ChessBoardHandler(ServerRequestHandler):
    def initialize(
        self, theme="dark", pieces="merida", board="natural_wood", shared=None, theme_resolver=None
    ):
        self.theme = theme
        self.pieces = pieces
        self.board = board
        self.shared = shared
        self.theme_resolver = theme_resolver

    async def get(self):
        self.set_header("Cache-Control", "no-store")
        if self.shared and self.shared.get("opponents") and self.shared["opponents"].active:
            self.render("web/picoweb/templates/opponent.html")
            return
        web_speech = True
        web_speech_fallback = True
        web_audio_backend = False
        tutor_watch_active = False
        if self.shared is not None:
            web_audio_backend = self._get_web_audio_backend_setting()
            web_speech_fallback = self._get_web_speech_setting()
            web_speech = web_speech_fallback
            if web_audio_backend:
                # Backend audio takes priority over browser speech synthesis.
                web_speech = False
            tutor_watch_active = bool(self.shared.get("tutor_watch_active", False))
        tutor_settings_json = json.dumps(_tutor_settings_from_shared(self.shared))
        pieces = self.shared.get("pieces", self.pieces) if self.shared else self.pieces
        board = self.shared.get("web-board-theme", self.board) if self.shared else self.board
        theme_setting = self.shared.get("theme", self.theme) if self.shared else self.theme
        theme = await _resolve_web_theme(theme_setting, self.theme, self.theme_resolver)
        theme_menu_setting = theme_setting if theme_setting in ("auto", "dark", "light", "time") else theme
        eboard_name = _active_eboard_name()
        variant = self.shared.get("variant", "chess") if self.shared else "chess"
        self.render(
            "web/picoweb/templates/clock.html",
            theme=theme,
            theme_setting_json=json.dumps(theme_menu_setting),
            pieces=pieces,
            board=board,
            web_speech=web_speech,
            web_speech_fallback=web_speech_fallback,
            web_audio_backend=web_audio_backend,
            tutor_watch_active=tutor_watch_active,
            tutor_settings_json=tutor_settings_json,
            pico_version=pico_version,
            eboard_name=eboard_name,
            variant=variant,
        )

    def _get_web_speech_setting(self) -> bool:
        web_speech_local = self.shared.get("web_speech_local", False)
        web_speech_remote = self.shared.get("web_speech_remote", True)
        if _is_local_request(self.request):
            return web_speech_local
        return web_speech_remote

    def _get_web_audio_backend_setting(self) -> bool:
        if _is_local_request(self.request):
            return False
        return bool(self.shared.get("web_audio_backend_remote", False))


class RetroClockHandler(ServerRequestHandler):
    """Render the compact clock-only web client for small retro displays."""

    def initialize(self, theme="dark", shared=None):
        self.theme = theme
        self.shared = shared

    def get(self):
        self.set_header("Cache-Control", "no-store")
        artwork = self.get_query_argument("artwork", "")
        if artwork not in ("original", "limited"):
            artwork = ""
        self.render("web/picoweb/templates/retro_clock.html", theme=self.theme, artwork=artwork)


class HelpHandler(ServerRequestHandler):
    def initialize(self, theme="dark"):
        self.theme = theme

    def get(self):
        self.render("web/picoweb/templates/help.html", theme=self.theme)


def _render_manual_inline(text: str) -> str:
    escaped = html_lib.escape(text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)


def _render_manual_markdown(markdown_text: str) -> str:
    html_parts: list[str] = []
    paragraph_lines: list[str] = []
    list_type: str | None = None
    list_items: list[str] = []
    current_item_lines: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if paragraph_lines:
            html_parts.append(f"<p>{_render_manual_inline(' '.join(paragraph_lines))}</p>")
            paragraph_lines = []

    def flush_list_item() -> None:
        nonlocal current_item_lines
        if current_item_lines:
            list_items.append(_render_manual_inline(" ".join(current_item_lines)))
            current_item_lines = []

    def flush_list() -> None:
        nonlocal list_type, list_items
        flush_list_item()
        if list_type and list_items:
            html_parts.append(f"<{list_type}>")
            html_parts.extend(f"<li>{item}</li>" for item in list_items)
            html_parts.append(f"</{list_type}>")
        list_type = None
        list_items = []

    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            flush_list()
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            html_parts.append(f"<h{level}>{_render_manual_inline(heading.group(2))}</h{level}>")
            continue

        unordered = re.match(r"^[-*]\s+(.+)$", stripped)
        ordered = re.match(r"^\d+\.\s+(.+)$", stripped)
        if unordered or ordered:
            list_match = unordered or ordered
            assert list_match is not None
            flush_paragraph()
            new_list_type = "ul" if unordered else "ol"
            if list_type != new_list_type:
                flush_list()
                list_type = new_list_type
            else:
                flush_list_item()
            current_item_lines = [list_match.group(1)]
            continue

        if list_type and raw_line[:1].isspace() and current_item_lines:
            current_item_lines.append(stripped)
            continue

        flush_list()
        paragraph_lines.append(stripped)

    flush_paragraph()
    flush_list()
    return "\n".join(html_parts)


class ManualHandler(ServerRequestHandler):
    def get(self):
        manual_path = os.path.join(os.path.dirname(__file__), "manual", "user-manual-en-GB.md")
        try:
            with open(manual_path, "r", encoding="utf-8") as manual_file:
                manual_markdown = manual_file.read()
        except OSError:
            self.set_status(404)
            self.write("User manual not found")
            return

        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.write(
            """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PicoChess Web Client User Manual</title>
<style>
:root { color-scheme: light; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 17px;
  line-height: 1.62;
  color: #202124;
  background: #ffffff;
  max-width: 880px;
  margin: 0 auto;
  padding: 40px 28px 72px;
}
h1 { font-size: 2.25rem; line-height: 1.15; margin: 0 0 0.4em; }
h2 { font-size: 1.55rem; margin: 2.2em 0 0.55em; border-top: 1px solid #ddd; padding-top: 0.9em; }
h3 { font-size: 1.15rem; margin: 1.55em 0 0.25em; }
p { margin: 0.55em 0 0.9em; }
ul, ol { margin: 0.45em 0 1em 1.35em; padding: 0; }
li { margin: 0.25em 0; }
code { background: #f1f3f4; border-radius: 4px; padding: 0.1em 0.25em; }
.manual-topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  justify-content: flex-end;
  margin: -24px -12px 20px;
  padding: 8px 0;
  background: rgba(255, 255, 255, 0.92);
}
.manual-close {
  min-width: 120px;
  min-height: 48px;
  border: 1px solid #9aa0a6;
  border-radius: 8px;
  background: #1a73e8;
  color: #ffffff;
  font: inherit;
  font-weight: 600;
  line-height: 1;
  padding: 0 18px;
  cursor: pointer;
}
.manual-close:active { transform: translateY(1px); }
@media print {
  body { max-width: none; padding: 18mm; font-size: 11.5pt; }
  .manual-topbar { display: none; }
  h2 { break-after: avoid; }
  h3 { break-after: avoid; }
}
</style>
<script>
function closeManual() {
  window.close();
  window.setTimeout(function () {
    if (window.history.length > 1) {
      window.history.back();
    } else {
      window.location.href = "/";
    }
  }, 150);
}
</script>
</head>
<body>
<div class="manual-topbar">
<button class="manual-close" type="button" onclick="closeManual()">Close manual</button>
</div>
"""
            + _render_manual_markdown(manual_markdown)
            + """
</body>
</html>
"""
        )


class UploadPageHandler(tornado.web.RequestHandler):
    def get(self):
        self.render("web/picoweb/templates/upload.html")


class SettingsPageHandler(tornado.web.RequestHandler):
    def initialize(self, theme="dark"):
        self.theme = theme

    async def get(self):
        if not await _require_auth_if_remote(self, "Settings"):
            return
        self.render("web/picoweb/templates/settings.html", theme=self.theme)


class SettingsDataHandler(ServerRequestHandler):
    async def get(self):
        if not await _require_auth_if_remote(self, "Settings"):
            return
        _, _, entries, _ = _load_ini_entries()
        payload = [
            {
                "key": item["key"],
                "value": item["value"],
                "enabled": item["enabled"],
                "help": item.get("help", ""),
            }
            for item in entries
        ]
        self.set_header("Content-Type", "application/json")
        self.write({"entries": payload})


class SettingsSaveHandler(ServerRequestHandler):
    def initialize(self, shared=None):
        self.shared = shared

    async def post(self):
        if not await _require_auth_if_remote(self, "Settings"):
            return
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self.set_status(400)
            self.write({"error": "Invalid JSON payload"})
            return
        entries = payload.get("entries")
        if not isinstance(entries, list):
            self.set_status(400)
            self.write({"error": "Invalid entries payload"})
            return

        ini_path, lines, _, _ = _load_ini_entries()
        entries_by_key = {}
        keys_in_order = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            key = str(entry.get("key", "")).strip()
            if not key:
                continue
            if not INI_LINE_RE.match(f"{key} = "):
                continue
            if key not in entries_by_key:
                keys_in_order.append(key)
            value = str(entry.get("value", ""))
            if "\n" in value or "\r" in value:
                continue
            entries_by_key[key] = {
                "value": value,
                "enabled": bool(entry.get("enabled", False)),
            }

        def _line_for_entry(entry_key, entry_value, enabled):
            prefix = "" if enabled else "#"
            return f"{prefix}{entry_key} = {entry_value}\n"

        new_lines = []
        written_keys = set()
        for line in lines:
            match = INI_LINE_RE.match(line)
            if not match:
                new_lines.append(line)
                continue
            key = match.group(2)
            entry = entries_by_key.get(key)
            if not entry:
                new_lines.append(line)
                continue
            if key in written_keys:
                continue
            current_value = match.group(3).strip()
            is_commented = match.group(1) is not None
            if entry["enabled"]:
                if is_commented and current_value == entry["value"]:
                    new_lines.append(_line_for_entry(key, current_value, True))
                else:
                    new_lines.append(_line_for_entry(key, entry["value"], True))
            else:
                if is_commented and current_value == entry["value"]:
                    new_lines.append(line)
                else:
                    new_lines.append(_line_for_entry(key, entry["value"], False))
            written_keys.add(key)

        for key in keys_in_order:
            entry = entries_by_key[key]
            if not entry["enabled"] or key in written_keys:
                continue
            if new_lines and not new_lines[-1].endswith("\n"):
                new_lines[-1] += "\n"
            new_lines.append(_line_for_entry(key, entry["value"], True))

        with open(ini_path, "w", encoding="utf-8") as ini_file:
            ini_file.writelines(new_lines)

        # Update shared state for settings that take effect without restart
        if self.shared is not None:
            pieces_entry = entries_by_key.get("pieces")
            if pieces_entry and pieces_entry["enabled"]:
                self.shared["pieces"] = pieces_entry["value"]

            web_board_theme_entry = entries_by_key.get("web-board-theme")
            if web_board_theme_entry and web_board_theme_entry["enabled"]:
                self.shared["web-board-theme"] = web_board_theme_entry["value"]

            theme_entry = entries_by_key.get("theme")
            if theme_entry and theme_entry["enabled"]:
                self.shared["theme"] = theme_entry["value"]
                dgtmenu = self.shared.get("dgtmenu")
                try:
                    theme = Theme[theme_entry["value"].upper()]
                except KeyError:
                    theme = None
                if dgtmenu and theme:
                    dgtmenu.set_theme(theme)

            phone_speaker_entry = entries_by_key.get("web-audio-backend-remote")
            if phone_speaker_entry:
                enabled = phone_speaker_entry["enabled"] and str(phone_speaker_entry["value"]).lower() in (
                    "1",
                    "true",
                    "yes",
                    "on",
                )
                self.shared["web_audio_backend_remote"] = enabled
                self.shared.setdefault("system_info", {})["web_audio_backend_remote"] = enabled
                EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"web_audio_backend_remote": enabled}})

        self.set_header("Content-Type", "application/json")
        self.write({"status": "ok"})


class WifiSetupPageHandler(tornado.web.RequestHandler):
    async def get(self):
        allow_unauth = _allow_onboard_without_auth()
        if not allow_unauth or not _is_private_request(self.request):
            if not await _require_auth_if_remote(self, "WiFi Setup"):
                return
        self.render("web/picoweb/templates/onboard.html")


class WifiSetupHandler(ServerRequestHandler):
    async def post(self):
        allow_unauth = _allow_onboard_without_auth()
        if not allow_unauth or not _is_private_request(self.request):
            if not await _require_auth_if_remote(self, "WiFi Setup"):
                return
        try:
            payload = json.loads(self.request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self.set_status(400)
            self.write({"error": "Invalid JSON payload"})
            return
        ssid = str(payload.get("ssid", "")).strip()
        password = str(payload.get("password", ""))
        hidden = bool(payload.get("hidden", False))
        if not ssid or len(ssid) > 32:
            self.set_status(400)
            self.write({"error": "Invalid SSID"})
            return
        if password and len(password) < 8:
            self.set_status(400)
            self.write({"error": "Password must be at least 8 characters"})
            return
        nmcli = "/usr/bin/nmcli"
        if not os.path.exists(nmcli):
            self.set_status(500)
            self.write({"error": "NetworkManager (nmcli) not available"})
            return
        cmd = ["sudo", "-n", nmcli, "dev", "wifi", "connect", ssid]
        if password:
            cmd += ["password", password]
        if hidden:
            cmd += ["hidden", "yes"]
        loop = asyncio.get_event_loop()
        try:
            result = await loop.run_in_executor(
                None, lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            )
        except subprocess.TimeoutExpired:
            self.set_status(504)
            self.write({"error": "Wi-Fi connect timed out"})
            return
        if result.returncode != 0:
            self.set_status(500)
            self.write({"error": (result.stderr or result.stdout or "Wi-Fi connect failed").strip()})
            return
        try:
            ip_result = await loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    ["sudo", "-n", nmcli, "-g", "IP4.ADDRESS", "dev", "show", "wlan0"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                ),
            )
        except subprocess.TimeoutExpired:
            ip_result = subprocess.CompletedProcess([], 124, stdout="", stderr="timeout")
        ip_addr = ""
        if ip_result.returncode == 0:
            ip_addr = ip_result.stdout.strip().split("\n")[0].split("/")[0]
        self.set_header("Content-Type", "application/json")
        self.write({"status": "ok", "ip": ip_addr})


class SettingsActionHandler(ServerRequestHandler):
    async def post(self, action: str):
        allow_unauth = _allow_onboard_without_auth()
        if action == "wifi-hotspot":
            if not allow_unauth or not _is_private_request(self.request):
                if not await _require_auth_if_remote(self, "Settings"):
                    return
        else:
            if not await _require_auth_if_remote(self, "Settings"):
                return
        if action not in ("wifi-hotspot", "bt-pair", "bt-fix", "bt-reconnect"):
            self.set_status(404)
            self.write({"error": "Unknown action"})
            return
        if action == "wifi-hotspot":
            cmd = ["sudo", "-n", "/opt/picochess/wifi-hotspot-connect"]
            timeout = 30
        elif action == "bt-pair":
            cmd = ["sudo", "-n", "/opt/picochess/pair-phone"]
            timeout = 50
        elif action == "bt-fix":
            cmd = ["sudo", "-n", "/usr/local/libexec/picochess/Fix_bluetooth.sh"]
            timeout = 60
        else:  # bt-reconnect
            cmd = ["sudo", "-n", "/usr/local/libexec/picochess/reconnect-dgt-bt.sh"]
            timeout = 30
        loop = asyncio.get_event_loop()
        try:
            result = await loop.run_in_executor(
                None, lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            )
        except subprocess.TimeoutExpired:
            self.set_status(504)
            self.write({"error": f"{action} timed out"})
            return
        if result.returncode != 0:
            self.set_status(500)
            self.write({"error": (result.stderr or result.stdout or "Action failed").strip()})
            return
        self.set_header("Content-Type", "application/json")
        self.write({"status": "ok"})


class WebServer:
    def __init__(self):
        pass

    def make_app(
        self, theme: str, pieces: str, board: str, shared: dict, theme_resolver=None
    ) -> tornado.web.Application:
        """define web pages and their handlers"""
        wsgi_app = tornado.wsgi.WSGIContainer(pw)
        handlers: list[Any] = [
            (
                r"/",
                ChessBoardHandler,
                dict(
                    theme=theme,
                    pieces=pieces,
                    board=board,
                    shared=shared,
                    theme_resolver=theme_resolver,
                ),
            ),
            (r"/clock", RetroClockHandler, dict(theme=theme, shared=shared)),
            (r"/event", EventHandler, dict(shared=shared)),
            (r"/dgt", DGTHandler, dict(shared=shared)),
            (r"/info", InfoHandler, dict(shared=shared, theme=theme, theme_resolver=theme_resolver)),
            (r"/book", BookHandler, dict(shared=shared)),
            (r"/help", HelpHandler, dict(theme=theme)),
            (r"/manual/?", ManualHandler),
            (r"/manual/user-manual-en-GB.html", ManualHandler),
            (r"/channel", ChannelHandler, dict(shared=shared)),
        ]
        if "event_api" in shared:
            from event_api import ObserverSocket

            handlers.append((r"/api/v1/events", ObserverSocket, dict(feed=shared["event_api"])))
        if "opponents" in shared:
            from opponent.socket import OpponentSocket

            handlers.append((r"/opponent", OpponentControls, dict(shared=shared)))
            handlers.append((r"/api/v1/opponent", OpponentSocket, dict(session=shared["opponents"])))
        if UploadHandler is not None:
            handlers.extend(
                [
                    (r"/upload-pgn", UploadHandler),
                    (r"/upload", UploadPageHandler),
                ]
            )
        handlers.extend(
            [
                (r"/settings", SettingsPageHandler, dict(theme=theme)),
                (r"/settings/data", SettingsDataHandler),
                (r"/settings/save", SettingsSaveHandler, dict(shared=shared)),
            ]
        )
        if _supports_linux_host_integration():
            handlers.extend(
                [
                    (r"/settings/action/(wifi-hotspot|bt-pair|bt-fix|bt-reconnect)", SettingsActionHandler),
                    (r"/onboard", WifiSetupPageHandler),
                    (r"/onboard/wifi", WifiSetupHandler),
                ]
            )
        handlers.append((r".*", tornado.web.FallbackHandler, {"fallback": wsgi_app}))
        return tornado.web.Application(handlers)


class WebVr(DgtIface):
    """Handle the web (clock) communication."""

    def __init__(self, shared, dgtboard: EBoardProtocol, loop: asyncio.AbstractEventLoop):
        super(WebVr, self).__init__(dgtboard, loop)
        self.shared = shared
        # virtual_timer is a web clock updater, loop is started in parent
        self.virtual_timer = AsyncRepeatingTimer(1, self._runclock, self.loop)
        self.enable_dgtpi = dgtboard.is_pi
        self.clock_show_time = True
        self._last_runclock_time = 0.0  # wall-clock time of last _runclock tick
        self._runclock_elapsed_carry = 0.0  # keep sub-second drift until it adds up to a full second

        # keep the last time to find out errorous DGT_MSG_BWTIME messages (error: current time > last time)
        self.r_time = 3600 * 10  # max value cause 10h cant be reached by clock
        self.l_time = 3600 * 10  # max value cause 10h cant be reached by clock

    async def initialize(self):
        """async inits moved here"""
        sub = 2 if self.dgtboard.is_pi else 0
        await DisplayMsg.show(Message.DGT_CLOCK_VERSION(main=2, sub=sub, dev="web", text=None))

    def _create_clock_text(self):
        if "clock_text" not in self.shared:
            self.shared["clock_text"] = {}
        if "clock_running" not in self.shared:
            self.shared["clock_running"] = False

    def _clock_event(self, text, game_result=False):
        self._create_clock_text()
        return _clock_event(self.shared, text, running=self.side_running != ClockSide.NONE, game_result=game_result)

    async def _runclock(self):
        """callback from AsyncRepeatingTimer once every second"""
        # this is probably only to show a running web clock
        # the clock time is handled by TimeControl class
        now = time.time()
        if self._last_runclock_time:
            self._runclock_elapsed_carry += max(0.0, now - self._last_runclock_time)
        else:
            self._runclock_elapsed_carry += 1.0
        self._last_runclock_time = now
        elapsed = int(self._runclock_elapsed_carry)
        self._runclock_elapsed_carry -= elapsed
        if self.side_running == ClockSide.LEFT:
            time_left = max(0, self.l_time - elapsed)
            if time_left <= 0:
                logger.info("negative/zero time left: %s", time_left)
                self.virtual_timer.stop()
                time_left = 0
            self.l_time = time_left
        if self.side_running == ClockSide.RIGHT:
            time_right = max(0, self.r_time - elapsed)
            if time_right <= 0:
                logger.info("negative/zero time right: %s", time_right)
                self.virtual_timer.stop()
                time_right = 0
            self.r_time = time_right
        # logger.debug(
        #    "(web) clock new time received l:%s r:%s", hms_time(self.l_time), hms_time(self.r_time)
        # )
        await DisplayMsg.show(
            Message.DGT_CLOCK_TIME(time_left=self.l_time, time_right=self.r_time, connect=True, dev="web")
        )
        self._display_time(self.l_time, self.r_time)

    def _display_time(self, time_left: int, time_right: int):
        if time_left >= 3600 * 10 or time_right >= 3600 * 10:
            logger.debug("time values not set - abort function")
            return False
        elif self.clock_show_time:
            l_hms = hms_time(time_left)
            r_hms = hms_time(time_right)
            if ModeInfo.get_clock_side() == "left":
                text_l = "{}:{:02d}.{:02d}".format(l_hms[0], l_hms[1], l_hms[2])
                text_r = "{}:{:02d}.{:02d}".format(r_hms[0], r_hms[1], r_hms[2])
                icon_d = "fa-caret-right" if self.side_running == ClockSide.RIGHT else "fa-caret-left"
                left_running = self.side_running == ClockSide.LEFT
            else:
                text_r = "{}:{:02d}.{:02d}".format(l_hms[0], l_hms[1], l_hms[2])
                text_l = "{}:{:02d}.{:02d}".format(r_hms[0], r_hms[1], r_hms[2])
                icon_d = "fa-caret-right" if self.side_running == ClockSide.LEFT else "fa-caret-left"
                left_running = self.side_running == ClockSide.RIGHT
            if self.side_running == ClockSide.NONE:
                icon_d = "fa-sort"
                l_cls, r_cls = "ctime-l", "ctime-r"
            else:
                l_cls = "ctime-l ctime-active" if left_running else "ctime-l ctime-inactive"
                r_cls = "ctime-r ctime-active" if not left_running else "ctime-r ctime-inactive"
            text = (
                f'<span class="{l_cls}">{text_l}</span>'
                f'<i class="fa {icon_d}"></i>'
                f'<span class="{r_cls}">{text_r}</span>'
            )
            EventHandler.write_to_clients(self._clock_event(text))
            return True
        return False

    def display_move_on_clock(self, message):
        """Display a move on the web clock."""
        is_new_rev2 = self.dgtboard.is_revelation and self.dgtboard.enable_revelation_pi
        if self.enable_dgt3000 or is_new_rev2 or self.enable_dgtpi:
            bit_board, text = self.get_san(message, not self.enable_dgtpi)
            points = "..." if message.side == ClockSide.RIGHT else "."
            if self.enable_dgtpi:
                text = "{:3d}{:s}{:s}".format(bit_board.fullmove_number, points, text)
            else:
                text = "{:2d}{:s}{:s}".format(bit_board.fullmove_number % 100, points, text)
        else:
            # Web-only path: always compute SAN with full move number.
            bit_board = self._mk_board(message)
            if bit_board.is_legal(message.move):
                san = bit_board.san(message.move)
            else:
                san = message.move.uci()
            points = "..." if message.side == ClockSide.RIGHT else "."
            text = "{:d}{:s}{:s}".format(bit_board.fullmove_number, points, san)
        if self.get_name() not in message.devs:
            logger.debug("ignored %s - devs: %s", text, message.devs)
            return True
        self.clock_show_time = False
        logger.debug("[%s]", text)
        EventHandler.write_to_clients(self._clock_event(text))
        return True

    def display_text_on_clock(self, message):
        """Display a text on the web clock."""
        if message.web_text != "":
            text = message.web_text
        else:
            text = message.large_text
        if self.get_name() not in message.devs:
            logger.debug("ignored %s - devs: %s", text, message.devs)
            return True
        self.clock_show_time = False
        logger.debug("[%s]", text)
        EventHandler.write_to_clients(self._clock_event(text, game_result=bool(getattr(message, "game_result", False))))
        return True

    def display_time_on_clock(self, message):
        """Display the time on the web clock."""
        if self.get_name() not in message.devs:
            logger.debug("ignored endText - devs: %s", message.devs)
            return True
        # The web clock also caches its last payload for newly connected
        # clients. Restore the stopped clock after a timed move/text message;
        # otherwise that temporary message survives indefinitely and is sent
        # again on reconnect.
        self.clock_show_time = True
        if not self._display_time(self.l_time, self.r_time):
            # Before the first SET_CLOCK there is no useful time to render.
            # Clear the expired temporary message instead of caching it for
            # future websocket clients.
            EventHandler.write_to_clients(self._clock_event(""))
        return True

    async def stop_clock(self, devs: set):
        """Stop the time on the web clock."""
        if self.get_name() not in devs:
            logger.debug("ignored stopClock - devs: %s", devs)
            return True
        if self.virtual_timer.is_running():
            self.virtual_timer.stop()
        self._resume_clock(ClockSide.NONE)
        self._create_clock_text()
        EventHandler.write_to_clients(
            _clock_event(
                self.shared, self.shared["clock_text"], running=False,
                game_result=bool(self.shared.get("clock_game_result")),
            )
        )
        return True

    def _resume_clock(self, side: ClockSide):
        self.side_running = side
        return True

    async def start_clock(self, side: ClockSide, devs: set):
        """Start the time on the web clock."""
        if self.get_name() not in devs:
            logger.debug("ignored startClock - devs: %s", devs)
            return True
        if self.virtual_timer.is_running():
            self.virtual_timer.stop()
        if side != ClockSide.NONE:
            self._last_runclock_time = time.time()
            self._runclock_elapsed_carry = 0.0
            self.virtual_timer.start()
        self._resume_clock(side)
        self.clock_show_time = True
        self._display_time(self.l_time, self.r_time)
        return True

    def set_clock(self, time_left: int, time_right: int, devs: set):
        """Set the web clock and immediately refresh a stopped time display."""
        if self.get_name() not in devs:
            logger.debug("ignored setClock - devs: %s", devs)
            return True
        self.l_time = time_left
        self.r_time = time_right
        # CLOCK_SET and CLOCK_START are separate dispatch commands.  During
        # engine/menu setup the latter may be delayed or superseded by a timed
        # text message, leaving the browser on stale unequal values.  A stopped
        # clock that is already showing time can safely publish the new pair
        # here; active timed text remains visible until DISPLAY_TIME restores it.
        if self.side_running == ClockSide.NONE and self.clock_show_time:
            self._display_time(self.l_time, self.r_time)
        return True

    def light_squares_on_revelation(self, uci_move):
        """Light the rev2 squares."""
        result = {"event": "Light", "move": uci_move}
        EventHandler.write_to_clients(result)
        return True

    def light_square_on_revelation(self, square):
        """Light the rev2 square."""
        uci_move = square + square
        result = {"event": "Light", "move": uci_move}
        EventHandler.write_to_clients(result)
        return True

    def clear_light_on_revelation(self):
        """Clear all leds from rev2."""
        result = {"event": "Clear"}
        EventHandler.write_to_clients(result)
        return True

    def promotion_done(self, uci_move):
        pass

    def get_name(self):
        """Return name."""
        return "web"

    def _create_task(self, msg):
        # put callback to be executed by Tornado main event loop
        self.loop.create_task(self._process_message(msg))


class WebDisplay(DisplayMsg):
    level_text_sav = ""
    level_name_sav = ""
    engine_elo_sav = ""
    user_elo_sav = ""
    result_sav = ""
    engine_name = "Picochess"

    @staticmethod
    def _text_to_label(text_obj) -> str:
        """Extract a plain string from a DGT Text object or passthrough if already a str."""
        return _text_to_label(text_obj)

    @staticmethod
    def _tc_to_label(tc_init: dict) -> str:
        """Derive a short human-readable time-control label from a tc_init dict."""
        if not tc_init:
            return ""
        from dgt.util import TimeMode

        mode = tc_init.get("mode")
        depth = tc_init.get("depth") or 0
        node = tc_init.get("node") or 0
        moves = tc_init.get("moves_to_go") or 0
        blitz = tc_init.get("blitz") or 0
        fixed = tc_init.get("fixed") or 0
        fisch = tc_init.get("fischer") or 0
        blitz2 = tc_init.get("blitz2") or 0
        if depth:
            return f"{depth} ply"
        if node:
            return f"{node}k nodes"
        if moves:
            return f"{moves}/{blitz}+{fisch}/{blitz2}" if fisch else f"{moves}/{blitz}/{blitz2}"
        if mode == TimeMode.FISCHER:
            return f"{blitz}+{fisch}"
        if mode == TimeMode.BLITZ:
            return f"{blitz} min"
        if mode == TimeMode.FIXED:
            return f"{fixed} s"
        return ""

    def __init__(self, shared: dict, loop: asyncio.AbstractEventLoop):
        super(WebDisplay, self).__init__(loop)
        self.shared = shared
        self._task = None  # task for message consumer
        self.starttime = datetime.datetime.now().strftime("%H:%M:%S")
        self.analysis_state = {
            "depth": None,
            "score": None,
            "mate": None,
            "pv": None,
            "fen": None,
        }

    def _reset_analysis_state(self) -> None:
        self.analysis_state = {
            "depth": None,
            "score": None,
            "mate": None,
            "pv": None,
            "fen": None,
        }

    def _create_game_info(self):
        if "game_info" not in self.shared:
            self.shared["game_info"] = {}

    def _create_system_info(self):
        if "system_info" not in self.shared:
            self.shared["system_info"] = {}
        self.shared["system_info"]["version"] = pico_version
        self.shared["system_info"]["eboard_name"] = _active_eboard_name()
        self.shared["system_info"].setdefault("engine_ready_revision", 0)
        self.shared["system_info"].setdefault("position_checkpoint_available", False)
        self.shared["system_info"].setdefault("position_checkpoint_return_mode", None)

    def _set_pending_engine_move(self, pending: bool):
        """Publish whether an announced engine move is waiting on the physical board."""
        self._create_system_info()
        pending = bool(pending)
        if self.shared["system_info"].get("pending_engine_move") == pending:
            return
        self.shared["system_info"]["pending_engine_move"] = pending
        EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"pending_engine_move": pending}})

    def _set_game_started(self, started: bool, force: bool = False):
        """Publish the active-game lifecycle state used by the web client."""
        self._create_system_info()
        started = bool(started)
        if not force and self.shared["system_info"].get("game_started") == started:
            return
        self.shared["system_info"]["game_started"] = started
        EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"game_started": started}})

    def _create_headers(self):
        if "headers" not in self.shared:
            self.shared["headers"] = OrderedDict()

    def _build_game_header(
        self, pgn_game: chess.pgn.Game, keep_these_headers: dict | None = None
    ):
        """Build the game headers for the current game"""
        if ModeInfo.get_pgn_mode() and keep_these_headers:
            pgn_game.headers.update(keep_these_headers)
            return
        if WebDisplay.result_sav:
            pgn_game.headers["Result"] = WebDisplay.result_sav
        pgn_game.headers["Event"] = "PicoChess game"
        pgn_game.headers["Site"] = "picochess.org"
        pgn_game.headers["Date"] = datetime.datetime.today().strftime("%Y.%m.%d")
        pgn_game.headers["Round"] = "?"
        pgn_game.headers["White"] = "?"
        pgn_game.headers["Black"] = "?"

        user_name = "User"

        user_elo = "-"
        comp_elo: int | str = 2500
        rspeed = 1
        retro_speed = 100
        retro_speed_str = ""

        if "system_info" in self.shared:
            if "user_name" in self.shared["system_info"]:
                user_name = self.shared["system_info"]["user_name"]
            if "engine_name" in self.shared["system_info"]:
                WebDisplay.engine_name = self.shared["system_info"]["engine_name"]
            if "rspeed" in self.shared["system_info"]:
                rspeed = self.shared["system_info"]["rspeed"]
                retro_speed = int(100 * round(float(rspeed), 2))
                if ModeInfo.get_emulation_mode():
                    retro_speed_str = " (" + str(retro_speed) + "%" + ")"
                    if retro_speed < 20:
                        retro_speed_str = " (full speed)"
                else:
                    retro_speed_str = ""
            if "user_elo" in self.shared["system_info"]:
                user_elo = self.shared["system_info"]["user_elo"]
            if "engine_elo" in self.shared["system_info"]:
                comp_elo = self.shared["system_info"]["engine_elo"]

        if "game_info" in self.shared:
            if "level_text" in self.shared["game_info"]:
                text = self.shared["game_info"]["level_text"]
                engine_level = " ({0})".format(text.large_text)
                if text.large_text == "" or text.large_text == " ":
                    engine_level = ""
            else:
                engine_level = ""
            if "level_name" in self.shared["game_info"]:
                level_name = self.shared["game_info"]["level_name"]
                if level_name.startswith("Elo@"):
                    comp_elo = int(level_name[4:])
                    engine_level = ""
                elif level_name.startswith("Level@"):
                    try:
                        comp_elo = "Level {}".format(int(level_name[6:]))
                    except ValueError:
                        comp_elo = level_name[6:]
                    engine_level = ""
                elif "@" in level_name:
                    suffix = level_name.rsplit("@", 1)[-1]
                    if suffix.isdigit():
                        comp_elo = int(suffix)
                        engine_level = ""
            if self.shared["game_info"].get("interaction_mode") == Mode.ENGINE_MATCH:
                system_info = self.shared.get("system_info", {})
                remote_name = system_info.get("engine_match_remote_engine_name") or "Remote"
                remote_elo = system_info.get("engine_match_remote_engine_elo") or "-"
                pgn_game.headers["White"] = WebDisplay.engine_name
                pgn_game.headers["Black"] = str(remote_name)
                pgn_game.headers["WhiteElo"] = str(system_info.get("engine_elo") or "-")
                pgn_game.headers["BlackElo"] = str(remote_elo)
            elif "play_mode" in self.shared["game_info"]:
                if self.shared["game_info"]["play_mode"] == PlayMode.USER_WHITE:
                    pgn_game.headers["White"] = user_name
                    pgn_game.headers["Black"] = WebDisplay.engine_name + engine_level + retro_speed_str
                    pgn_game.headers["WhiteElo"] = str(user_elo)
                    pgn_game.headers["BlackElo"] = str(comp_elo)
                else:
                    pgn_game.headers["White"] = WebDisplay.engine_name + engine_level + retro_speed_str
                    pgn_game.headers["Black"] = user_name
                    pgn_game.headers["WhiteElo"] = str(comp_elo)
                    pgn_game.headers["BlackElo"] = str(user_elo)
            if "PGN Replay" in WebDisplay.engine_name:
                # keep headers from shared state; do not re-read transfer file
                pass

        if "ip_info" in self.shared:
            if "location" in self.shared["ip_info"]:
                pgn_game.headers["Site"] = self.shared["ip_info"]["location"]

        pgn_game.headers["Time"] = self.starttime
        # issue 55 - keep headers if existing valid header is given
        if keep_these_headers is not None:
            # issue #78 dont keep old FEN in headers to avoid webdisplay freeze
            cleaned = keep_essential_headers(keep_these_headers)
            ensure_important_headers(cleaned)  # #97 ensure "?" in important headers
            pgn_game.headers.update(cleaned)

    async def task(self, message):
        """Message task consumer for WebDisplay messages"""
        message_history_scope = dict(history_scope(self.shared))

        def _set_normal_pgn():
            if self.shared["system_info"].get("old_engine", "") != "":
                self.shared["system_info"]["engine_name"] = self.shared["system_info"]["old_engine"]
                self.shared["system_info"]["old_engine"] = ""

            if self.shared["system_info"].get("user_name_orig", "") != "":
                self.shared["system_info"]["user_name"] = self.shared["system_info"]["user_name_orig"]
                self.shared["system_info"]["user_name_orig"] = ""

            if WebDisplay.engine_elo_sav != "":
                self.shared["system_info"]["engine_elo"] = WebDisplay.engine_elo_sav
                WebDisplay.engine_elo_sav = ""

            if WebDisplay.user_elo_sav != "":
                self.shared["system_info"]["user_elo"] = WebDisplay.user_elo_sav
                WebDisplay.user_elo_sav = ""

            if WebDisplay.level_text_sav != "":
                self.shared["game_info"]["level_text"] = WebDisplay.level_text_sav
                WebDisplay.level_text_sav = ""

            if WebDisplay.level_name_sav != "":
                self.shared["game_info"]["level_name"] = WebDisplay.level_name_sav
                WebDisplay.level_name_sav = ""

            _build_headers()
            _send_headers()

        def _variant_board_fen(game: chess.Board) -> str:
            """Return board_fen with variant rules applied (e.g. atomic explosions).

            For atomic: replays the move stack on an AtomicBoard so captured
            pieces and their neighbours are removed.  For all other variants
            the standard board_fen is returned unchanged.
            """
            variant = self.shared.get("variant", "chess")
            if variant == "atomic":
                try:
                    atm = replay_variant_board(game, chess.variant.AtomicBoard)
                    return atm.board_fen()
                except Exception:
                    pass  # fall through to standard
            return game.board_fen()

        def _oldstyle_fen(game: chess.Board):
            variant = self.shared.get("variant", "chess")
            if variant == "atomic" and game.move_stack:
                try:
                    atm = replay_variant_board(game, chess.variant.AtomicBoard)
                    return atm.fen()
                except Exception:
                    pass  # fall through to standard
            elif variant == "racingkings":
                try:
                    rkb = replay_variant_board(game, chess.variant.RacingKingsBoard)
                    return rkb.fen()
                except Exception:
                    pass  # fall through to standard
            builder = []
            builder.append(_variant_board_fen(game))
            builder.append("w" if game.turn == chess.WHITE else "b")
            builder.append(game.castling_xfen())
            builder.append(chess.SQUARE_NAMES[game.ep_square] if game.ep_square else "-")
            builder.append(str(game.halfmove_clock))
            builder.append(str(game.fullmove_number))
            return " ".join(builder)

        def _build_headers():
            self._create_headers()
            if ModeInfo.get_pgn_mode() and self.shared.get("headers"):
                return
            pgn_game = pgn.Game()
            self._build_game_header(pgn_game)  # rebuilds game headers
            self.shared["headers"].update(pgn_game.headers)

        def _send_headers():
            # get_last_move (also used by MCP) returns this cached PGN without
            # the separate Header event consumed by browser websocket clients.
            # Refresh player metadata without reparsing or changing the game.
            cached = self.shared.get("last_dgt_move_msg")
            if cached and cached.get("pgn"):
                header_text, separator, movetext = cached["pgn"].partition("\n\n")
                if separator:
                    headers = self.shared["headers"]
                    header_text = re.sub(
                        r'^\[(White|Black|WhiteElo|BlackElo) "[^\n]*"\]$',
                        lambda match: '[{} "{}"]'.format(match[1], headers[match[1]])
                        if match[1] in headers else match[0],
                        header_text,
                        flags=re.MULTILINE,
                    )
                    self.shared["last_dgt_move_msg"] = dict(cached, pgn=header_text + separator + movetext)
            EventHandler.write_to_clients({"event": "Header", "headers": dict(self.shared["headers"])})

        def _send_title():
            if "ip_info" in self.shared:
                EventHandler.write_to_clients({"event": "Title", "ip_info": self.shared["ip_info"]})

        def _attach_mistakes(result: dict) -> None:
            picotutor = self.shared.get("picotutor")
            if not picotutor:
                return
            try:
                result["mistakes"] = picotutor.get_eval_mistakes()
            except Exception as exc:  # pragma: no cover - defensive for UI
                logger.debug("failed to collect tutor mistakes: %s", exc)

        def _variant_history(game: chess.Board) -> dict | None:
            """Build browser history with authoritative variant FENs and SAN."""
            variant = self.shared.get("variant", "chess")
            board_types: dict[str, Any] = {
                "atomic": chess.variant.AtomicBoard,
                "antichess": chess.variant.AntichessBoard,
                "racingkings": chess.variant.RacingKingsBoard,
                "3check": chess.variant.ThreeCheckBoard,
            }
            board_type = board_types.get(variant)
            if board_type is None:
                return None
            try:
                board = board_type(game.root().fen())
                moves = []
                for move in game.move_stack:
                    entry = {
                        "uci": move.uci(),
                        "san": board.san(move),
                        "turn": "w" if board.turn == chess.WHITE else "b",
                        "fullmove": board.fullmove_number,
                    }
                    board.push(move)
                    fen = board.fen()
                    if variant == "3check":
                        fields = fen.split()
                        if len(fields) == 7:
                            fen = " ".join(fields[:4] + fields[5:])
                    entry["fen"] = fen
                    moves.append(entry)
                return {"root_fen": game.root().fen(), "moves": moves}
            except Exception as exc:
                logger.debug("cannot build variant browser history: %s", exc)
                return None

        def _attach_variant_info(result: dict, game: chess.Board | None = None) -> None:
            """Attach 3check variant info to result dict for web clients."""
            variant = self.shared.get("variant", "chess")
            result["variant"] = variant
            result.setdefault("history_scope", message_history_scope)
            if game is not None:
                variant_history = _variant_history(game)
                if variant_history is not None:
                    result["variant_history"] = variant_history
            if variant == "3check":
                result["checks"] = self.shared.get("checks_remaining", {"white": 3, "black": 3})

        def _maybe_send_analysis():
            state = self.analysis_state
            # NEW_DEPTH/NEW_PV/NEW_SCORE remain the clock/DGT compatibility
            # path.  Once picochess publishes WEB_ANALYSIS, broadcasting those
            # events as a second web payload would replace MultiPV with PV1 on
            # every cycle and make the ANALYSES row flicker.
            if self.shared.get("analysis_web_enabled"):
                return
            if self.shared.get("suppress_engine_analysis"):
                return
            if state.get("pv") is None:
                return
            if state.get("score") is None and not state.get("mate"):
                return
            pv_moves = state.get("pv") or []
            fen = None
            if "last_dgt_move_msg" in self.shared:
                fen = self.shared["last_dgt_move_msg"].get("fen")
            analysis_payload = {
                "depth": state.get("depth"),
                "score": state.get("score"),
                "mate": state.get("mate"),
                "pv": [move.uci() for move in pv_moves],
                "fen": fen,
                "source": "engine",
                "engine_name": self.shared.get("system_info", {}).get("engine_name", "Engine"),
            }
            self.shared["analysis_state"] = analysis_payload
            self.shared["analysis_state_engine"] = analysis_payload
            EventHandler.write_to_clients({"event": "Analysis", "analysis": analysis_payload})

        def _transfer(game: chess.Board, keep_these_headers: dict | None = None):
            variant = self.shared.get("variant", "chess")
            if variant == "atomic" and game.move_stack:
                try:
                    atm = replay_variant_board(game, chess.variant.AtomicBoard)
                    pgn_game = pgn.Game.from_board(atm)
                except Exception:
                    pgn_game = pgn.Game().from_board(game)
            elif variant == "antichess" and game.move_stack:
                try:
                    acb = replay_variant_board(game, chess.variant.AntichessBoard)
                    pgn_game = pgn.Game.from_board(acb)
                except Exception:
                    pgn_game = pgn.Game().from_board(game)
            elif variant == "racingkings":
                try:
                    rkb = replay_variant_board(game, chess.variant.RacingKingsBoard)
                    pgn_game = pgn.Game.from_board(rkb)
                except Exception:
                    pgn_game = pgn.Game().from_board(game)
            elif variant == "3check" and game.move_stack:
                try:
                    tcb = replay_variant_board(game, chess.variant.ThreeCheckBoard)
                    pgn_game = pgn.Game.from_board(tcb)
                except Exception:
                    pgn_game = pgn.Game().from_board(game)
            else:
                pgn_game = pgn.Game().from_board(game)
            self._build_game_header(pgn_game, keep_these_headers)
            self.shared["headers"] = pgn_game.headers
            add_picotutor_variations_to_game(pgn_game, self.shared.get("picotutor"))
            return pgn_game.accept(pgn.StringExporter(headers=True, comments=False, variations=True))

        def peek_uci(game: chess.Board):
            """Return last move in uci format."""
            try:
                return game.peek().uci()
            except IndexError:
                return chess.Move.null().uci()

        # switch-case
        if isinstance(message, Message.START_NEW_GAME):
            # Clear stale analysis so clients don't keep showing the previous
            # position's engine lines while waiting for fresh analysis output.
            self.analysis_state = {"depth": None, "score": None, "mate": None, "pv": None, "fen": None}
            for key in ("analysis_state", "analysis_state_engine", "analysis_state_tutor"):
                self.shared.pop(key, None)
            EventHandler.write_to_clients({"event": "Analysis", "analysis": None})
            WebDisplay.result_sav = ""
            self.starttime = datetime.datetime.now().strftime("%H:%M:%S")
            if ModeInfo.get_pgn_mode():
                keep_these_headers = self.shared["headers"]
            elif message.newgame:
                keep_these_headers = None
            else:
                # #78 and #55 just a new position, keep headers
                keep_these_headers = self.shared.get("headers")
            pgn_str = _transfer(message.game, keep_these_headers)
            fen = _oldstyle_fen(message.game) if message.game.move_stack else message.game.fen()
            result = {
                "pgn": pgn_str,
                "fen": fen,
                "event": "Game",
                "move": "0000",
                "play": "newgame",
            }
            _attach_variant_info(result, message.game)
            result["mistakes"] = []  # always empty for a new game
            self.shared.pop("pending_computer_move", None)  # discard any pending engine move
            self._set_pending_engine_move(False)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)
            if message.newgame:
                # issue #55 - dont reset headers if its not a real new game
                _build_headers()
                _send_headers()
                _send_title()

        elif isinstance(message, Message.IP_INFO):
            self.shared["ip_info"] = message.info
            # Expose network fields in system_info so the overlay Info
            # panel (which reads system_info) can display them.
            self._create_system_info()
            self.shared["system_info"]["ip"] = message.info.get("int_ip", "")
            self.shared["system_info"]["ext_ip"] = message.info.get("ext_ip", "")
            self.shared["system_info"]["location"] = message.info.get("location", "")

        elif isinstance(message, Message.BATTERY):
            self._create_system_info()
            pct = message.percent
            if pct == 0x7F:
                battery = "N/A"
            else:
                battery = "{}%".format(min(max(pct, 0), 99))
            previous_battery = self.shared["system_info"].get("battery")
            if battery != previous_battery:
                if battery == "N/A":
                    logger.info("DGT battery status unavailable")
                else:
                    logger.info("DGT battery status: %s", battery)
            self.shared["system_info"]["battery"] = battery
            EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"battery": battery}})

        elif isinstance(message, Message.SYSTEM_INFO):
            self._create_system_info()
            rspeed_changed = (
                "rspeed" in message.info and message.info["rspeed"] != self.shared["system_info"].get("rspeed")
            )
            self.shared["system_info"].update(message.info)
            # Let the web client know whether a physical board is connected so it
            # can make the diagram read-only when appropriate.
            self.shared["system_info"]["has_board"] = ModeInfo.get_eboard_type() != EBoardType.NOEBOARD
            if "rdisplay" in message.info:
                EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"rdisplay": message.info["rdisplay"]}})
            # store old/original values of everything from start
            if "engine_name" in message.info:
                WebDisplay.engine_name = message.info["engine_name"]
                self.shared["system_info"]["old_engine"] = WebDisplay.engine_name
            if "engine_elo" in self.shared["system_info"]:
                WebDisplay.engine_elo_sav = self.shared["system_info"]["engine_elo"]
            if "rspeed" in self.shared["system_info"]:
                self.shared["system_info"]["rspeed_orig"] = self.shared["system_info"]["rspeed"]
            if "user_name" in self.shared["system_info"]:
                self.shared["system_info"]["user_name_orig"] = self.shared["system_info"]["user_name"]
            if "user_elo" in self.shared["system_info"]:
                WebDisplay.user_elo_sav = self.shared["system_info"]["user_elo"]
            if "engine_match_remote_engine_name" in message.info or rspeed_changed:
                # the retro speed is part of the engine name in the headers
                _build_headers()
                _send_headers()

        elif isinstance(message, Message.ENGINE_STARTUP):
            for index in range(0, len(message.installed_engines)):
                eng = message.installed_engines[index]
                if eng["file"] == message.file:
                    self.shared["system_info"]["engine_elo"] = eng["elo"]
                    #  @todo check if eng["name"] should be set here also
                    #  probably  not needed as its set in SYSTEM_INFO on startup
                    break
            _build_headers()
            _send_headers()

        elif isinstance(message, Message.ENGINE_READY):
            self._create_system_info()
            self.shared["system_info"]["engine_ready_revision"] += 1
            WebDisplay.engine_name = message.engine_name
            self.shared["system_info"]["old_engine"] = self.shared["system_info"]["engine_name"] = message.engine_name
            WebDisplay.engine_elo_sav = self.shared["system_info"]["engine_elo"] = message.eng["elo"]
            self.shared["system_info"]["has_levels"] = message.has_levels
            self.shared["system_info"]["is_mame"] = message.is_mame
            self.shared["system_info"]["mame_capabilities"] = dict(message.mame_capabilities)
            if not message.has_levels:
                self.shared["game_info"].pop("level_text", None)
                self.shared["game_info"].pop("level_name", None)
                WebDisplay.level_text_sav = ""
                WebDisplay.level_name_sav = ""
            _build_headers()
            _send_headers()
            # Push the new engine name to connected web clients so the overlay
            # tile subtitle stays current without requiring a page refresh.
            EventHandler.write_to_clients(
                {
                    "event": "SystemInfo",
                    "msg": {
                        **_current_engine_metadata(self.shared),
                        "is_mame": message.is_mame,
                        "mame_capabilities": dict(message.mame_capabilities),
                    },
                }
            )

        elif isinstance(message, Message.STARTUP_INFO):
            self.shared["game_info"] = message.info.copy()
            startup_game = self.shared["game_info"].pop("game", None)
            # Mirror interaction_mode and play_mode into system_info so the
            # web client can determine diagram interactivity on page load.
            self._create_system_info()
            _im = message.info.get("interaction_mode")
            _pm = message.info.get("play_mode")
            if _im is not None:
                self.shared["system_info"]["interaction_mode"] = _im.name.lower()
            if _pm is not None:
                self.shared["system_info"]["play_mode"] = "user_white" if _pm == PlayMode.USER_WHITE else "user_black"
            # change book_index to book_text
            books = message.info["books"]
            book_index = message.info["book_index"]
            if books and book_index is not None and 0 <= book_index < len(books):
                self.shared["game_info"]["book_text"] = books[book_index]["text"]
            else:
                self.shared["game_info"]["book_text"] = ""
            self.shared["game_info"].pop("book_index", None)  # safer to pop not del, but never used
            # Mirror plain-string labels into system_info for get_system_info.
            # game_info["book_text"] is a DGT Text object; extract readable text.
            _raw_book = self.shared["game_info"].get("book_text")
            self.shared["system_info"]["book_name"] = self._text_to_label(_raw_book) or "Off"
            # Derive time label from tc_init (TimeMode enums are not JSON-safe).
            _tc_init = message.info.get("tc_init")
            if _tc_init:
                _tc_label = self._tc_to_label(_tc_init)
                if _tc_label:
                    self.shared["system_info"]["time_label"] = _tc_label
                self.shared["system_info"]["time_control"] = _web_time_control_settings(_tc_init)

            # remove if no level_text or level_name exist, else set old/original value from start
            if self.shared["game_info"].get("level_text") is None:
                self.shared["game_info"].pop("level_text", None)
                WebDisplay.level_text_sav = ""
            else:
                WebDisplay.level_text_sav = self.shared["game_info"]["level_text"]
            if self.shared["game_info"].get("level_name") is None:
                self.shared["game_info"].pop("level_name", None)
                WebDisplay.level_name_sav = ""
            else:
                WebDisplay.level_name_sav = self.shared["game_info"]["level_name"]

            if startup_game is not None:
                result = {
                    "pgn": _transfer(startup_game),
                    "fen": _oldstyle_fen(startup_game) if startup_game.move_stack else startup_game.fen(),
                    "event": "Game",
                    "move": "0000",
                    "play": "newgame",
                    "mistakes": [],
                }
                _attach_variant_info(result)
                self.shared["last_dgt_move_msg"] = result
                EventHandler.write_to_clients(result)

            # The browser may connect before engine startup finishes (especially
            # with MAME). Publish board authority and modes together so it can
            # enable live moves without a reload or an engine-menu round trip.
            EventHandler.write_to_clients(
                {"event": "SystemInfo", "msg": dict(self.shared["system_info"])}
            )

        elif isinstance(message, Message.OPENING_BOOK):
            self._create_game_info()
            self.shared["game_info"]["book_text"] = message.book_text
            # Mirror plain-string book label into system_info and push live
            # update so the overlay tile subtitle reflects the new selection.
            self._create_system_info()
            _book_name = self._text_to_label(message.book_text) or "Off"
            self.shared["system_info"]["book_name"] = _book_name
            EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"book_name": _book_name}})

        elif isinstance(message, Message.INTERACTION_MODE):
            self._create_game_info()
            self.shared["game_info"]["interaction_mode"] = message.mode
            _set_normal_pgn()
            # Keep system_info in sync and push live update so connected
            # clients can immediately re-evaluate diagram interactivity.
            self._create_system_info()
            _im_str = message.mode.name.lower()
            self.shared["system_info"]["interaction_mode"] = _im_str
            EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"interaction_mode": _im_str}})
            if _web_mode_has_single_engine_pv(self.shared):
                limited_analysis = _limit_cached_engine_analysis_to_one_line(self.shared)
                if limited_analysis is not None:
                    EventHandler.write_to_clients({"event": "Analysis", "analysis": limited_analysis})

            if self.shared["game_info"]["interaction_mode"] == Mode.REMOTE:
                if self.shared["system_info"]["engine_name"] != "" and self.shared["system_info"]["old_engine"] == "":
                    self.shared["system_info"]["old_engine"] = self.shared["system_info"]["engine_name"]
                self.shared["system_info"]["engine_name"] = "Remote Player"

                if self.shared["system_info"]["engine_elo"] != "" and WebDisplay.engine_elo_sav == "":
                    WebDisplay.engine_elo_sav = self.shared["system_info"]["engine_elo"]
                self.shared["system_info"]["engine_elo"] = "?"

                if "level_text" in self.shared["game_info"]:
                    if self.shared["game_info"]["level_text"] != "" and WebDisplay.level_text_sav == "":
                        WebDisplay.level_text_sav = self.shared["game_info"]["level_text"]
                    del self.shared["game_info"]["level_text"]

                if "level_name" in self.shared["game_info"]:
                    if self.shared["game_info"]["level_name"] != "" and WebDisplay.level_name_sav == "":
                        WebDisplay.level_name_sav = self.shared["game_info"]["level_name"]
                    del self.shared["game_info"]["level_name"]

            elif self.shared["game_info"]["interaction_mode"] == Mode.OBSERVE:
                if self.shared["system_info"]["engine_name"] != "" and self.shared["system_info"]["old_engine"] == "":
                    self.shared["system_info"]["old_engine"] = self.shared["system_info"]["engine_name"]
                self.shared["system_info"]["engine_name"] = "Player B"

                if self.shared["system_info"]["user_name"] != "" and self.shared["system_info"]["user_name_orig"] == "":
                    self.shared["system_info"]["user_name_orig"] = self.shared["system_info"]["user_name"]
                self.shared["system_info"]["user_name"] = "Player A"

                if self.shared["system_info"]["engine_elo"] != "" and WebDisplay.engine_elo_sav == "":
                    WebDisplay.engine_elo_sav = self.shared["system_info"]["engine_elo"]
                self.shared["system_info"]["engine_elo"] = "?"

                if self.shared["system_info"]["user_elo"] != "" and WebDisplay.user_elo_sav == "":
                    WebDisplay.user_elo_sav = self.shared["system_info"]["user_elo"]
                self.shared["system_info"]["user_elo"] = "?"

                if "level_text" in self.shared["game_info"]:
                    if self.shared["game_info"]["level_text"] != "" and WebDisplay.level_text_sav == "":
                        WebDisplay.level_text_sav = self.shared["game_info"]["level_text"]
                    del self.shared["game_info"]["level_text"]

                if "level_name" in self.shared["game_info"]:
                    if self.shared["game_info"]["level_name"] != "" and WebDisplay.level_name_sav == "":
                        WebDisplay.level_name_sav = self.shared["game_info"]["level_name"]
                    del self.shared["game_info"]["level_name"]

            _build_headers()
            _send_headers()

        elif isinstance(message, Message.PLAY_MODE):
            # issue 55 - dont reset headers when switching sides in PGN engine replay
            if "PGN Replay" not in WebDisplay.engine_name:
                self._create_game_info()
                self.shared["game_info"]["play_mode"] = message.play_mode
                # PLAY_MODE fires in set_wait_state() before START_NEW_GAME when the
                # user's colour changes at the start of a new game.  At that point
                # result_sav still holds the previous game's result ("0-1" etc.).
                # Clearing it here prevents _build_headers() from embedding the stale
                # result in the Header event that is sent to web clients.
                # START_NEW_GAME (which arrives next) clears it anyway; we just beat it.
                WebDisplay.result_sav = ""
                _build_headers()
                _send_headers()
            # Keep system_info in sync and push live update.
            self._create_system_info()
            _pm_str = "user_white" if message.play_mode == PlayMode.USER_WHITE else "user_black"
            self.shared["system_info"]["play_mode"] = _pm_str
            EventHandler.write_to_clients({"event": "SystemInfo", "msg": {"play_mode": _pm_str}})

        elif isinstance(message, Message.TIME_CONTROL):
            self._create_game_info()
            self.shared["game_info"]["time_text"] = message.time_text
            self.shared["game_info"]["tc_init"] = message.tc_init
            # Publish display text plus an enum-free picker selection. The raw
            # tc_init contains TimeMode values and is not JSON-safe.
            _time_label = self._tc_to_label(message.tc_init)
            if _time_label:
                self._create_system_info()
                self.shared["system_info"]["time_label"] = _time_label
                _time_control = _web_time_control_settings(message.tc_init)
                self.shared["system_info"]["time_control"] = _time_control
                EventHandler.write_to_clients(
                    {
                        "event": "SystemInfo",
                        "msg": {"time_label": _time_label, "time_control": _time_control},
                    }
                )
            # Immediately push new clock times to web clients.
            # The normal dispatch chain (CLOCK_SET → CLOCK_START) can be silently
            # dropped when clock_connected["web"] is not yet set, or can be
            # queued behind a running maxtimer that never re-shows time when
            # side_running==NONE.  This guarantees the overlay change is visible.
            try:
                tc_init = message.tc_init
                _tc = TimeControl(**{k: v for k, v in tc_init.items() if k != "internal_time"})
                _tl, _tr = _tc.get_internal_time()
                if _tl < 3600 * 10 and _tr < 3600 * 10:
                    _l = hms_time(_tl)
                    _r = hms_time(_tr)
                    if ModeInfo.get_clock_side() == "left":
                        _tl_str = "{}:{:02d}.{:02d}".format(_l[0], _l[1], _l[2])
                        _tr_str = "{}:{:02d}.{:02d}".format(_r[0], _r[1], _r[2])
                    else:
                        _tr_str = "{}:{:02d}.{:02d}".format(_l[0], _l[1], _l[2])
                        _tl_str = "{}:{:02d}.{:02d}".format(_r[0], _r[1], _r[2])
                    _text = (
                        f'<span class="ctime-l">{_tl_str}</span>'
                        f'<i class="fa fa-sort"></i>'
                        f'<span class="ctime-r">{_tr_str}</span>'
                    )
                    EventHandler.write_to_clients(_clock_event(self.shared, _text, running=False))
            except Exception:
                pass  # non-fatal; normal dispatch chain remains the fallback

        elif isinstance(message, Message.LEVEL):
            self._create_game_info()
            # Recovery may send no display text. A level-less engine may also
            # report its default level after ENGINE_READY has already arrived.
            no_level = (
                message.level_name == ""
                and self.shared.get("system_info", {}).get("has_levels") is False
            )
            level_text = None if no_level else message.level_text
            if level_text is None:
                self.shared["game_info"].pop("level_text", None)
            else:
                self.shared["game_info"]["level_text"] = level_text
            if no_level:
                self.shared["game_info"].pop("level_name", None)
            else:
                self.shared["game_info"]["level_name"] = message.level_name
            # A pending snapshot (from startup, or while REMOTE/OBSERVE hide the level) is
            # restored on the next mode change; keep it current so an older level cannot come back.
            if WebDisplay.level_text_sav != "":
                WebDisplay.level_text_sav = level_text if level_text is not None else ""
            if WebDisplay.level_name_sav != "":
                WebDisplay.level_name_sav = message.level_name
            _build_headers()
            _send_headers()

        elif isinstance(message, Message.PICOWATCHER):
            self.shared["tutor_watch_watcher"] = bool(message.picowatcher)
            self.shared["tutor_watch_active"] = bool(
                self.shared.get("tutor_watch_watcher") or self.shared.get("tutor_watch_coach")
            )
            settings = _tutor_settings_from_shared(self.shared)
            EventHandler.write_to_clients(
                {"event": "TutorWatch", "active": settings["tutor_active"], "settings": settings}
            )

        elif isinstance(message, Message.PICOCOACH):
            _store_tutor_coach(self.shared, message.picocoach)
            if _coach_setting(message.picocoach) != "brain" and self.shared.pop("brain_hint", None) is not None:
                EventHandler.write_to_clients({"event": "BrainHint", "squares": []})
            settings = _tutor_settings_from_shared(self.shared)
            EventHandler.write_to_clients(
                {"event": "TutorWatch", "active": settings["tutor_active"], "settings": settings}
            )

        elif isinstance(message, Message.PICOEXPLORER):
            self.shared["tutor_explorer"] = bool(message.picoexplorer)
            EventHandler.write_to_clients(
                {"event": "TutorSettings", "settings": _tutor_settings_from_shared(self.shared)}
            )

        elif isinstance(message, Message.PICOCOMMENT):
            value = message.picocomment
            if isinstance(value, str) and value.startswith("comment-factor:"):
                self.shared["tutor_prob"] = _bounded_tutor_prob(value.split(":", 1)[1])
            elif value != "ok" and value != "comment-factor":
                _store_tutor_comment(self.shared, value)
            EventHandler.write_to_clients(
                {"event": "TutorSettings", "settings": _tutor_settings_from_shared(self.shared)}
            )

        elif isinstance(message, Message.WEB_ANALYSIS):
            analysis_payload = _apply_web_analysis_state(
                self.shared,
                message.analysis,
                reset_engine_analysis_state=self._reset_analysis_state,
            )
            EventHandler.write_to_clients({"event": "Analysis", "analysis": analysis_payload})

        elif isinstance(message, Message.NEW_PV):
            self.analysis_state["pv"] = message.pv
            _maybe_send_analysis()

        elif isinstance(message, Message.NEW_SCORE):
            self.analysis_state["score"] = message.score
            self.analysis_state["mate"] = message.mate
            _maybe_send_analysis()

        elif isinstance(message, Message.NEW_DEPTH):
            self.analysis_state["depth"] = message.depth
            _maybe_send_analysis()

        elif isinstance(message, Message.DGT_SERIAL_NR):
            # Serial number confirms the physical board is present on the bus.
            # Turn the footer dot green regardless of whether a clock is attached.
            if message.number:
                EventHandler.write_to_clients(_eboard_status_event(self.shared, "connected"))

        elif isinstance(message, Message.DGT_NO_EBOARD_ERROR):
            # Keep both current and reconnecting browsers in sync with the
            # physical-board state while the board connection is unavailable.
            # The spinner can arrive twice per second, so publish only the
            # connection-state transition.
            if (ModeInfo.get_eboard_type() == EBoardType.DGT
                    and self.shared.get("eboard_status", {}).get("eboard") != "disconnected"):
                EventHandler.write_to_clients(_eboard_status_event(self.shared, "disconnected"))

        elif isinstance(message, Message.EBOARD_CONNECTION):
            status = "connected" if message.connected else "disconnected"
            if self.shared.get("eboard_status", {}).get("eboard") != status:
                EventHandler.write_to_clients(_eboard_status_event(self.shared, status))

        elif isinstance(message, Message.DGT_NO_CLOCK_ERROR):
            EventHandler.write_to_clients(_eboard_status_event(self.shared, "error"))

        elif isinstance(message, Message.DGT_CLOCK_VERSION):
            if message.dev == "ser":
                attached = "serial"
            elif message.dev == "i2c":
                attached = "i2c-pi"
            else:
                attached = "server"
            board_type = ModeInfo.get_eboard_type()
            if attached != "server" and board_type == EBoardType.DGT:
                status = "connected"
            elif board_type == EBoardType.NOEBOARD:
                status = "noeboard"
            else:
                status = self.shared.get("eboard_status", {}).get("eboard", "disconnected")
            result = _eboard_status_event(
                self.shared,
                status,
                "Ok clock " + attached,
            )
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.COMPUTER_MOVE):
            # @todo issue 54 misuse this as USER_MOVE until we have such a message
            if not message.is_user_move:
                game_copy = message.game.copy()
                game_copy.push(message.move)
                if ModeInfo.get_pgn_mode():
                    pgn_str = _transfer(game_copy, self.shared["headers"])
                else:
                    pgn_str = _transfer(game_copy)
                fen = _oldstyle_fen(game_copy)
                mov = message.move.uci()
                result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "computer"}
                _attach_mistakes(result)
                _attach_variant_info(result, game_copy)
                self.shared["pending_computer_move"] = result  # not sent => keep it for COMPUTER_MOVE_DONE
                has_board = bool(self.shared.get("system_info", {}).get("has_board", True))
                self._set_pending_engine_move(has_board)

        elif isinstance(message, Message.COMPUTER_MOVE_DONE):
            WebDisplay.result_sav = ""
            result = self.shared.pop("pending_computer_move", None)
            self._set_pending_engine_move(False)
            # If START_NEW_GAME already ran it cleared pending_computer_move, so result is None –
            # skip this stale engine move so the new game's clean PGN isn't overwritten.
            if result is not None:
                # Re-stamp variant info: for 3check, process_fen has already pushed
                # the engine move onto the ThreeCheck board and updated checks_remaining,
                # so this overwrites the stale value captured at COMPUTER_MOVE time.
                _attach_variant_info(result)
                self.shared["last_dgt_move_msg"] = result
                EventHandler.write_to_clients(result)
            if self.shared.pop("brain_hint", None) is not None:
                EventHandler.write_to_clients({"event": "BrainHint", "squares": []})

        elif isinstance(message, Message.DGT_FEN):
            # Update dgt_fen for board scan functionality
            self.shared["dgt_fen"] = message.fen.split(" ")[0]
            self.shared["dgt_fen_raw"] = bool(message.raw)

        elif isinstance(message, Message.USER_MOVE_DONE):
            WebDisplay.result_sav = ""
            pgn_str = _transfer(message.game, self.shared["headers"])  # dont remake headers every move
            fen = _oldstyle_fen(message.game)
            mov = message.move.uci()
            result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "user"}
            _attach_mistakes(result)
            _attach_variant_info(result, message.game)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)
            if self.shared.pop("brain_hint", None) is not None:
                EventHandler.write_to_clients({"event": "BrainHint", "squares": []})

        elif isinstance(message, Message.REVIEW_MOVE_DONE):
            pgn_str = _transfer(message.game, self.shared["headers"])  # dont remake headers every move
            fen = _oldstyle_fen(message.game)
            mov = message.move.uci()
            result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "review"}
            _attach_mistakes(result)
            _attach_variant_info(result, message.game)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.ALTERNATIVE_MOVE):
            self._set_pending_engine_move(False)
            pgn_str = _transfer(message.game, self.shared["headers"])  # dont remake headers every move
            fen = _oldstyle_fen(message.game)
            mov = peek_uci(message.game)
            result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "reload"}
            _attach_mistakes(result)
            _attach_variant_info(result, message.game)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.SWITCH_SIDES):
            self._set_pending_engine_move(False)
            pgn_str = _transfer(message.game)
            fen = _oldstyle_fen(message.game)
            mov = message.move.uci()
            result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "reload"}
            _attach_mistakes(result)
            _attach_variant_info(result, message.game)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.TAKE_BACK):
            self._set_pending_engine_move(False)
            # A takeback invalidates any announced engine continuation.  If it
            # remains cached and is also legal in a replacement line,
            # GAME_ENDS can append that stale move to the final PGN.
            self.shared.pop("pending_computer_move", None)
            # A takeback from a terminal position reopens the game.  Clear the
            # cached result before rebuilding the PGN, otherwise
            # _build_game_header() reattaches the old 1-0/0-1 result.
            WebDisplay.result_sav = ""
            pgn_str = _transfer(message.game)
            fen = _oldstyle_fen(message.game)
            mov = peek_uci(message.game)
            result = {"pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov, "play": "reload"}
            _attach_mistakes(result)
            _attach_variant_info(result, message.game)
            self.shared["last_dgt_move_msg"] = result
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.PROMOTION_DIALOG):
            result = {"event": "PromotionDlg", "move": message.move}
            EventHandler.write_to_clients(result)

        elif isinstance(message, Message.TUTOR_MOVE_REVEAL):
            min_secs = self.shared.get("system_info", {}).get("brain_reveal_min_secs", 3)
            EventHandler.write_to_clients({"event": "TutorMove", "move": message.move.uci(), "min_secs": min_secs})

        elif isinstance(message, Message.PICOTUTOR_MSG):
            piece_map = {
                "BRAIN_PAWN": chess.PAWN,
                "BRAIN_KNIGHT": chess.KNIGHT,
                "BRAIN_BISHOP": chess.BISHOP,
                "BRAIN_ROOK": chess.ROOK,
                "BRAIN_QUEEN": chess.QUEEN,
                "BRAIN_KING": chess.KING,
            }
            piece_type = next((value for key, value in piece_map.items() if key in message.eval_str), None)
            if piece_type is not None:
                squares = []
                fen = (self.shared.get("last_dgt_move_msg") or {}).get("fen", "")
                if fen:
                    try:
                        board = chess.Board(fen)
                        squares = [chess.square_name(sq) for sq in board.pieces(piece_type, board.turn)]
                    except ValueError:
                        squares = []
                self.shared["brain_hint"] = {"squares": squares}
                EventHandler.write_to_clients({"event": "BrainHint", "squares": squares})
            elif any(token in message.eval_str for token in ("BRAIN_WRONG", "BRAIN_NOPIECE", "HAND_")):
                if self.shared.pop("brain_hint", None) is not None:
                    EventHandler.write_to_clients({"event": "BrainHint", "squares": []})

        elif isinstance(message, Message.GAME_ENDS):
            self._set_game_started(False, force=True)
            if message.result == GameResult.DRAW:
                WebDisplay.result_sav = "1/2-1/2"
            elif message.result in (GameResult.WIN_WHITE, GameResult.WIN_BLACK):
                WebDisplay.result_sav = "1-0" if message.result == GameResult.WIN_WHITE else "0-1"
            elif message.result == GameResult.THREE_CHECK_WHITE:
                WebDisplay.result_sav = "1-0"
            elif message.result == GameResult.THREE_CHECK_BLACK:
                WebDisplay.result_sav = "0-1"
            elif message.result == GameResult.KOTH_WHITE:
                WebDisplay.result_sav = "1-0"
            elif message.result == GameResult.KOTH_BLACK:
                WebDisplay.result_sav = "0-1"
            elif message.result == GameResult.ATOMIC_WHITE:
                WebDisplay.result_sav = "1-0"
            elif message.result == GameResult.ATOMIC_BLACK:
                WebDisplay.result_sav = "0-1"
            elif message.result == GameResult.RK_WHITE:
                WebDisplay.result_sav = "1-0"
            elif message.result == GameResult.RK_BLACK:
                WebDisplay.result_sav = "0-1"
            elif message.result == GameResult.ANTICHESS_WHITE:
                WebDisplay.result_sav = "1-0"
            elif message.result == GameResult.ANTICHESS_BLACK:
                WebDisplay.result_sav = "0-1"
            elif message.result == GameResult.OUT_OF_TIME or message.result == GameResult.MATE:
                # last moved won - same as in DgtDisplay
                if message.game.turn == chess.WHITE:
                    WebDisplay.result_sav = "0-1"
                else:
                    WebDisplay.result_sav = "1-0"
            else:
                WebDisplay.result_sav = ""
            if WebDisplay.result_sav:
                # in future cleanups everything should be in headers only
                # and its most logical that WebDisplay updates the shared header
                # now for issue #111 make sure also header has end game result
                self.shared["headers"]["Result"] = WebDisplay.result_sav
            # Rebuild PGN with result and push to all clients so the move list
            # immediately shows "1-0", "0-1" or "1/2-1/2" appended.
            # If an engine move was announced but not yet confirmed on the board,
            # include it in the final PGN so the move list is complete.
            game_for_end = message.game
            pending = self.shared.get("pending_computer_move")
            if pending and "move" in pending:
                game_for_end = game_with_legal_pending_move(
                    message.game,
                    pending["move"],
                    self.shared.get("variant", "chess"),
                )
            pgn_str = _transfer(game_for_end)
            fen = _oldstyle_fen(game_for_end)
            mov = peek_uci(game_for_end)
            dgttranslate = self.shared.get("dgttranslate")
            result_text = _text_to_label(dgttranslate.text(message.result.value)) if dgttranslate else ""
            if not result_text:
                result_text = {
                    GameResult.MATE: "Checkmate",
                    GameResult.STALEMATE: "Stalemate",
                }.get(message.result, message.result.name.replace("_", " ").title())
            end_msg = {
                "pgn": pgn_str, "fen": fen, "event": "Fen", "move": mov,
                "play": "reload", "game_result": True, "clock_text": result_text,
            }
            _attach_mistakes(end_msg)
            _attach_variant_info(end_msg, game_for_end)
            self.shared["last_dgt_move_msg"] = end_msg
            EventHandler.write_to_clients(end_msg)
            # Announce the result only as a live event. Reconnecting clients
            # receive last_dgt_move_msg, but must not repeat an old result.
            EventHandler.write_to_clients(
                {"event": "GameEnd", "result": WebDisplay.result_sav, "clock_text": result_text}
            )

    async def message_consumer(self):
        """Message task consumer for WebDisplay messages"""
        logger.debug("WebDisplay msg_queue ready")
        try:
            while True:
                message = await self.msg_queue.get()
                if (
                    not isinstance(message, Message.DGT_SERIAL_NR)
                    and not isinstance(message, Message.DGT_CLOCK_TIME)
                    and not isinstance(message, Message.CLOCK_TIME)
                    and not isinstance(message, Message.NEW_DEPTH)
                    and not isinstance(message, Message.NEW_SCORE)
                    and not isinstance(message, Message.NEW_PV)
                    and not isinstance(message, Message.WEB_ANALYSIS)
                ):
                    logger.debug("received message from msg_queue: %s", message)
                # issue #45 just process one message at a time - dont spawn task
                # asyncio.create_task(self.task(message))
                try:
                    await self.task(message)
                    if "event_api" in self.shared:
                        self.shared["event_api"].publish(message, self.shared.get("picotutor"))
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("WebDisplay: unhandled exception processing %s", message)
                self.msg_queue.task_done()
                # balancing message queues; a backlog only yields, so bursts do not lag 50 ms per message
                await asyncio.sleep(0.05 if self.msg_queue.empty() else 0)
        except asyncio.CancelledError:
            logger.debug("WebDisplay msg_queue cancelled")
