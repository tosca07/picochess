# Copyright (C) 2013-2018 Jean-Francois Romang (jromang@posteo.de)
#                         Shivkumar Shivaji ()
#                         Jürgen Précour (LocutusOfPenguin@posteo.de)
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
import logging
import os
import mimetypes
import asyncio

from email import encoders
from email.mime.multipart import MIMEMultipart
from email.mime.audio import MIMEAudio
from email.mime.base import MIMEBase
from email.mime.image import MIMEImage
from email.mime.text import MIMEText
from typing import Optional
from smtplib import SMTP, SMTP_SSL
from ssl import create_default_context

import requests
import chess  # type: ignore
import chess.engine  # type: ignore
import chess.pgn  # type: ignore
import chess.variant  # type: ignore
import dgt.util

from timecontrol import TimeControl
from utilities import DisplayMsg, ensure_important_headers
from dgt.api import Dgt, Message
from dgt.util import PlayMode, Mode, TimeMode
from picotutor import PicoTutor

logger = logging.getLogger(__name__)

EMAIL_TIMEOUT_SECONDS = 30  # bound each SMTP/Mailgun network wait


VARIANT_BOARD_TYPES: dict[str, type[chess.Board]] = {
    "atomic": chess.variant.AtomicBoard,
    "antichess": chess.variant.AntichessBoard,
    "racingkings": chess.variant.RacingKingsBoard,
    "3check": chess.variant.ThreeCheckBoard,
}

# message types PgnDisplay._process_message() acts on; keep in sync with its branches
PGN_MESSAGES = (
    Message.SYSTEM_INFO,
    Message.IP_INFO,
    Message.STARTUP_INFO,
    Message.LEVEL,
    Message.INTERACTION_MODE,
    Message.ENGINE_STARTUP,
    Message.ENGINE_READY,
    Message.GAME_ENDS,
    Message.START_NEW_GAME,
    Message.SAVE_GAME,
)


def replay_variant_board(game: chess.Board, board_type: type[chess.Board]) -> chess.Board:
    """Replay a game's moves under variant rules from its actual root position."""
    board = board_type(game.root().fen())
    for move in game.move_stack:
        board.push(move)
    return board


def game_with_legal_pending_move(game: chess.Board, move_uci: object, variant: str = "chess") -> chess.Board:
    """Return a copy with a pending move when it is legal for the active variant."""
    if not isinstance(move_uci, str):
        logger.debug("ignoring invalid pending engine move at game end: %r", move_uci)
        return game
    try:
        pending_move = chess.Move.from_uci(move_uci)
    except ValueError:
        logger.debug("ignoring invalid pending engine move at game end: %r", move_uci)
        return game

    board_type = VARIANT_BOARD_TYPES.get(variant)
    legality_board = game
    if board_type is not None:
        try:
            legality_board = replay_variant_board(game, board_type)
        except Exception as exc:
            logger.debug("cannot reconstruct variant board for pending move: %s", exc)
            return game

    if pending_move not in legality_board.legal_moves:
        logger.debug("ignoring illegal pending engine move at game end: %s", pending_move.uci())
        return game

    augmented = game.copy()
    augmented.push(pending_move)
    return augmented


def _parse_legal_picotutor_variation_moves(parent: chess.pgn.GameNode, variation: dict) -> list[chess.Move]:
    """Convert a stored tutor PV payload into legal moves from parent."""
    if not isinstance(variation, dict):
        return []
    move_ucis = variation.get("moves", [])
    if not isinstance(move_ucis, list):
        return []
    moves = []
    board = parent.board()
    for move_uci in move_ucis:
        if not isinstance(move_uci, str):
            return []
        try:
            move = chess.Move.from_uci(move_uci)
        except ValueError:
            return []
        if move not in board.legal_moves:
            return []
        moves.append(move)
        board.push(move)
    return moves


def _picotutor_variation_first_move_exists(parent: chess.pgn.GameNode, move: chess.Move) -> bool:
    return any(variation.move == move for variation in parent.variations)


def _copy_variation_subtree(target_parent: chess.pgn.GameNode, source_node: chess.pgn.ChildNode) -> None:
    """Copy a PGN subtree below target_parent."""
    target_node = target_parent.add_variation(source_node.move)
    target_node.comment = source_node.comment
    target_node.starting_comment = source_node.starting_comment
    target_node.nags.update(source_node.nags)
    for source_child in source_node.variations:
        _copy_variation_subtree(target_node, source_child)


def preserve_loaded_pgn_variations(target_game: chess.pgn.Game, loaded_game: chess.pgn.Game | None) -> None:
    """Copy existing loaded PGN side variations onto a regenerated mainline game."""
    if not loaded_game:
        return
    target_parent: chess.pgn.GameNode = target_game
    loaded_parent: chess.pgn.GameNode = loaded_game
    while True:
        for loaded_variation in loaded_parent.variations[1:]:
            if not _picotutor_variation_first_move_exists(target_parent, loaded_variation.move):
                _copy_variation_subtree(target_parent, loaded_variation)

        if not loaded_parent.variations or not target_parent.variations:
            return
        loaded_mainline = loaded_parent.variations[0]
        target_mainline = target_parent.variations[0]
        if loaded_mainline.move != target_mainline.move:
            return
        loaded_parent = loaded_mainline
        target_parent = target_mainline


def _is_definitive_pgn_result(result: object) -> bool:
    return str(result or "").strip() in ("1-0", "0-1", "1/2-1/2")


def preserve_loaded_pgn_result(target_game: chess.pgn.Game, loaded_game: chess.pgn.Game | None) -> None:
    """Keep a loaded finished PGN result when regenerated save headers are non-final."""
    if not loaded_game:
        return
    loaded_result = loaded_game.headers.get("Result") if loaded_game.headers else None
    target_result = target_game.headers.get("Result") if target_game.headers else None
    if _is_definitive_pgn_result(loaded_result) and not _is_definitive_pgn_result(target_result):
        target_game.headers["Result"] = str(loaded_result).strip()


def add_picotutor_variations_to_node(node: chess.pgn.GameNode, value: dict):
    """Add stored tutor PVs as sibling variations before the evaluated node."""
    parent = node.parent
    if parent is None:
        return
    for variation in value.get("variations", []):
        pv_moves = _parse_legal_picotutor_variation_moves(parent, variation)
        if not pv_moves:
            continue
        if _picotutor_variation_first_move_exists(parent, pv_moves[0]):
            continue
        variation_node = parent.add_variation(pv_moves[0])
        for move in pv_moves[1:]:
            variation_node = variation_node.add_variation(move)


def mainline_nodes_by_ply(game: chess.pgn.Game) -> dict[int, chess.pgn.ChildNode]:
    """Map each mainline node to the absolute board ply it reaches, honouring a custom FEN root."""
    # Tutor keys use board.ply(), which counts from the FEN move counters, not from the PGN root
    root_ply = game.board().ply()
    return {root_ply + index: node for index, node in enumerate(game.mainline(), start=1)}


def add_picotutor_variations_to_game(game: chess.pgn.Game, picotutor: PicoTutor | None):
    """Add stored tutor PV alternatives to a PGN game tree."""
    if not picotutor:
        return
    eval_moves = picotutor.get_eval_moves()
    nodes = mainline_nodes_by_ply(game)
    for (halfmove_nr, user_move, turn), value in eval_moves.items():
        node = nodes.get(halfmove_nr)
        if node is None:
            continue
        pgn_move = node.move
        if pgn_move == user_move and node.turn() == turn:
            add_picotutor_variations_to_node(node, value)
        else:
            logger.debug("skipped move %s-%s picotutor variation mismatch", pgn_move.uci(), user_move.uci())


def pgn_has_variations(game: chess.pgn.Game | None) -> bool:
    """Return True if a PGN game contains any side variations."""
    if not game:
        return False
    stack: list[chess.pgn.GameNode] = [game]
    while stack:
        node = stack.pop()
        if len(node.variations) > 1:
            return True
        stack.extend(node.variations)
    return False


def pgn_variation_review_points(game: chess.pgn.Game | None) -> list[dict]:
    """Return lightweight WATCHER review points for mainline moves with sidelines."""
    if not game:
        return []

    points: list[dict] = []
    board = game.board()
    parent: chess.pgn.GameNode = game
    halfmove = 0

    while parent.variations:
        mainline_node = parent.variations[0]
        halfmove += 1
        move_prefix = f"{board.fullmove_number}." if board.turn == chess.WHITE else f"{board.fullmove_number}..."
        try:
            user_move = board.san(mainline_node.move)
        except (AssertionError, ValueError):
            user_move = mainline_node.move.uci()

        if len(parent.variations) > 1:
            points.append(
                {
                    "halfmove": halfmove,
                    "target_halfmove": halfmove - 1 if halfmove > 2 else halfmove,
                    "move_no": move_prefix,
                    "user_move": user_move,
                    "reason": "variation",
                }
            )

        try:
            board.push(mainline_node.move)
        except (AssertionError, ValueError):
            break
        parent = mainline_node

    return points


class ModeInfo:
    pgn_mode = False
    emulation_mode = False
    opening_name = ""
    opening_eco = ""
    end_result = "*"
    book_in_use = ""
    retro_engine_features = " /"
    clock_side = "left"
    flipped_board = False
    eboard_type = dgt.util.EBoard.DGT
    variant = "chess"

    @staticmethod
    def _sanitize(text: str) -> str:
        """Strip whitespace and remove characters that break PGN headers."""
        for char in ["\n", "\r", "\t", "[", "]", "(", ")"]:
            text = text.replace(char, "")
        return text.strip()

    @classmethod
    def set_opening(cls, book_in_use, op_name, op_eco):
        ModeInfo.opening_name = cls._sanitize(op_name)
        ModeInfo.opening_eco = cls._sanitize(op_eco)
        ModeInfo.book_in_use = book_in_use

    @classmethod
    def reset_opening(cls):
        ModeInfo.opening_name = ""
        ModeInfo.opening_eco = ""
        ModeInfo.book_in_use = ""

    @classmethod
    def set_game_ending(cls, result):
        logger.debug("Save game result %s", result)
        ModeInfo.end_result = result

    @classmethod
    def get_retro_features(cls):
        return ModeInfo.retro_engine_features

    @classmethod
    def set_retro_features(cls, features: str):
        ModeInfo.retro_engine_features = features

    @classmethod
    def get_game_ending(cls):
        return ModeInfo.end_result


    @classmethod
    def set_clock_side(cls, side):
        ModeInfo.clock_side = side

    @classmethod
    def get_clock_side(cls):
        return ModeInfo.clock_side

    @classmethod
    def set_flipped_board(cls, flipped):
        ModeInfo.flipped_board = flipped

    @classmethod
    def get_flipped_board(cls):
        return ModeInfo.flipped_board

    @classmethod
    def set_eboard_type(cls, type):
        ModeInfo.eboard_type = type

    @classmethod
    def get_eboard_type(cls):
        return ModeInfo.eboard_type

    @classmethod
    def set_variant(cls, variant):
        ModeInfo.variant = variant

    @classmethod
    def get_variant(cls):
        return ModeInfo.variant

    @classmethod
    def set_emulation_mode(cls, mode):
        ModeInfo.emulation_mode = mode
        if mode:
            ModeInfo.pgn_mode = False

    @classmethod
    def get_emulation_mode(cls):
        return ModeInfo.emulation_mode

    @classmethod
    def set_pgn_mode(cls, mode):
        ModeInfo.pgn_mode = mode
        if mode:
            ModeInfo.emulation_mode = False

    @classmethod
    def get_pgn_mode(cls):
        return ModeInfo.pgn_mode


class Emailer(object):
    """Handle eMail with subject, body and an attached file."""

    def __init__(self, email=None, mailgun_key=None):
        if email:  # check if email address is provided by picochess.ini
            self.email = email
        else:
            self.email = False
        self.smtp_server = None
        self.smtp_encryption = None
        self.smtp_user = None
        self.smtp_pass = None
        self.smtp_from = None
        self.smtp_port = None
        self.smtp_starttls = None

        if email and mailgun_key:
            self.mailgun_key = base64.b64decode(str.encode(mailgun_key)).decode("utf-8")
        else:
            self.mailgun_key = False

    def _use_smtp(self, subject, body, path):
        # if self.smtp_server is not provided than don't try to send email via smtp service
        logger.debug("SMTP Mail delivery: Started")
        # change to smtp based mail delivery
        # depending on encrypted mail delivery, we need to import the right lib
        if self.smtp_encryption:
            # lib with ssl encryption
            logger.debug("SMTP Mail delivery: Import SSL SMTP Lib")
        elif self.smtp_starttls:
            logger.debug("SMTP Mail delivery: Import SSL SMTP Lib (with STARTTLS)")
        else:
            # lib without encryption (SMTP-port 21)
            logger.debug("SMTP Mail delivery: Import standard SMTP Lib (no SSL encryption)")
        conn = None
        try:
            outer = MIMEMultipart()
            outer["Subject"] = subject  # put subject to mail
            outer["From"] = "Your PicoChess computer <{}>".format(self.smtp_from)
            outer["To"] = self.email
            outer.attach(MIMEText(body, "plain"))  # pack the pgn to Email body

            ctype, encoding = mimetypes.guess_type(path)
            if ctype is None or encoding is not None:
                ctype = "application/octet-stream"
            maintype, subtype = ctype.split("/", 1)
            if maintype == "text":
                with open(path, encoding="utf-8") as fpath:
                    msg = MIMEText(fpath.read(), _subtype=subtype)
            elif maintype == "image":
                with open(path, "rb") as fpath:
                    msg = MIMEImage(fpath.read(), _subtype=subtype)
            elif maintype == "audio":
                with open(path, "rb") as fpath:
                    msg = MIMEAudio(fpath.read(), _subtype=subtype)
            else:
                with open(path, "rb") as fpath:
                    msg = MIMEBase(maintype, subtype)
                    msg.set_payload(fpath.read())
                encoders.encode_base64(msg)
            msg.add_header("Content-Disposition", "attachment", filename=os.path.basename(path))
            outer.attach(msg)

            if self.smtp_encryption:
                # implicit SSL on the standard port 465, as documented for smtp-encryption
                logger.debug("SMTP Mail delivery: trying to connect to " + self.smtp_server + " via SSL")
                conn = SMTP_SSL(self.smtp_server, context=create_default_context(), timeout=EMAIL_TIMEOUT_SECONDS)
                conn.set_debuglevel(False)  # no debug info from smtp lib

            elif self.smtp_starttls:

                # handle starttls smtp server connections
                logger.debug(
                    "SMTP Mail delivery: trying to connect to " + self.smtp_server + " via port " + str(self.smtp_port)
                )
                context = create_default_context()
                conn = SMTP(self.smtp_server, self.smtp_port, timeout=EMAIL_TIMEOUT_SECONDS)
                conn.set_debuglevel(False)  # debug output would print the AUTH credentials
                # conn.ehlo()  # Can be omitted
                conn.starttls(context=context)
                # conn.ehlo()  # Can be omitted
                logger.debug("SMTP Username, password: %s, XXXXXXX", self.smtp_user)

            else:

                logger.debug("SMTP Mail delivery: trying to connect to " + self.smtp_server)
                conn = SMTP(self.smtp_server, timeout=EMAIL_TIMEOUT_SECONDS)  # contact smtp server
                conn.set_debuglevel(False)  # no debug info from smtp lib

            if self.smtp_user is not None and self.smtp_pass is not None:
                logger.debug("SMTP Mail delivery: trying to log to SMTP Server")
                conn.login(self.smtp_user, self.smtp_pass)  # login at smtp server

            logger.debug("SMTP Mail delivery: trying to send email")
            conn.sendmail(self.smtp_from, self.email, outer.as_string())
            logger.debug("SMTP Mail delivery: successfuly delivered message to SMTP server")
        except Exception as smtp_exc:
            logger.error("SMTP Mail delivery: Failed")
            logger.error("SMTP Mail delivery: " + str(smtp_exc))
        finally:
            if conn is not None:
                conn.close()
            logger.debug("SMTP Mail delivery: Ended")

    def _use_mailgun(self, subject, body):
        out = requests.post(
            "https://api.mailgun.net/v3/picochess.org/messages",
            auth=("api", self.mailgun_key),
            data={
                "from": "Your PicoChess computer <no-reply@picochess.org>",
                "to": self.email,
                "subject": subject,
                "text": body,
            },
            timeout=EMAIL_TIMEOUT_SECONDS,
        )
        logger.debug(out)

    def set_smtp(self, sserver=None, sencryption=None, suser=None, spass=None, sfrom=None, sport=None, sstarttls=None):
        """Store information for SMTP based mail delivery."""
        self.smtp_server = sserver
        self.smtp_encryption = sencryption
        self.smtp_user = suser
        self.smtp_pass = spass
        self.smtp_from = sfrom
        self.smtp_port = sport
        self.smtp_starttls = sstarttls

    def send(self, subject: str, body: str, path: str):
        """Send the email out."""
        if self.email:  # check if email address to send the pgn to is provided
            if self.mailgun_key:  # check if we have mailgun-key available to send the pgn successful
                self._use_mailgun(subject=subject, body=body)
            if self.smtp_server:  # check if smtp server address provided
                self._use_smtp(subject=subject, body=body, path=path)


class PgnDisplay(DisplayMsg):
    """Deal with DisplayMessages related to pgn."""

    @staticmethod
    def _sanitize(text: str) -> str:
        return ModeInfo._sanitize(text)

    def __init__(self, file_name: str, emailer: Emailer, shared: dict, loop: asyncio.AbstractEventLoop):
        super(PgnDisplay, self).__init__(loop)
        self.file_name = file_name
        self.last_file_name = "games" + os.sep + "last_game.pgn"
        self.emailer = emailer

        self.engine_name = "?"
        self.engine_match_remote_engine_name = "Remote"
        self.engine_match_remote_engine_elo = "-"
        self.old_engine = ""
        self.user_name = "?"
        self.old_user_name = "?"
        self.rspeed = "1.0"
        self.location = "?"
        self.level_text: Optional[Dgt.DISPLAY_TEXT] = None
        self.level_name = ""
        self.old_level_name = ""
        self.old_level_text = None
        self.old_engine_elo = "-"
        self.old_user_elo = "-"
        self.user_elo = "-"
        self.engine_elo = "-"
        self.startime = datetime.datetime.now().strftime("%H:%M:%S")
        self.last_saved_game = None
        self.last_saved_game_signature = None
        self.picotutor: PicoTutor | None = None
        self.shared = shared  # shared headers needed in generate_pgn_from_message

    def set_picotutor(self, picotutor: PicoTutor):
        """Assign a reference to the picotutor object."""
        self.picotutor = picotutor

    def _pgn_game_from_message(self, message) -> chess.pgn.Game:
        """common routine for pgn creators to create a savable game
        wraps the two _generate_pgn_from... functions"""
        # if message.mode in (Mode.NORMAL, Mode.BRAIN, Mode.TRAINING):
        # same as main eng_plays()
        pgn_game: chess.pgn.Game = self._generate_pgn_from_message(message)
        # else:
        # in analysis try to preserve original headers as we have not played
        # pgn_game: chess.pgn.Game = self._generate_pgn_from_existing_headers(message)
        return pgn_game

    def _pgn_game_from_board(self, game: chess.Board) -> chess.pgn.Game:
        """Create a chess.pgn.Game using the variant board when appropriate.

        Using the variant board ensures correct SAN notation (e.g. no + in antichess).
        """
        variant = self.shared.get("variant", "chess") if self.shared else "chess"
        if variant == "atomic" and game.move_stack:
            try:
                atm = replay_variant_board(game, chess.variant.AtomicBoard)
                return chess.pgn.Game().from_board(atm)
            except Exception:
                pass
        elif variant == "antichess" and game.move_stack:
            try:
                acb = replay_variant_board(game, chess.variant.AntichessBoard)
                return chess.pgn.Game().from_board(acb)
            except Exception:
                pass
        return chess.pgn.Game().from_board(game)

    def _generate_pgn_from_existing_headers(self, message) -> chess.pgn.Game:
        """create a pgn.game and fill it with existing headers"""
        pgn_game = self._pgn_game_from_board(message.game)
        pgn_game.headers.update(self.shared["headers"])  # overwrite with existing headers
        return pgn_game

    def _generate_pgn_from_message(self, message) -> chess.pgn.Game:
        """create a pgn.game and fill it with headers from a played game"""
        pgn_game = self._pgn_game_from_board(message.game)

        # Headers
        pgn_game.headers["Event"] = "PicoChess Game"

        pgn_game.headers["Site"] = self.location
        pgn_game.headers["Date"] = datetime.date.today().strftime("%Y.%m.%d")
        pgn_game.headers["Time"] = self.startime

        game_ending = ModeInfo.get_game_ending()
        logger.debug("molli: pgn save result = %s", game_ending)
        pgn_game.headers["Result"] = game_ending

        if not self.level_text:
            engine_level = ""
        else:
            engine_level = " ({})".format(self.level_text.large_text)

        if self.level_name.startswith("Elo@"):
            comp_elo = self.level_name[4:]
            engine_level = ""
        elif "@" in self.level_name:
            suffix = self.level_name.rsplit("@", 1)[-1]
            if suffix.isdigit():
                comp_elo = suffix
                engine_level = ""
            else:
                comp_elo = self.engine_elo
        else:
            comp_elo = self.engine_elo

        if getattr(message, "mode", None) == Mode.ENGINE_MATCH:
            pgn_game.headers["White"] = self._sanitize(self.engine_name)
            pgn_game.headers["Black"] = self._sanitize(self.engine_match_remote_engine_name or "Remote")
            pgn_game.headers["WhiteElo"] = str(self.engine_elo)
            pgn_game.headers["BlackElo"] = str(self.engine_match_remote_engine_elo or "-")
        else:
            if message.play_mode == PlayMode.USER_WHITE:
                pgn_game.headers["White"] = self._sanitize(self.user_name)
                pgn_game.headers["Black"] = self._sanitize(self.engine_name + engine_level)
                pgn_game.headers["WhiteElo"] = str(self.user_elo)
                pgn_game.headers["BlackElo"] = str(comp_elo)
            if message.play_mode == PlayMode.USER_BLACK:
                pgn_game.headers["White"] = self._sanitize(self.engine_name + engine_level)
                pgn_game.headers["Black"] = self._sanitize(self.user_name)
                pgn_game.headers["WhiteElo"] = str(comp_elo)
                pgn_game.headers["BlackElo"] = str(self.user_elo)

        # game time related tags for picochess
        l_tc_init = message.tc_init
        l_timectrl = TimeControl(**l_tc_init)

        if l_timectrl.depth > 0:
            pgn_game.headers["PicoDepth"] = str(l_timectrl.depth)
        if l_timectrl.node > 0:
            pgn_game.headers["PicoNode"] = str(l_timectrl.node)
        if ModeInfo.get_emulation_mode():
            rspeed_str = str(round(float(self.rspeed), 2))
            pgn_game.headers["PicoRSpeed"] = rspeed_str

        # Timecontrol
        if l_timectrl.mode == TimeMode.FIXED:
            l_timecontrol = str(l_timectrl.move_time)
        elif l_timectrl.mode == TimeMode.BLITZ:
            l_timecontrol = str(l_timectrl.game_time) + " " + "0"
        elif l_timectrl.mode == TimeMode.FISCHER:
            l_timecontrol = str(l_timectrl.game_time) + " " + str(l_timectrl.fisch_inc)

        if l_timectrl.moves_to_go_orig > 0:
            if l_timectrl.fisch_inc > 0:
                l_timecontrol = (
                    str(l_timectrl.moves_to_go_orig)
                    + " "
                    + str(l_timectrl.game_time)
                    + " "
                    + str(l_timectrl.fisch_inc)
                    + " "
                    + str(l_timectrl.game_time2)
                )
            else:
                l_timecontrol = (
                    str(l_timectrl.moves_to_go_orig)
                    + " "
                    + str(l_timectrl.game_time)
                    + " 0 "
                    + str(l_timectrl.game_time2)
                )

        # remaining game times
        l_int_time = l_tc_init["internal_time"]
        l_rem_time_w = str(int(l_int_time[chess.WHITE]))
        l_rem_time_b = str(int(l_int_time[chess.BLACK]))

        pgn_game.headers["PicoTimeControl"] = l_timecontrol
        pgn_game.headers["PicoRemTimeW"] = l_rem_time_w
        pgn_game.headers["PicoRemTimeB"] = l_rem_time_b

        # book opening information
        if ModeInfo.book_in_use:
            pgn_game.headers["PicoOpeningBook"] = ModeInfo.book_in_use
        if ModeInfo.opening_name:
            pgn_game.headers["Opening"] = ModeInfo.opening_name
            pgn_game.headers["ECO"] = ModeInfo.opening_eco

        # Variant tag for variant games (3check, atomic, etc.), but not for normal chess
        variant = self.shared.get("variant") if self.shared else None
        if variant and variant.lower() not in ("chess", "standard", "normal", ""):
            variant_map = {
                "atomic": "Atomic",
                "3check": "Three-Check",
                "kingofthehill": "King of the Hill",
                "antichess": "Antichess",
                "horde": "Horde",
                "racingkings": "Racing Kings"
            }
            pgn_game.headers["Variant"] = variant_map.get(variant.lower(), variant.capitalize())

        return pgn_game

    def add_picotutor_evaluation(self, game: chess.pgn.Game):
        """add picotutor evaluations to the game"""
        # see if we have an evaluation in picotutor
        if self.picotutor:
            eval_moves = self.picotutor.get_eval_moves()
            nodes = mainline_nodes_by_ply(game)
            for (halfmove_nr, user_move, turn), value in eval_moves.items():
                # key=(ply halfmove number, move)
                node = nodes.get(halfmove_nr)
                if node:  # game has this ply node
                    pgn_move = node.move
                    if pgn_move == user_move and node.turn() == turn:  # checksum
                        nag = value["nag"]  # $N symbol for !!, ! etc
                        if nag != chess.pgn.NAG_NULL:
                            node.nags.add(nag)
                        # Keep the symbol in the comment as well as the NAG so
                        # the raw PGN remains readable without a PGN viewer.
                        node.comment = PicoTutor.nag_to_symbol(nag) if nag != chess.pgn.NAG_NULL else ""
                        eval_score = self._get_picotutor_eval_score(value, turn)
                        if eval_score is not None:
                            # python-chess writes the commonly supported PGN
                            # form: pawn decimals for centipawn evaluations and
                            # #N for mate, always from White's perspective.
                            node.set_eval(eval_score)
                        extra_comments = self._get_picotutor_eval_comments(value)
                        if extra_comments:
                            node.comment = " ".join(filter(None, (node.comment, extra_comments)))
                        add_picotutor_variations_to_node(node, value)
                    else:
                        logger.debug("skipped move %s-%s picotutor eval mismatch", pgn_move.uci(), user_move.uci())

    @staticmethod
    def _get_picotutor_eval_score(value: dict, turn: chess.Color) -> chess.engine.PovScore | None:
        """Build a White-perspective score from a stored mover-perspective evaluation."""
        perspective = -1 if turn == chess.WHITE else 1
        if "mate" in value:
            score: chess.engine.Score = chess.engine.Mate(int(value["mate"]) * perspective)
        elif "score" in value:
            score = chess.engine.Cp(int(value["score"]) * perspective)
        else:
            return None
        return chess.engine.PovScore(score, chess.WHITE)

    @staticmethod
    def _get_picotutor_eval_comments(value: dict) -> str:
        """Return structured supplemental commands for a Tutor evaluation."""
        commands = []
        if "best_move" in value:
            commands.append("[%bestmove " + str(value["best_move"]) + "]")
        if "CPL" in value:
            commands.append("[%cpl " + str(int(value["CPL"])) + "]")
        if "deep_low_diff" in value:
            # This is PicoTutor's Cambridge delta-S value, not a common PGN
            # command, so keep it explicitly namespaced.
            commands.append("[%pico_ds " + str(int(value["deep_low_diff"])) + "]")
        return " ".join(commands)

    async def _save_and_email_pgn(self, message):
        """when game ends the pgn file is saved and emailed"""
        logger.debug("Saving game to [%s]", self.file_name)
        # If an engine move was announced but not yet confirmed on the board
        # (e.g. user resigned before executing it), include it in the saved PGN.
        # Only do this at game-end (here), NOT in mid-game saves (_save_pgn).
        if self.shared:
            pending = self.shared.get("pending_computer_move")
            if pending and "move" in pending:
                augmented = game_with_legal_pending_move(
                    message.game,
                    pending["move"],
                    self.shared.get("variant", "chess"),
                )
                if augmented is not message.game:
                    message.game = augmented
        pgn_game = self._pgn_game_from_message(message)
        pgn_game_last = pgn_game

        # add picotutor stored evaluations before saving game
        self.add_picotutor_evaluation(pgn_game)
        preserve_loaded_pgn_variations(pgn_game, self.shared.get("loaded_pgn_game"))

        # preserve headers, but exclude "Variant" so the value set by
        # _generate_pgn_from_message (or deliberately omitted for normal chess)
        # is never overwritten by a stale entry in shared["headers"]
        shared_headers_without_variant = {k: v for k, v in self.shared.get("headers", {}).items() if k != "Variant"}
        pgn_game.headers.update(shared_headers_without_variant)
        preserve_loaded_pgn_result(pgn_game, self.shared.get("loaded_pgn_game"))
        ensure_important_headers(pgn_game.headers)

        # In antichess, stalemate is a win for the stalemated side
        if self.shared and self.shared.get("variant") == "antichess":
            if not any(message.game.legal_moves):
                if message.game.turn == chess.WHITE:
                    pgn_game.headers["Result"] = "1-0"
                else:
                    pgn_game.headers["Result"] = "0-1"

        # Compare the final PGN payload, including comments and side variations.
        save_signature = pgn_game.accept(chess.pgn.StringExporter(headers=True, comments=True, variations=True))
        logger.debug(
            "Comparing current save signature to last save signature:\nCurrent Game: %s\nLast Saved Game: %s",
            pgn_game,
            self.last_saved_game,
        )
        if save_signature == self.last_saved_game_signature:
            logger.debug("Current game is the same as last saved game, skipping")
            return
        self.last_saved_game_signature = save_signature
        self.last_saved_game = pgn_game

        # Save to last game file
        with open(self.last_file_name, "w", encoding="utf-8") as last_file:
            last_exporter = chess.pgn.FileExporter(last_file)
            pgn_game_last.accept(last_exporter)

        # Append to all games file
        with open(self.file_name, "a", encoding="utf-8") as file:
            exporter = chess.pgn.FileExporter(file)
            pgn_game.accept(exporter)

        # SMTP/Mailgun delivery blocks, so keep it off the shared event loop
        await asyncio.to_thread(self.emailer.send, "Game PGN", str(pgn_game), self.file_name)

    def _save_pgn(self, message):
        l_file_name = "games" + os.sep + message.pgn_filename
        logger.debug("Saving PGN game to [%s]", l_file_name)
        pgn_game = self._pgn_game_from_message(message)

        # add picotutor stored evaluations before saving game
        self.add_picotutor_evaluation(pgn_game)
        preserve_loaded_pgn_variations(pgn_game, self.shared.get("loaded_pgn_game"))

        # preserve headers, but exclude "Variant" so the value set by
        # _generate_pgn_from_message (or deliberately omitted for normal chess)
        # is never overwritten by a stale entry in shared["headers"]
        shared_headers_without_variant = {k: v for k, v in self.shared.get("headers", {}).items() if k != "Variant"}
        pgn_game.headers.update(shared_headers_without_variant)
        preserve_loaded_pgn_result(pgn_game, self.shared.get("loaded_pgn_game"))
        ensure_important_headers(pgn_game.headers)

        # In antichess, stalemate is a win for the stalemated side
        if self.shared and self.shared.get("variant") == "antichess":
            if not any(message.game.legal_moves):
                if message.game.turn == chess.WHITE:
                    pgn_game.headers["Result"] = "1-0"
                else:
                    pgn_game.headers["Result"] = "0-1"

        with open(l_file_name, "w", encoding="utf-8") as file:
            exporter = chess.pgn.FileExporter(file)
            pgn_game.accept(exporter)

        logger.debug("molli: save pgn finished")

    async def _process_message(self, message):
        await asyncio.sleep(0.1)  # reduce priority for PGN
        if False:  # switch-case
            pass

        elif isinstance(message, Message.SYSTEM_INFO):
            if "engine_name" in message.info:
                self.engine_name = message.info["engine_name"]
                if message.info.get("retro_info_only", False):
                    self.old_level_name = self.level_name
                    self.old_level_text = self.level_text
                    self.old_engine_elo = self.engine_elo
                    self.old_user_elo = self.user_elo
            if "user_name" in message.info:
                self.user_name = message.info["user_name"]
                self.old_user_name = message.info["user_name"]
            if "user_elo" in message.info:
                self.user_elo = message.info["user_elo"]
            if "engine_elo" in message.info:
                self.engine_elo = message.info["engine_elo"]
            if "rspeed" in message.info:
                self.rspeed = message.info["rspeed"]
            if "engine_match_remote_engine_name" in message.info:
                self.engine_match_remote_engine_name = (
                    str(message.info["engine_match_remote_engine_name"] or "Remote")
                )
            if "engine_match_remote_engine_elo" in message.info:
                self.engine_match_remote_engine_elo = message.info["engine_match_remote_engine_elo"] or "-"

        elif isinstance(message, Message.IP_INFO):
            self.location = message.info["location"]

        elif isinstance(message, Message.STARTUP_INFO):
            self.level_text = message.info["level_text"]
            self.level_name = message.info["level_name"]
            if "engine_name" in message.info:
                self.engine_name = message.info["engine_name"]
            self.old_level_name = self.level_name
            self.old_level_text = self.level_text

            if "engine_elo" in message.info:
                self.engine_elo = message.info["engine_elo"]
                self.old_engine_elo = self.engine_elo

            if "user_elo" in message.info:
                self.user_elo = message.info["user_elo"]
                self.old_user_elo = self.user_elo

        elif isinstance(message, Message.LEVEL):
            self.level_text = message.level_text
            self.level_name = message.level_name
            self.old_level_name = self.level_name
            self.old_level_text = self.level_text
            self.old_engine_elo = self.engine_elo
            self.old_user_elo = self.user_elo

        elif isinstance(message, Message.INTERACTION_MODE):
            if message.mode == Mode.REMOTE:
                if self.old_engine == "":
                    self.old_engine = self.engine_name
                self.engine_name = "Remote Player"
                self.user_name = self.old_user_name
                self.level_text = None
                self.level_name = ""
            elif message.mode == Mode.OBSERVE:
                if self.old_engine == "":
                    self.old_engine = self.engine_name
                self.engine_name = "Player B"

                if self.old_user_name == "":
                    self.old_user_name = self.user_name
                self.user_name = "Player A"
                self.level_text = None
                self.level_name = ""
            else:
                if self.old_engine != "":
                    self.engine_name = self.old_engine

                if self.old_user_name != "":
                    self.user_name = self.old_user_name

                self.level_name = self.old_level_name
                self.level_text = self.old_level_text
                self.engine_elo = self.old_engine_elo
                self.user_elo = self.old_user_elo

        elif isinstance(message, Message.ENGINE_STARTUP):
            for index in range(0, len(message.installed_engines)):
                eng = message.installed_engines[index]
                if eng["file"] == message.file:
                    self.engine_elo = eng["elo"]
                    break

        elif isinstance(message, Message.ENGINE_READY):
            self.engine_name = message.engine_name

            self.engine_elo = message.eng["elo"]
            if not message.has_levels:
                self.level_text = None
                self.level_name = ""

            self.old_level_name = self.level_name
            self.old_level_text = self.level_text
            self.old_engine_elo = self.engine_elo
            self.old_user_elo = self.user_elo

        elif isinstance(message, Message.GAME_ENDS):
            if (
                message.game.move_stack
                and not ModeInfo.get_pgn_mode()
                and message.mode not in (Mode.PONDER, Mode.PGNREPLAY)
            ):
                # note that neither PGNREPLAY nor PONDER (ANALYSIS) modes overwrite last_game.pgn
                # we do not have pgn_filename in GAME_ENDS as we have in SAVE_GAME message
                if message.result == dgt.util.GameResult.ABORT and ModeInfo.get_game_ending() != "*":
                    logger.debug(
                        "Skipping abort PGN autosave because game already ended with result %s",
                        ModeInfo.get_game_ending(),
                    )
                else:
                    await self._save_and_email_pgn(message)
            elif message.mode == Mode.PGNREPLAY:
                message.pgn_filename = "last_replay.pgn"
                self._save_pgn(message)

        elif isinstance(message, Message.START_NEW_GAME):
            self.startime = datetime.datetime.now().strftime("%H:%M:%S")

        elif isinstance(message, Message.SAVE_GAME):
            logger.debug("molli: save game message pgn dispatch")
            self._save_pgn(message)  # needs pgn_filename from SAVE_GAME message
            # if we _save_and_email_pgn() here the side effect is that
            # it stores unfinished games in games.pgn

    async def message_consumer(self):
        """PGN message consumer"""
        logger.debug("PGN msg_queue ready")
        try:
            while True:
                # Check if we have something to display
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
                if not isinstance(message, PGN_MESSAGES):
                    # high-rate clock/analysis messages must not wait behind the throttling sleeps
                    self.msg_queue.task_done()
                    continue
                # issue #45 just process one message at a time - dont spawn task
                # asyncio.create_task(self._process_message(message))
                try:
                    await self._process_message(message)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("PGN: unhandled exception processing %s", message)
                self.msg_queue.task_done()
                await asyncio.sleep(0.05)  # balancing message queues
        except asyncio.CancelledError:
            logger.debug("PGN msg_queue cancelled")
