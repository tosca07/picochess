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

try:
    import enum
except ImportError:
    import enum34 as enum  # type: ignore

import logging

logger = logging.getLogger(__name__)


class MyEnum(enum.Enum):
    """Prevent __init__ problem Class."""

    def __init__(self, *args):
        pass


@enum.unique
class Top(MyEnum):
    """Top Class."""

    MODE = "B00_top_mode_menu"  # Mode Menu
    POSITION = "B00_top_position_menu"  # Setup position menu
    TIME = "B00_top_time_menu"  # Time controls menu
    BOOK = "B00_top_book_menu"  # Book menu
    ENGINE = "B00_top_engine_menu"  # Engine menu
    SYSTEM = "B00_top_system_menu"  # Settings menu
    PICOTUTOR = "B00_top_picotutor_menu"  # PicoTutor menu v3
    GAME = "B00_top_game_menu"  # Game menu v3

    @classmethod
    def items(cls):
        return [
            Top.MODE,
            Top.POSITION,
            Top.TIME,
            Top.BOOK,
            Top.ENGINE,
            Top.SYSTEM,
            Top.PICOTUTOR,
            Top.GAME,
        ]


class TopLoop(object):
    """TopLoop Class."""

    def __init__(self):
        super(TopLoop, self).__init__()

    @staticmethod
    def next(item: Top):
        """Get next item."""
        return next_item(Top.items(), item, "errMenuNext")

    @staticmethod
    def prev(item: Top):
        """Get previous item."""
        return prev_item(Top.items(), item, "errMenuPrev")


@enum.unique
class Game(MyEnum):
    """Game Class."""

    NEW = "B00_game_new_menu"
    TAKEBACK = "B00_game_takeback_menu"
    END = "B00_game_end_menu"
    SAVE = "B00_game_save_menu"
    READ = "B00_game_read_menu"
    ALTMOVE = "B00_game_altmove_menu"
    CONTLAST = "B00_game_contlast_menu"

    @classmethod
    def items(cls):
        return [
            Game.NEW,
            Game.TAKEBACK,
            Game.END,
            Game.SAVE,
            Game.READ,
            Game.ALTMOVE,
            Game.CONTLAST,
        ]


class GameLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(GameLoop, self).__init__()

    @staticmethod
    def next(item: Game):
        """Get next item."""
        return next_item(Game.items(), item, "errGameNext")

    @staticmethod
    def prev(item: Game):
        """Get previous item."""
        return prev_item(Game.items(), item, "errGamePrev")


@enum.unique
class GameEnd(MyEnum):
    """GameSave Class."""

    WHITE_WINS = "B00_game_end_white_wins"
    BLACK_WINS = "B00_game_end_black_wins"
    DRAW = "B00_game_end_draw"

    @classmethod
    def items(cls):
        return [GameEnd.WHITE_WINS, GameEnd.BLACK_WINS, GameEnd.DRAW]


class GameEndLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(GameEndLoop, self).__init__()

    @staticmethod
    def next(item: GameEnd):
        """Get next item."""
        return next_item(GameEnd.items(), item, "errGameEndNext")

    @staticmethod
    def prev(item: GameEnd):
        """Get previous item."""
        return prev_item(GameEnd.items(), item, "errGameEndPrev")


@enum.unique
class GameSave(MyEnum):
    """GameSave Class."""

    GAME1 = "B00_game_save_game1"
    GAME2 = "B00_game_save_game2"
    GAME3 = "B00_game_save_game3"

    @classmethod
    def items(cls):
        return [GameSave.GAME1, GameSave.GAME2, GameSave.GAME3]


class GameSaveLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(GameSaveLoop, self).__init__()

    @staticmethod
    def next(item: GameSave):
        """Get next item."""
        return next_item(GameSave.items(), item, "errGameSaveNext")

    @staticmethod
    def prev(item: GameSave):
        """Get previous item."""
        return prev_item(GameSave.items(), item, "errGameSavePrev")


@enum.unique
class GameRead(MyEnum):
    """GameRead Class."""

    GAMELAST = "B00_game_read_gamelast"
    GAMEREPLAY = "B00_game_read_gamereplay"
    GAME1 = "B00_game_read_game1"
    GAME2 = "B00_game_read_game2"
    GAME3 = "B00_game_read_game3"

    @classmethod
    def items(cls):
        return [GameRead.GAMELAST, GameRead.GAMEREPLAY, GameRead.GAME1, GameRead.GAME2, GameRead.GAME3]


class GameReadLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(GameReadLoop, self).__init__()

    @staticmethod
    def next(item: GameRead):
        """Get next item."""
        return next_item(GameRead.items(), item, "errGameReadNext")

    @staticmethod
    def prev(item: GameRead):
        """Get previous item."""
        return prev_item(GameRead.items(), item, "errGameReadPrev")


@enum.unique
class PicoTutor(MyEnum):
    """PicoTutor Class."""

    WATCHER = "B00_picotutor_picowatcher_menu"
    COACH = "B00_picotutor_picocoach_menu"
    EXPLORER = "B00_picotutor_picoexplorer_menu"
    COMMENT = "B00_picotutor_picocomment_menu"
    COM_PROB = "B00_picotutor_picoprob_menu"

    @classmethod
    def items(cls):
        return [
            PicoTutor.WATCHER,
            PicoTutor.COACH,
            PicoTutor.EXPLORER,
            PicoTutor.COMMENT,
            PicoTutor.COM_PROB,
        ]


class PicoTutorLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(PicoTutorLoop, self).__init__()

    @staticmethod
    def next(item: PicoTutor):
        """Get next item."""
        return next_item(PicoTutor.items(), item, "errPicoTutorNext")

    @staticmethod
    def prev(item: PicoTutor):
        """Get previous item."""
        return prev_item(PicoTutor.items(), item, "errPicoTutorPrev")


@enum.unique
class PicoCoach(MyEnum):
    """PicoCoach Class."""

    COACH_ON = "B00_picocoach_on"
    COACH_LIFT = "B00_picocoach_lift"
    COACH_BRAIN = "B00_picocoach_brain"
    COACH_HAND = "B00_picocoach_hand"
    COACH_OFF = "B00_picocoach_off"

    @classmethod
    def items(cls):
        return [
            PicoCoach.COACH_ON,
            PicoCoach.COACH_LIFT,
            PicoCoach.COACH_BRAIN,
            PicoCoach.COACH_HAND,
            PicoCoach.COACH_OFF,
        ]

    @classmethod
    def from_str(cls, s):
        if s == "on":
            return PicoCoach.COACH_ON
        elif s == "off":
            return PicoCoach.COACH_OFF
        elif s == "lift":
            return PicoCoach.COACH_LIFT
        elif s == "brain":
            return PicoCoach.COACH_BRAIN
        elif s == "hand":
            return PicoCoach.COACH_HAND
        else:
            return PicoCoach.COACH_OFF


class PicoCoachLoop(object):
    def __init__(self):
        super(PicoCoachLoop, self).__init__()

    @staticmethod
    def next(item: PicoCoach):
        """Get next item."""
        return next_item(PicoCoach.items(), item, "errPicoCoachNext")

    @staticmethod
    def prev(item: PicoCoach):
        """Get previous item."""
        return prev_item(PicoCoach.items(), item, "errPicoCoachPrev")


@enum.unique
class PicoComment(MyEnum):
    """PicoTutor Class."""

    COM_OFF = "B00_picocomment_off"
    COM_ON_ENG = "B00_picocomment_on_eng"
    COM_ON_ALL = "B00_picocomment_on_all"

    @classmethod
    def items(cls):
        return [PicoComment.COM_OFF, PicoComment.COM_ON_ENG, PicoComment.COM_ON_ALL]

    @classmethod
    def from_str(cls, s):
        if s == "single":
            return PicoComment.COM_ON_ENG
        elif s == "all":
            return PicoComment.COM_ON_ALL
        else:
            return PicoComment.COM_OFF


class PicoCommentLoop(object):
    def __init__(self):
        super(PicoCommentLoop, self).__init__()

    @staticmethod
    def next(item: PicoComment):
        """Get next item."""
        return next_item(PicoComment.items(), item, "errPicoCommentNext")

    @staticmethod
    def prev(item: PicoComment):
        """Get previous item."""
        return prev_item(PicoComment.items(), item, "errPicoCommentPrev")


@enum.unique
class Mode(MyEnum):
    """Mode Class."""

    NORMAL = "B00_mode_normal_menu"
    TRAINING = "B00_mode_training_menu"
    BRAIN = "B00_mode_brain_menu"
    ANALYSIS = "B00_mode_analysis_menu"
    KIBITZ = "B00_mode_kibitz_menu"
    OBSERVE = "B00_mode_observe_menu"
    EXTERNAL = "B00_mode_external_menu"
    REMOTE = "B00_mode_remote_menu"
    ENGINE_MATCH = "B00_mode_engine_match_menu"
    PONDER = "B00_mode_ponder_menu"
    PGNREPLAY = "B00_mode_pgnreplay_menu"

    @classmethod
    def items(cls):
        return [
            Mode.NORMAL,
            Mode.TRAINING,
            Mode.BRAIN,
            Mode.ANALYSIS,
            Mode.KIBITZ,
            Mode.OBSERVE,
            Mode.REMOTE,
            Mode.EXTERNAL,
            Mode.ENGINE_MATCH,
            Mode.PONDER,
            Mode.PGNREPLAY,
        ]

    @classmethod
    def menu_items(cls):
        """Return modes exposed to users; ENGINE_MATCH is a configured REMOTE variant."""
        return [mode for mode in cls.items() if mode not in (Mode.ENGINE_MATCH, Mode.EXTERNAL)]


class ModeLoop(object):
    """ModeLoop Class."""

    def __init__(self):
        super(ModeLoop, self).__init__()

    @staticmethod
    def next(item: Mode):
        """Get next item."""
        return next_item(Mode.menu_items(), ModeLoop._menu_mode(item), "errModeNext")

    @staticmethod
    def prev(item: Mode):
        """Get previous item."""
        return prev_item(Mode.menu_items(), ModeLoop._menu_mode(item), "errModePrev")

    @staticmethod
    def _menu_mode(item: Mode):
        """ENGINE_MATCH is not in the menu cycle; step from its REMOTE position."""
        return Mode.REMOTE if item == Mode.ENGINE_MATCH else item


@enum.unique
class PlayMode(MyEnum):
    """PlayMode Class."""

    USER_WHITE = "B10_playmode_white_user"
    USER_BLACK = "B10_playmode_black_user"


class TimeMode(MyEnum):
    """TimeMode Class."""

    FIXED = "B00_timemode_fixed_menu"  # Fixed seconds per move
    BLITZ = "B00_timemode_blitz_menu"  # Fixed time per game
    FISCHER = "B00_timemode_fischer_menu"  # Fischer increment
    TOURN = "B00_timemode_tourn_menu"  # tournament
    DEPTH = "B00_timemode_depth_menu"  # search depth
    NODE = "B00_timemode_node_menu"  # search noodes

    @classmethod
    def items(cls):
        return [
            TimeMode.FIXED,
            TimeMode.BLITZ,
            TimeMode.FISCHER,
            TimeMode.TOURN,
            TimeMode.DEPTH,
            TimeMode.NODE,
        ]


class TimeModeLoop(object):
    """TimeModeLoop Class."""

    def __init__(self):
        super(TimeModeLoop, self).__init__()

    @staticmethod
    def next(item: TimeMode):
        """Get next item."""
        return next_item(TimeMode.items(), item, "errTiMoNext")

    @staticmethod
    def prev(item: TimeMode):
        """Get previous item."""
        return prev_item(TimeMode.items(), item, "errTiMoPrev")


class EngineTop(MyEnum):
    MODERN_ENGINE = "B00_engine_menu_modern"
    RETRO_ENGINE = "B00_engine_menu_retro"
    RETROSETTINGS = "B00_engine_menu_retrosettings"
    FAV_ENGINE = "B00_engine_menu_favorites"
    STARRED_ENGINE = "B00_engine_menu_starred"

    @classmethod
    def items(cls):
        return [
            EngineTop.MODERN_ENGINE,
            EngineTop.RETRO_ENGINE,
            EngineTop.RETROSETTINGS,
            EngineTop.FAV_ENGINE,
            EngineTop.STARRED_ENGINE,
        ]


class EngineTopLoop(object):
    def __init__(self):
        super(EngineTopLoop, self).__init__()

    @staticmethod
    def next(item: EngineTop):
        """Get next item."""
        return next_item(EngineTop.items(), item, "errEngTopNext")

    @staticmethod
    def prev(item: EngineTop):
        """Get previous item."""
        return prev_item(EngineTop.items(), item, "errEngTopPrev")


class EngineRetroSettings(MyEnum):
    RETROWINDOW = "B00_engine_menu_retrowindow"
    RETROVIEW = "B00_engine_menu_retroview"
    RETROSPEED = "B00_engine_menu_retrospeed"
    RETROSOUND = "B00_engine_menu_retrosound"
    RETRODISPLAY = "B00_engine_menu_retrodisplay"
    RETROINFO = "B00_engine_menu_retroinfo"

    @classmethod
    def items(cls):
        return [
            EngineRetroSettings.RETROWINDOW,
            EngineRetroSettings.RETROVIEW,
            EngineRetroSettings.RETROSPEED,
            EngineRetroSettings.RETROSOUND,
            EngineRetroSettings.RETRODISPLAY,
            EngineRetroSettings.RETROINFO,
        ]


class EngineRetroSettingsLoop(object):
    def __init__(self):
        super(EngineRetroSettingsLoop, self).__init__()

    @staticmethod
    def next(item: EngineRetroSettings):
        return next_item(EngineRetroSettings.items(), item, "errEngineRetroSettingsNext")

    @staticmethod
    def prev(item: EngineRetroSettings):
        return prev_item(EngineRetroSettings.items(), item, "errEngineRetroSettingsPrev")


class System(MyEnum):
    """System Class."""

    POWER = "B00_system_power_menu"
    INFO = "B00_system_info_menu"
    SOUND = "B00_system_sound_menu"
    LANGUAGE = "B00_system_language_menu"
    LOGFILE = "B00_system_logfile_menu"
    VOICE = "B00_system_voice_menu"
    DISPLAY = "B00_system_display_menu"
    EBOARD = "B00_system_eboard_menu"
    WIFI = "B00_system_wifi_menu"
    BLUETOOTH = "B00_system_bluetooth_menu"
    THEME = "B00_system_theme_menu"

    @classmethod
    def items(cls):
        # Menu checklist: add enum entry above, include it here, then wire
        # MenuState + translations + main_left/right/up/down in dgt/menu.py.
        return [
            System.POWER,
            System.INFO,
            System.SOUND,
            System.LANGUAGE,
            System.LOGFILE,
            System.VOICE,
            System.DISPLAY,
            System.EBOARD,
            System.WIFI,
            System.BLUETOOTH,
            System.THEME,
        ]


class Wifi(MyEnum):
    CONNECT_HOTSPOT = "B00_wifi_hotspot_menu"

    @classmethod
    def items(cls):
        return [Wifi.CONNECT_HOTSPOT]


class WifiLoop(object):
    def __init__(self):
        super(WifiLoop, self).__init__()

    @staticmethod
    def next(item: Wifi):
        return next_item(Wifi.items(), item, "errWifiNext")

    @staticmethod
    def prev(item: Wifi):
        return prev_item(Wifi.items(), item, "errWifiPrev")


class SystemLoop(object):
    """SystemLoop Class."""

    def __init__(self):
        super(SystemLoop, self).__init__()

    @staticmethod
    def next(item: System):
        """Get next item."""
        return next_item(System.items(), item, "errSystNext")

    @staticmethod
    def prev(item: System):
        """Get previous item."""
        return prev_item(System.items(), item, "errSystPrev")


class Bluetooth(MyEnum):
    PAIR_PHONE = "B00_bluetooth_pair_menu"
    FIX_BT = "B00_bluetooth_fix_menu"
    RECONNECT_DGT = "B00_bluetooth_reconnect_menu"

    @classmethod
    def items(cls):
        return [Bluetooth.PAIR_PHONE, Bluetooth.FIX_BT, Bluetooth.RECONNECT_DGT]


class BluetoothLoop(object):
    def __init__(self):
        super(BluetoothLoop, self).__init__()

    @staticmethod
    def next(item: Bluetooth):
        return next_item(Bluetooth.items(), item, "errBluetoothNext")

    @staticmethod
    def prev(item: Bluetooth):
        return prev_item(Bluetooth.items(), item, "errBluetoothPrev")


class Power(MyEnum):
    SHUT_DOWN = "B00_power_shut_down_menu"
    EXIT = "B00_power_exit_menu"
    RESTART = "B00_power_restart_menu"
    UPDATE = "B00_updt_picochess"
    UPDT_ENGINES = "B00_power_updt_engines"

    @classmethod
    def items(cls):
        # Engine packs are user-managed. Keep UPDT_ENGINES and its backend
        # handling available for custom builds, but do not advertise the
        # potentially destructive legacy updater in the clock menu.
        return [Power.SHUT_DOWN, Power.EXIT, Power.RESTART, Power.UPDATE]


class PowerLoop(object):
    def __init__(self):
        super(PowerLoop, self).__init__()

    @staticmethod
    def next(item: Power):
        return next_item(Power.items(), item, "errPowerNext")

    @staticmethod
    def prev(item: Power):
        return prev_item(Power.items(), item, "errPowerPrev")


class EBoard(MyEnum):
    CERTABO = "B00_eboard_certabo_menu"
    CHESSLINK = "B00_eboard_chesslink_menu"
    CHESSNUT = "B00_eboard_chessnut_menu"
    CITRINE = "B00_eboard_citrine_menu"
    DGT = "B00_eboard_dgt_menu"
    ICHESSONE = "B00_eboard_ichessone_menu"
    OSA = "B00_eboard_osa_menu"
    NOEBOARD = "B00_eboard_noeboard_menu"

    @classmethod
    def items(cls):
        return [
            EBoard.CERTABO,
            EBoard.CHESSLINK,
            EBoard.CHESSNUT,
            EBoard.DGT,
            EBoard.ICHESSONE,
            EBoard.CITRINE,
            EBoard.OSA,
            EBoard.NOEBOARD,
        ]


class EBoardLoop(object):
    def __init__(self):
        super(EBoardLoop, self).__init__()

    @staticmethod
    def next(item: EBoard):
        """Get next item."""
        return next_item(EBoard.items(), item, "errEboardNext")

    @staticmethod
    def prev(item: EBoard):
        """Get previous item."""
        return prev_item(EBoard.items(), item, "errEboardPrev")


class Theme(MyEnum):
    LIGHT = "B00_theme_light_menu"
    DARK = "B00_theme_dark_menu"
    TIME = "B00_theme_time_menu"
    AUTO = "B00_theme_auto_menu"

    @classmethod
    def items(cls):
        return [Theme.LIGHT, Theme.DARK, Theme.TIME, Theme.AUTO]


class ThemeLoop(object):
    def __init__(self):
        super(ThemeLoop, self).__init__()

    @staticmethod
    def next(item: Theme):
        """Get next item."""
        return next_item(Theme.items(), item, "errThemeNext")

    @staticmethod
    def prev(item: Theme):
        """Get previous item."""
        return prev_item(Theme.items(), item, "errThemePrev")


class Info(MyEnum):
    """Info Class."""

    VERSION = "B00_info_version_menu"
    UPDATED = "B00_info_updated_menu"
    GIT = "B00_info_git_menu"
    IPADR = "B00_info_ipadr_menu"
    BATTERY = "B00_info_battery_menu"

    @classmethod
    def items(cls):
        return [Info.VERSION, Info.UPDATED, Info.GIT, Info.IPADR, Info.BATTERY]


class InfoLoop(object):
    """InfoLoop Class."""

    def __init__(self):
        super(InfoLoop, self).__init__()

    @staticmethod
    def next(item: Info):
        """Get next item."""
        return next_item(Info.items(), item, "errInfoNext")

    @staticmethod
    def prev(item: Info):
        """Get previous item."""
        return prev_item(Info.items(), item, "errInfoPrev")


class Language(MyEnum):
    """Language Class."""

    EN = "B00_language_en_menu"
    DE = "B00_language_de_menu"
    NL = "B00_language_nl_menu"
    FR = "B00_language_fr_menu"
    ES = "B00_language_es_menu"
    IT = "B00_language_it_menu"

    @classmethod
    def items(cls):
        return [Language.EN, Language.DE, Language.NL, Language.FR, Language.ES, Language.IT]


class LanguageLoop(object):
    """LanguageLoop Class."""

    def __init__(self):
        super(LanguageLoop, self).__init__()

    @staticmethod
    def next(item: Language):
        """Get next item."""
        return next_item(Language.items(), item, "errLangNext")

    @staticmethod
    def prev(item: Language):
        """Get previous item."""
        return prev_item(Language.items(), item, "errLangPrev")


class Beep(MyEnum):
    """Beep Class."""

    OFF = "B00_beep_off_menu"
    SOME = "B00_beep_some_menu"
    ON = "B00_beep_on_menu"
    SAMPLE = "B00_beep_sample_menu"

    @classmethod
    def items(cls):
        return [Beep.OFF, Beep.SOME, Beep.ON, Beep.SAMPLE]


class BeepLoop(object):
    """BeepLoop Class."""

    def __init__(self):
        super(BeepLoop, self).__init__()

    @staticmethod
    def next(item: Beep):
        """Get next item."""
        return next_item(Beep.items(), item, "errBeepNext")

    @staticmethod
    def prev(item: Beep):
        """Get previous item."""
        return prev_item(Beep.items(), item, "errBeepPrev")


class Voice(MyEnum):
    """Voice Class."""

    SPEED = "B00_voice_speed_menu"
    USER = "B00_voice_user_menu"
    COMP = "B00_voice_comp_menu"
    VOLUME = "B00_voice_volume_menu"
    BEEPER = "B00_voice_beeper_menu"  # non-functional menu

    @classmethod
    def items(cls):
        return [Voice.SPEED, Voice.COMP, Voice.USER, Voice.VOLUME]


class VoiceLoop(object):
    """VoiceLoop Class."""

    def __init__(self):
        super(VoiceLoop, self).__init__()

    @staticmethod
    def next(item: Voice):
        """Get next item."""
        return next_item(Voice.items(), item, "errVoicNext")

    @staticmethod
    def prev(item: Voice):
        """Get previous item."""
        return prev_item(Voice.items(), item, "errVoicPrev")


@enum.unique
class Display(MyEnum):
    """Display Class."""

    CLOCKSIDE = "B00_display_clockside_menu"
    PONDER = "B00_display_ponder_menu"
    CONFIRM = "B00_display_confirm_menu"
    ENGINENAME = "B00_display_enginename_menu"
    CAPITAL = "B00_display_capital_menu"
    NOTATION = "B00_display_notation_menu"

    @classmethod
    def items(cls):
        return [
            Display.CLOCKSIDE,
            Display.PONDER,
            Display.CONFIRM,
            Display.ENGINENAME,
            Display.CAPITAL,
            Display.NOTATION,
        ]


class DisplayLoop(object):
    """DisplayLoop Class."""

    def __init__(self):
        super(DisplayLoop, self).__init__()

    @staticmethod
    def next(item: Display):
        """Get next item."""
        return next_item(Display.items(), item, "errDispNext")

    @staticmethod
    def prev(item: Display):
        """Get previous item."""
        return prev_item(Display.items(), item, "errDispPrev")


def flip_board_fen(fen: str) -> str:
    """
    Flip a board FEN (piece placement only) 180 degrees.

    This reverses each rank and reverses the order of ranks.
    For example: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
    becomes: "RNBKQBNR/PPPPPPPP/8/8/8/8/pppppppp/rnbkqbnr"

    Args:
        fen: Board FEN string (piece placement field only, no spaces)

    Returns:
        Flipped board FEN string
    """
    ranks = fen.split("/")
    flipped_ranks = [rank[::-1] for rank in reversed(ranks)]
    return "/".join(flipped_ranks)


@enum.unique
class GameResult(MyEnum):
    """Game end result."""

    MATE = "B00_gameresult_mate"
    STALEMATE = "B00_gameresult_stalemate"
    OUT_OF_TIME = "B00_gameresult_time"
    INSUFFICIENT_MATERIAL = "B00_gameresult_material"
    SEVENTYFIVE_MOVES = "B00_gameresult_moves"
    FIVEFOLD_REPETITION = "B00_gameresult_repetition"
    ABORT = "B00_gameresult_abort"
    WIN_WHITE = "B00_gameresult_white"
    WIN_BLACK = "B00_gameresult_black"
    DRAW = "B00_gameresult_draw"
    # 3check variant results
    THREE_CHECK_WHITE = "B00_gameresult_3check_white"  # White gave 3 checks
    THREE_CHECK_BLACK = "B00_gameresult_3check_black"  # Black gave 3 checks
    # King of the Hill variant results
    KOTH_WHITE = "B00_gameresult_koth_white"  # White king reached center
    KOTH_BLACK = "B00_gameresult_koth_black"  # Black king reached center
    # Atomic variant results
    ATOMIC_WHITE = "B00_gameresult_atomic_white"  # Black king exploded
    ATOMIC_BLACK = "B00_gameresult_atomic_black"  # White king exploded
    # Racing Kings variant results
    RK_WHITE = "B00_gameresult_rk_white"  # White king reached 8th rank first
    RK_BLACK = "B00_gameresult_rk_black"  # Black king reached 8th rank first
    # Antichess variant results
    ANTICHESS_WHITE = "B00_gameresult_antichess_white"  # White wins (lost all pieces or is stalemated)
    ANTICHESS_BLACK = "B00_gameresult_antichess_black"  # Black wins (lost all pieces or is stalemated)


def game_result_from_header(result_str: str) -> GameResult:
    """
    Convert a PGN 'Result' header string (like '1-0', '0-1', '1/2-1/2', '*', '?')
    into a corresponding GameResult enum value.
    """
    result_str = (result_str or "").strip()

    mapping = {
        "1-0": GameResult.WIN_WHITE,
        "0-1": GameResult.WIN_BLACK,
        "1/2-1/2": GameResult.DRAW,
        "*": GameResult.ABORT,
        "?": GameResult.ABORT,  # nonstandard, internal marker for unknown
    }

    try:
        return mapping[result_str]
    except KeyError:
        # Unknown result strings map to abort ("*") instead of failing loudly.
        logger.warning("can not map bad result string %s", result_str)
        return GameResult.ABORT


_DRAWS = (
    GameResult.DRAW,
    GameResult.STALEMATE,
    GameResult.INSUFFICIENT_MATERIAL,
    GameResult.SEVENTYFIVE_MOVES,
    GameResult.FIVEFOLD_REPETITION,
)
_WHITE_WINS = (
    GameResult.WIN_WHITE,
    GameResult.THREE_CHECK_WHITE,
    GameResult.ATOMIC_WHITE,
    GameResult.KOTH_WHITE,
    GameResult.RK_WHITE,
    GameResult.ANTICHESS_WHITE,
)
_BLACK_WINS = (
    GameResult.WIN_BLACK,
    GameResult.THREE_CHECK_BLACK,
    GameResult.ATOMIC_BLACK,
    GameResult.KOTH_BLACK,
    GameResult.RK_BLACK,
    GameResult.ANTICHESS_BLACK,
)


def game_ending_from_result(result: GameResult, game) -> str | None:
    """
    Return the PGN result string ('1-0', '0-1', '1/2-1/2') recorded for a
    GAME_ENDS message, or None when the result leaves the game ending unchanged.
    For MATE and OUT_OF_TIME the side that moved last has won.
    """
    if result in _DRAWS:
        return "1/2-1/2"
    if result in _WHITE_WINS:
        return "1-0"
    if result in _BLACK_WINS:
        return "0-1"
    if result in (GameResult.OUT_OF_TIME, GameResult.MATE):
        return "0-1" if game.turn else "1-0"  # game.turn is True for White
    return None


@enum.unique
class BeepLevel(MyEnum):
    """Define the beep level for each beep event."""

    YES = 0x0F  # Always ON
    NO = 0x00  # Always OFF
    CONFIG = 0x01  # Takeback, GameEnd, NewGame, ComputerMove and SetPieces
    BUTTON = 0x02  # All Events coming from button press
    MAP = 0x04  # All Events coming from Queen placing at start pos (line3-6)
    OKAY = 0x08  # All Events from "ok" (confirm) messages


@enum.unique
class ClockSide(MyEnum):
    """Side to display the message."""

    LEFT = 0x01
    RIGHT = 0x02
    NONE = 0x04


@enum.unique
class ClockIcons(MyEnum):
    """DGT clock icons."""

    NONE = 0x00
    COLON = 0x08
    DOT = 0x10


@enum.unique
class DgtCmd(MyEnum):
    """COMMAND CODES FROM PC TO BOARD."""

    # Commands not resulting in returning messages:
    DGT_SEND_RESET = 0x40  # Puts the board in IDLE mode, cancelling any UPDATE mode
    DGT_STARTBOOTLOADER = 0x4E  # Makes a long jump to the FC00 boot loader code. Start FLIP now
    # Commands resulting in returning message(s):
    DGT_SEND_CLK = 0x41  # Results in a DGT_MSG_BWTIME message
    DGT_SEND_BRD = 0x42  # Results in a DGT_MSG_BOARD_DUMP message
    DGT_SEND_UPDATE = 0x43  # Results in DGT_MSG_FIELD_UPDATE messages and DGT_MSG_BWTIME messages
    # as long as the board is in UPDATE mode
    DGT_SEND_UPDATE_BRD = 0x44  # Results in DGT_MSG_FIELD_UPDATE messages as long as the board is in UPDATE_BOARD mode
    DGT_RETURN_SERIALNR = 0x45  # Results in a DGT_MSG_SERIALNR message
    DGT_RETURN_BUSADRES = 0x46  # Results in a DGT_MSG_BUSADRES message
    DGT_SEND_TRADEMARK = 0x47  # Results in a DGT_MSG_TRADEMARK message
    DGT_SEND_EE_MOVES = 0x49  # Results in a DGT_MSG_EE_MOVES message
    DGT_SEND_UPDATE_NICE = 0x4B  # Results in DGT_MSG_FIELD_UPDATE messages and DGT_MSG_BWTIME messages,
    # the latter only at time changes, as long as the board is in UPDATE_NICE mode
    DGT_SEND_BATTERY_STATUS = 0x4C  # New command for bluetooth board. Requests the battery status from the board.
    DGT_SEND_VERSION = 0x4D  # Results in a DGT_MSG_VERSION message
    DGT_SEND_BRD_50B = 0x50  # Results in a DGT_MSG_BOARD_DUMP_50 message: only the black squares
    DGT_SCAN_50B = 0x51  # Sets the board in scanning only the black squares. This is written in EEPROM
    DGT_SEND_BRD_50W = 0x52  # Results in a DGT_MSG_BOARD_DUMP_50 message: only the black squares
    DGT_SCAN_50W = 0x53  # Sets the board in scanning only the black squares. This is written in EEPROM.
    DGT_SCAN_100 = 0x54  # Sets the board in scanning all squares. This is written in EEPROM
    DGT_RETURN_LONG_SERIALNR = 0x55  # Results in a DGT_LONG_SERIALNR message
    DGT_SET_LEDS = 0x60  # Only for the Revelation II to switch a LED pattern on. This is a command that
    # has three extra bytes with data.
    # Clock commands, returns ACK message if mode is in UPDATE or UPDATE_NICE
    DGT_CLOCK_MESSAGE = 0x2B  # This message contains a command for the clock.


class DgtClk(MyEnum):
    """DESCRIPTION OF THE COMMANDS FROM BOARD TO PC."""

    DGT_CMD_CLOCK_DISPLAY = 0x01  # This command can control the segments of six 7-segment characters,
    # two dots, two semicolons and the two '1' symbols.
    DGT_CMD_CLOCK_ICONS = 0x02  # Used to control the clock icons like flags etc.
    DGT_CMD_CLOCK_END = 0x03  # This command clears the message and brings the clock back to the
    # normal display (showing clock times).
    DGT_CMD_CLOCK_BUTTON = 0x08  # Requests the current button pressed (if any).
    DGT_CMD_CLOCK_VERSION = 0x09  # This commands requests the clock version.
    DGT_CMD_CLOCK_SETNRUN = 0x0A  # This commands controls the clock times and counting direction, when
    # the clock is in mode 23. A clock can be paused or counting down. But
    # counting up isn't supported on current DGT XL's (1.14 and lower) yet.
    DGT_CMD_CLOCK_BEEP = 0x0B  # This clock command turns the beep on, for a specified time (64ms * byte 5)
    DGT_CMD_CLOCK_ASCII = 0x0C  # This clock command sends a ASCII message to the clock that
    # can be displayed only by the DGT3000 clock.
    DGT_CMD_REV2_ASCII = 0x0D  # This rev2 command sends a ASCII message to the clock that
    # can be displayed only by the Revelation 2 with firmware >=3.24H.
    DGT_CMD_CLOCK_START_MESSAGE = 0x03
    DGT_CMD_CLOCK_END_MESSAGE = 0x00


class DgtAck(MyEnum):
    """DESCRIPTION OF THE ACKNOWLEDGMENTS FROM BOARD TO PC."""

    DGT_ACK_CLOCK_DISPLAY = 0x01  # Display ack
    DGT_ACK_CLOCK_ICON = 0x02
    DGT_ACK_CLOCK_END = 0x03
    DGT_ACK_CLOCK_BUTTON_NONE = 0x08  # Buttons ack, but no button information is returned though
    DGT_ACK_CLOCK_VERSION = 0x09  # Version ack. ack2>>4 is main version, ack2&0x0f is sub version
    DGT_ACK_CLOCK_SETNRUN = 0x0A  # SetNRun ack
    DGT_ACK_CLOCK_BEEP = 0x0B  # Beep ack
    DGT_ACK_CLOCK_ASCII = 0x0C
    DGT_ACK_CLOCK_READY = 0x81
    DGT_ACK_CLOCK_BUTTON = 0x88  # Ack of a clock button
    DGT_ACK_CLOCK_MODE = 0x8A
    DGT_ACK_CLOCK_NOT_IN_MODE = 0x90


class DgtMsg(enum.IntEnum):
    """DESCRIPTION OF THE MESSAGES FROM BOARD TO PC."""

    MESSAGE_BIT = 0x80  # The Message ID is the logical OR of MESSAGE_BIT and ID code
    # ID codes
    DGT_NONE = 0x00
    DGT_BOARD_DUMP = 0x06
    DGT_BWTIME = 0x0D
    DGT_FIELD_UPDATE = 0x0E
    DGT_EE_MOVES = 0x0F
    DGT_BUSADRES = 0x10
    DGT_SERIALNR = 0x11
    DGT_TRADEMARK = 0x12
    DGT_VERSION = 0x13
    DGT_BOARD_DUMP_50B = 0x14  # Added for Draughts board
    DGT_BOARD_DUMP_50W = 0x15  # Added for Draughts board
    DGT_BATTERY_STATUS = 0x20  # Added for Bluetooth board
    DGT_LONG_SERIALNR = 0x22  # Added for Bluetooth board
    # DGT_MSG_BOARD_DUMP is the message that follows on a DGT_SEND_BOARD command
    DGT_MSG_BOARD_DUMP = MESSAGE_BIT | DGT_BOARD_DUMP
    DGT_SIZE_BOARD_DUMP = 67
    DGT_SIZE_BOARD_DUMP_DRAUGHTS = 103
    DGT_MSG_BOARD_DUMP_50B = MESSAGE_BIT | DGT_BOARD_DUMP_50B
    DGT_SIZE_BOARD_DUMP_50B = 53
    DGT_MSG_BOARD_DUMP_50W = MESSAGE_BIT | DGT_BOARD_DUMP_50W
    DGT_SIZE_BOARD_DUMP_50W = 53
    DGT_MSG_BWTIME = MESSAGE_BIT | DGT_BWTIME
    DGT_SIZE_BWTIME = 10
    DGT_MSG_FIELD_UPDATE = MESSAGE_BIT | DGT_FIELD_UPDATE
    DGT_SIZE_FIELD_UPDATE = 5
    DGT_MSG_TRADEMARK = MESSAGE_BIT | DGT_TRADEMARK
    DGT_MSG_BUSADRES = MESSAGE_BIT | DGT_BUSADRES
    DGT_SIZE_BUSADRES = 5
    DGT_MSG_SERIALNR = MESSAGE_BIT | DGT_SERIALNR
    DGT_SIZE_SERIALNR = 8
    DGT_MSG_LONG_SERIALNR = MESSAGE_BIT | DGT_LONG_SERIALNR
    DGT_SIZE_LONG_SERIALNR = 13
    DGT_MSG_VERSION = MESSAGE_BIT | DGT_VERSION
    DGT_SIZE_VERSION = 5
    DGT_MSG_BATTERY_STATUS = MESSAGE_BIT | DGT_BATTERY_STATUS
    DGT_SIZE_BATTERY_STATUS = 7
    DGT_MSG_EE_MOVES = MESSAGE_BIT | DGT_EE_MOVES
    # Definition of the one-byte EEPROM message codes
    EE_POWERUP = 0x6A
    EE_EOF = 0x6B
    EE_FOURROWS = 0x6C
    EE_EMPTYBOARD = 0x6D
    EE_DOWNLOADED = 0x6E
    EE_BEGINPOS = 0x6F
    EE_BEGINPOS_ROT = 0x7A
    EE_START_TAG = 0x7B
    EE_WATCHDOG_ACTION = 0x7C
    EE_FUTURE_1 = 0x7D
    EE_FUTURE_2 = 0x7E
    EE_NOP = 0x7F
    EE_NOP2 = 0x00


def next_item(items, item, error: str):
    """
    :param items: list of items
    :param item: item to search for in the list
    :param error: return this error string
    :return: the next item in the list or the first item as the next for the last one
    """
    if item in items:
        next_index = items.index(item) + 1
        if next_index >= len(items):
            next_index = 0
        return items[next_index]
    else:
        return error


def prev_item(items, item, error: str):
    """
    :param items: list of items
    :param item: item to search for in the list
    :param error: return this error string
    :return: the previous item in the list or the last item as the previous for the first one
    """
    if item in items:
        prev_index = items.index(item) - 1
        if prev_index < 0:
            prev_index = len(items) - 1
        return items[prev_index]
    else:
        return error
