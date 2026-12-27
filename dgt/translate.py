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
#
#
# Change Log
# -----------
# August 20, 2024: Updated translations for Italian language (Andrea Gatti)
#
#

import logging
from dgt.util import Beep, BeepLevel
from dgt.api import Dgt


logger = logging.getLogger(__name__)


class DgtTranslate(object):
    """Handle translations for clock texts or moves."""

    def __init__(self, beep_config: str, beep_level: int, language: str, picochess_version: str):
        self.ConfigToBeep = {
            "all": Beep.ON,
            "none": Beep.OFF,
            "some": Beep.SOME,
            "sample": Beep.SAMPLE,
        }
        self.beep = self.ConfigToBeep[beep_config]
        self.beep_level = beep_level
        self.language = language
        self.version = picochess_version
        self.version_large = str(self.version)
        self.version_large = self.version_large.replace(".", "")
        self.capital = False  # Set from dgt.menu lateron
        self.notation = False  # Set from dgt.menu lateron
        self.update_status = "no info"
        self.git_status = "no info"

    def set_last_updated_info(self, update_status: str):
        """Set last update status info string."""
        if update_status:
            self.update_status = update_status

    def set_git_info(self, git_status: str):
        """Set last update status info string."""
        if git_status:
            self.git_status = git_status

    def beep_to_config(self, beep: Beep):
        """Transfer beep to dict."""
        return dict(zip(self.ConfigToBeep.values(), self.ConfigToBeep.keys()))[beep]

    def bl(self, beeplevel: BeepLevel):
        """Transfer beeplevel to bool."""
        if self.beep == Beep.ON:
            return True
        if self.beep == Beep.OFF:
            return False
        if self.beep == Beep.SAMPLE:
            return False
        return bool(self.beep_level & beeplevel.value)

    def set_beep(self, beep: Beep):
        """Set beep."""
        self.beep = beep

    def set_language(self, language: str):
        """Set language."""
        self.language = language

    def set_capital(self, capital: bool):
        """Set capital letters."""
        self.capital = capital

    def capital_text(self, text: Dgt.DISPLAY_TEXT) -> Dgt.DISPLAY_TEXT:
        """Apply capitalization and the display-specific length limits."""
        if self.capital:
            text.web_text = text.web_text.upper()
            text.medium_text = text.medium_text.upper()
            text.large_text = text.large_text.upper()
        text.web_text = text.web_text[:38]
        text.large_text = text.large_text[:11]
        text.medium_text = text.medium_text[:8]
        text.small_text = text.small_text[:6]
        return text

    def set_notation(self, notation: bool):
        """Set notation."""
        self.notation = notation

    def text(self, str_code: str, msg="", devs=None):
        """Return standard text for clock display."""
        if devs is None:  # prevent W0102 error
            devs = {"ser", "i2c", "web"}
        entxt = detxt = nltxt = frtxt = estxt = ittxt = None  # error case

        (code, text_id) = str_code.split("_", 1)
        if code[0] == "B":
            beep = self.bl(BeepLevel.BUTTON)
        elif code[0] == "N":
            beep = self.bl(BeepLevel.NO)
        elif code[0] == "Y":
            beep = self.bl(BeepLevel.YES)
        elif code[0] == "K":
            beep = self.bl(BeepLevel.OKAY)
        elif code[0] == "C":
            beep = self.bl(BeepLevel.CONFIG)
        elif code[0] == "M":
            beep = self.bl(BeepLevel.MAP)
        else:
            beep = False
        maxtime = int(code[1:]) / 10
        wait = False

        if text_id == "mode_external_menu":
            text_id, msg = "default", "External"
        if text_id == "default":
            entxt = Dgt.DISPLAY_TEXT(
                web_text=msg[:38],
                large_text=msg[:11],
                medium_text=msg[:8],
                small_text=msg[:6],
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "onlineuser":
            l_len = len(msg) - 1
            l_msg = msg[:l_len]
            msg = l_msg.ljust(11, " ")
            entxt = Dgt.DISPLAY_TEXT(
                web_text=msg[:38],
                large_text=msg[:11],
                medium_text=msg[:8],
                small_text=msg[:6],
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "pgngame_end":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="End of Game",
                large_text="End of Game",
                medium_text="Game End",
                small_text="ended ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Partie Ende",
                large_text="Partie Ende",
                medium_text="Par.Ende",
                small_text="P.Ende",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij afgelopen",
                large_text="Party Einde",
                medium_text="Par.Eind",
                small_text="P.Eind",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Fine partita",
                large_text="Fine partit",
                medium_text="Fine par",
                small_text="F.part",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Fin de la partida",
                large_text="Fin partida",
                medium_text="Fin part",
                small_text="fin   ",
            )
            frtxt = entxt
        if text_id == "timecontrol_check":
            if "TC" == msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Time Control",
                    large_text="TimeControl",
                    medium_text="TimeCtrl",
                    small_text="timeco",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Zeitkontrolle",
                    large_text="Zeitkontrl.",
                    medium_text="Zeitkon.",
                    small_text="Z.Kont",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Tijdcontrole",
                    large_text="Tydcontrole",
                    medium_text="Tydcontr",
                    small_text="T.Cont",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Controllo del tempo",
                    large_text="Contr.Tempo",
                    medium_text="Con.Temp",
                    small_text="C.Temp",
                )
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Control de tiempo",
                    large_text="Ctrl.Tiempo",
                    medium_text="CtrlTiem",
                    small_text="C.Tiem",
                )
            elif "M" == msg[0]:
                l_msg = msg[1:] + "min"
                l_msg = l_msg.ljust(11, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=l_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=l_msg[:8],
                    small_text=l_msg[:6],
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
            elif "A" == msg[0]:
                l_msg = "Add " + msg[1:]
                l_msg = l_msg.ljust(11, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=l_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=l_msg[:8],
                    small_text=l_msg[:6],
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
            else:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=msg[:38],
                    large_text=msg[:11],
                    medium_text=msg[:8],
                    small_text=msg[:6],
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
        if text_id == "okpicocomment":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Comment ok",
                large_text="Comment ok ",
                medium_text="Comm ok ",
                small_text="com ok",
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Commentaar ok",
                large_text="Comment ok ",
                medium_text="Comm ok ",
                small_text="com ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Commenti ok",
                large_text="Commenti ok",
                medium_text="Comm. ok",
                small_text="Com ok",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentario ok",
                large_text="Coment ok ",
                medium_text="Com ok ",
                small_text="c ok ",
            )
        if text_id == "picowatcher":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Watcher",
                large_text="PicoWatcher",
                medium_text="Watcher ",
                small_text="watchr",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Vigilante",
                large_text="PicoVigila",
                medium_text="Vigila ",
                small_text="vigila",
            )
            ittxt = entxt
        if text_id == "okpicowatcher":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher ok",
                large_text="Watcher ok ",
                medium_text="Watch ok",
                small_text="w: ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Watcher ok",
                large_text="Watcher ok ",
                medium_text="Watch.ok",
                small_text="w: ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Vigilante ok",
                large_text="Vigi ok  ",
                medium_text="Vig ok ",
                small_text="v ok ",
            )
        if text_id == "picowatcher_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher on",
                large_text="Watcher on ",
                medium_text="Watch on",
                small_text="w on  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher ein",
                large_text="Watcher ein",
                medium_text="Watc ein",
                small_text="w ein ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher aan",
                large_text="Watcher aan",
                medium_text="Watc aan",
                small_text="w aan ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Watcher: Attiva",
                large_text="Watcher si",
                medium_text="Watch si",
                small_text="W: si ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Vigilante: sí",
                large_text="Vigi sí  ",
                medium_text="Vig si ",
                small_text="v si ",
            )
        if text_id == "picowatcher_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher off",
                large_text="Watcher off",
                medium_text="Watchoff",
                small_text="w  off",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Watcher aus",
                medium_text="Watchaus",
                small_text="w  aus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Watcher uit",
                large_text="Watcher uit",
                medium_text="Watchuit",
                small_text="w  uit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Watcher: Disattiva",
                large_text="Watcher no ",
                medium_text="Watch no",
                small_text="W:no  ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Vigilante: no",
                large_text="Vigi no  ",
                medium_text="Vig no ",
                small_text="v no ",
            )
        if text_id == "picocoach":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Coach",
                large_text="Pico Coach ",
                medium_text="PCoach  ",
                small_text="Pcoach",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Entrenador",
                large_text="PicoCoach ",
                medium_text="Entrenad",
                small_text="coach",
            )
            ittxt = entxt
        if text_id == "okpicocoach":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Coach ok",
                large_text="Coach ok   ",
                medium_text="Coach ok",
                small_text="c ok  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Coach ok",
                large_text="Coach ok   ",
                medium_text="Coach ok",
                small_text="c ok  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Coach ok",
                large_text="Coach ok   ",
                medium_text="Coach ok",
                small_text="C ok  ",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador ok",
                large_text="Coach ok  ",
                medium_text="Entr ok",
                small_text="c ok ",
            )
        if text_id == "picocoach_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Coach on  ",
                medium_text="Coach on",
                small_text="c on  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Coach ein ",
                medium_text="Coach an",
                small_text="c ein ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Coach aan",
                large_text="Coach aan ",
                medium_text="C. aan",
                small_text="c aan ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Coach: Attiva",
                large_text="Coach si  ",
                medium_text="Coach si",
                small_text="C si  ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador: sí",
                large_text="Coach sí ",
                medium_text="Entr si",
                small_text="c si ",
            )
        if text_id == "picocoach_lift":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Coach on (lift piece)",
                large_text="Coach lift",
                medium_text="Coach li",
                small_text="c on  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Coach an (Figur heben)",
                large_text="Coach heben",
                medium_text="Coach an",
                small_text="c ein ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Coach aan (stuk optillen)",
                large_text="Coach aan ",
                medium_text="C. aan",
                small_text="c aan ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Coach (Attiva con il Re)",
                large_text="Coach Pezzi",
                medium_text="CocPz si",
                small_text="CPz si",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador (levanta pieza)",
                large_text="Levanta pz",
                medium_text="Lev pz ",
                small_text="levpz",
            )
        if text_id == "picocoach_brain":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Coach Brain (auto-hint)",
                large_text="Coach Brain",
                medium_text="CoachBrn",
                small_text="c brn ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Coach Brain (Auto-Hinweis)",
                large_text="Coach Brain",
                medium_text="CoachBrn",
                small_text="c brn ",
            )
            nltxt = entxt
            ittxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador Brain (pista auto)",
                large_text="Coach Brain",
                medium_text="CoachBrn",
                small_text="c brn ",
            )
        if text_id == "picocoach_hand":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Coach Hand (lift any piece)",
                large_text="Coach Hand ",
                medium_text="CoachHnd",
                small_text="c hnd ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Coach Hand (Figur heben)",
                large_text="Coach Hand ",
                medium_text="CoachHnd",
                small_text="c hnd ",
            )
            nltxt = entxt
            ittxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador Hand (levanta pieza)",
                large_text="Coach Hand ",
                medium_text="CoachHnd",
                small_text="c hnd ",
            )
        if text_id == "picocoach_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Coach off  ",
                medium_text="Coachoff",
                small_text="c  off",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Coach aus  ",
                medium_text="Coachaus",
                small_text="c  aus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Coach uit  ",
                medium_text="Coachuit",
                small_text="c  uit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Coach: Disattiva",
                large_text="Coach no",
                medium_text="Coach no",
                small_text="Coc no",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Entrenador: no",
                large_text="Coach no  ",
                medium_text="Entr no",
                small_text="c no ",
            )
        if text_id == "okpicotutor":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="PicoTutor",
                large_text="PicTutor ok",
                medium_text="Tutor ok",
                small_text="tut ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Tutor ok",
                large_text="PicTutor ok",
                medium_text="Tutor ok",
                small_text="Tut ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Tutor ok",
                large_text="Tutor ok ",
                medium_text="Tutor ok",
                small_text="tutok",
            )
        if text_id == "picoexplorer":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorer",
                large_text="Pico Explr",
                medium_text="Explorer",
                small_text="explor",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Explorador ok",
                large_text="Explor ok",
                medium_text="Expl ok",
                small_text="exok ",
            )
            ittxt = entxt
        if text_id == "picoexplorer_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Explorer on",
                medium_text="Expl on ",
                small_text="ex on ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Explorer ein",
                large_text="Explorerein",
                medium_text="Expl ein",
                small_text="ex ein",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Explorer aan",
                large_text="Explor. aan",
                medium_text="Expl aan",
                small_text="ex aan",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorer: Attiva",
                large_text="Explorer si",
                medium_text="Expl si ",
                small_text="Exp si",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Explorador: sí",
                large_text="Explor sí",
                medium_text="Expl si",
                small_text="ex si",
            )
        if text_id == "picoexplorer_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Explorer off",
                large_text="Exploreroff",
                medium_text="Expl off",
                small_text="ex off",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Explorer aus",
                large_text="Exploreraus",
                medium_text="Expl aus",
                small_text="ex aus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Expl uit",
                medium_text="Expl uit",
                small_text="ex uit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorer: Disattiva",
                large_text="Explorer no",
                medium_text="Expl  no",
                small_text="Exp no",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Explorador: no",
                large_text="Explor no",
                medium_text="Expl no",
                small_text="ex no",
            )
        if text_id == "okpicoexplorer":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Explorer ok",
                medium_text="Expl ok ",
                small_text="exp ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorer ok",
                large_text="Explorer ok",
                medium_text="Expl ok ",
                small_text="Exp ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "position_fail":
            beep = False
            if "clear" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=msg,
                    large_text=msg,
                    medium_text=msg,
                    small_text="clr " + msg[-2:],
                )
                text_de_w = "Entferne die Figur von " + msg[-2:]
                text_de = "Leere " + msg[-2:]
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=text_de_w,
                    large_text=text_de,
                    medium_text=text_de,
                    small_text="leer" + msg[-2:],
                )
                text_nl_w = "Verwijder het stuk van " + msg[-2:]
                text_nl = "verwi " + msg[-2:]
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=text_nl_w,
                    large_text=text_nl,
                    medium_text=text_nl,
                    small_text="vrw " + msg[-2:],
                )
                text_it_w = "Rimuovi il pezzo da " + msg[-2:]
                text_it = "Svuota " + msg[-2:]
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=text_it_w,
                    large_text=text_it,
                    medium_text="Svuot " + msg[-2:],
                    small_text="svu " + msg[-2:],
                )
                frtxt = entxt
                casilla = msg[-2:]
                texto = "Quita la pieza de " + casilla
                estxt = Dgt.DISPLAY_TEXT(
                    web_text=texto,
                    large_text=("Quita " + casilla).ljust(11)[:11],
                    medium_text=("Quita " + casilla).ljust(8)[:8],
                    small_text=casilla,
                )
            elif "put" in msg:
                piece = msg[4]
                if piece.islower():
                    piece_en = "b " + piece.upper()
                    if piece == "q":
                        piece_de = "s D"
                        piece_nl = "z D"
                        piece_it = "n D"
                    elif piece == "r":
                        piece_de = "s T"
                        piece_nl = "z T"
                        piece_it = "n T"
                    elif piece == "b":
                        piece_de = "s L"
                        piece_nl = "z L"
                        piece_it = "n A"
                    elif piece == "n":
                        piece_de = "s S"
                        piece_nl = "z P"
                        piece_it = "n C"
                    elif piece == "p":
                        piece_de = "s B"
                        piece_nl = "z p"
                        piece_it = "n P"
                    elif piece == "k":
                        piece_de = "s K"
                        piece_nl = "z K"
                        piece_it = "n R"
                    else:
                        piece_de = "s?"
                        piece_nl = "z?"
                        piece_it = "n?"
                else:
                    piece_en = "w " + piece.upper()
                    if piece == "Q":
                        piece_de = "w D"
                        piece_nl = "w D"
                        piece_it = "b D"
                    elif piece == "R":
                        piece_de = "w T"
                        piece_nl = "w T"
                        piece_it = "b T"
                    elif piece == "B":
                        piece_de = "w L"
                        piece_nl = "w L"
                        piece_it = "b A"
                    elif piece == "N":
                        piece_de = "w S"
                        piece_nl = "w P"
                        piece_it = "b C"
                    elif piece == "P":
                        piece_de = "w B"
                        piece_nl = "w p"
                        piece_it = "b P"
                    elif piece == "K":
                        piece_de = "w K"
                        piece_nl = "w K"
                        piece_it = "b R"
                    else:
                        piece_de = "w?"
                        piece_nl = "w?"
                        piece_it = "b?"
                text_de_m = piece_de + msg[-2:]
                text_de = "setze " + text_de_m
                text_en_m = piece_en + msg[-2:]
                text_en = "put " + text_en_m
                text_it_m = piece_it + msg[-2:]
                text_it = "Metti " + text_it_m
                text_nl_m = piece_nl + msg[-2:]
                text_nl = "zet " + text_nl_m
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=text_en,
                    large_text=text_en,
                    medium_text=text_en_m,
                    small_text=text_en_m,
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=text_it,
                    large_text=text_it,
                    medium_text=text_it_m,
                    small_text=text_it_m,
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=text_de,
                    large_text=text_de,
                    medium_text=text_de_m,
                    small_text=text_de_m,
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=text_nl,
                    large_text=text_nl,
                    medium_text=text_nl_m,
                    small_text=text_nl_m,
                )
                frtxt = entxt
                casilla = msg[-2:]
                pieza = msg[4].upper()
                texto = "Pon " + pieza + " en " + casilla
                estxt = Dgt.DISPLAY_TEXT(
                    web_text=texto,
                    large_text=("Pon " + pieza + " " + casilla).ljust(11)[:11],
                    medium_text=("Pon " + pieza + " " + casilla).ljust(8)[:8],
                    small_text=pieza + casilla,
                )
        if text_id == "picotutor_msg":
            if msg == "POSOK":
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="Position ok",
                    medium_text="Posit ok",
                    small_text="POS ok",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Posizione ok",
                    large_text="Posizion ok",
                    medium_text="Posiz ok",
                    small_text="POS ok",
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Posición correcta",
                    large_text="Posic ok ",
                    medium_text="Pos ok ",
                    small_text="posok",
                )
            elif msg == "ACTIVE":
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor on",
                    large_text="PicTutor on",
                    medium_text="Tutor on",
                    small_text="tut.on",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor an",
                    large_text="PicTutor an",
                    medium_text="Tutor an",
                    small_text="tut.an",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="PicoTutor aan",
                    large_text="PicTut. aan",
                    medium_text="Tut. aan",
                    small_text="tut.an",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor attivato",
                    large_text="PicTutor si",
                    medium_text="Tutor si",
                    small_text="Tut.si",
                )
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor activado",
                    large_text="Tutor on ",
                    medium_text="Tut on ",
                    small_text="tuton",
                )
            elif "PICMATE" in msg:
                msg_list = msg.split("_")
                l_msg = "Mate in " + msg_list[1]
                m_msg = "Mate " + msg_list[1]
                s_msg = "Mate" + msg_list[1]
                l_msgd = "Matt in " + msg_list[1]
                m_msgd = "Matt " + msg_list[1]
                s_msgd = "Matt" + msg_list[1]
                l_msgn = "Mat in " + msg_list[1]
                m_msgn = "Mat " + msg_list[1]
                s_msgn = "Mat " + msg_list[1]
                l_msgi = "Matto in " + msg_list[1]
                m_msgi = "Mat " + msg_list[1]
                s_msgi = "Mat " + msg_list[1]
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msg,
                    medium_text=m_msg,
                    small_text=s_msg,
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgd,
                    medium_text=m_msgd,
                    small_text=s_msgd,
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgn,
                    medium_text=m_msgn,
                    small_text=s_msgn,
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgi,
                    medium_text=m_msgi,
                    small_text=s_msgi,
                )
                frtxt = entxt
                estxt = entxt
            elif "USRMATE" in msg:
                msg_list = msg.split("_")
                l_msg = "Mate in " + msg_list[1]
                m_msg = "Mate " + msg_list[1]
                s_msg = "Mate" + msg_list[1]
                l_msgd = "Matt in " + msg_list[1]
                m_msgd = "Matt " + msg_list[1]
                s_msgd = "Matt" + msg_list[1]
                l_msgn = "Mat in " + msg_list[1]
                m_msgn = "Mat " + msg_list[1]
                s_msgn = "Mat " + msg_list[1]
                l_msgi = "Matto in " + msg_list[1]
                m_msgi = "Mat " + msg_list[1]
                s_msgi = "Mat " + msg_list[1]
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msg,
                    medium_text=m_msg,
                    small_text=s_msg,
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgd,
                    medium_text=m_msgd,
                    small_text=s_msgd,
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgn,
                    medium_text=m_msgn,
                    small_text=s_msgn,
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=l_msgi,
                    medium_text=m_msgi,
                    small_text=s_msgi,
                )
                frtxt = entxt
                estxt = entxt
            elif msg == "ANALYSIS":
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor",
                    large_text="Pico Tutor",
                    medium_text="PicTutor",
                    small_text="PTutor",
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Pico Tutor (análisis)",
                    large_text="Tutor anal",
                    medium_text="Analisis",
                    small_text="anal ",
                )
                ittxt = entxt
            elif msg == "NOEVAL":
                # Coach was asked for an evaluation but Tutor has no result yet
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="No analysis yet",
                    large_text="No analysis",
                    medium_text="NoAnalys",
                    small_text="noanal",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Noch keine Analyse",
                    large_text="KeineAnalys",
                    medium_text="keineAna",
                    small_text="k.anal",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Nog geen analyse",
                    large_text="Geen analys",
                    medium_text="geen ana",
                    small_text="g.anal",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Pas encore d'analyse",
                    large_text="Pas analyse",
                    medium_text="pas anal",
                    small_text="p.anal",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Aún sin análisis",
                    large_text="Sin analis.",
                    medium_text="sin anal",
                    small_text="s.anal",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Nessuna analisi",
                    large_text="No analisi",
                    medium_text="noanalis",
                    small_text="noanal",
                )
            elif "BRAIN_WRONG" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Brain: wrong piece!",
                    large_text="WrongPiece!",
                    medium_text="WrongPc!",
                    small_text="wrng! ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Brain: falsche Figur!",
                    large_text="Falsch Fgr!",
                    medium_text="FalschFg",
                    small_text="falsch",
                )
                nltxt = entxt
                ittxt = entxt
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Brain: ¡pieza incorrecta!",
                    large_text="PiezaWrong!",
                    medium_text="PzWrong!",
                    small_text="pzwrng",
                )
            elif "BRAIN_NOPIECE" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Brain: no piece available",
                    large_text="No piece   ",
                    medium_text="NoPiece ",
                    small_text="nopce ",
                )
                detxt = entxt
                nltxt = entxt
                ittxt = entxt
                frtxt = entxt
                estxt = entxt
            elif "BRAIN_PAWN" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a pawn move",
                    large_text="Play Pawn  ",
                    medium_text="Pawn    ",
                    small_text="pawn  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Bauernzug",
                    large_text="Bauernzug  ",
                    medium_text="Bauer   ",
                    small_text="bauer ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een pionzet",
                    large_text="Zet pion   ",
                    medium_text="Pion    ",
                    small_text="pion  ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un pion",
                    large_text="Jouez Pion ",
                    medium_text="Pion    ",
                    small_text="pion  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un pedone",
                    large_text="Muovi Ped. ",
                    medium_text="Pedone  ",
                    small_text="pedone",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un peón",
                    large_text="Juega Peon ",
                    medium_text="Peon    ",
                    small_text="peon  ",
                )
            elif "BRAIN_KNIGHT" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a knight move",
                    large_text="Play Knight",
                    medium_text="Knight  ",
                    small_text="knight",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Springerzug",
                    large_text="Springerzug",
                    medium_text="Springer",
                    small_text="sprng ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een paardzet",
                    large_text="Zet paard  ",
                    medium_text="Paard   ",
                    small_text="paard ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un cavalier",
                    large_text="Jouez Cav. ",
                    medium_text="Cavalier",
                    small_text="caval ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un cavallo",
                    large_text="Muovi Cav. ",
                    medium_text="Cavallo ",
                    small_text="cavall",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un caballo",
                    large_text="Juega Cab. ",
                    medium_text="Caballo ",
                    small_text="caball",
                )
            elif "BRAIN_BISHOP" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a bishop move",
                    large_text="Play Bishop",
                    medium_text="Bishop  ",
                    small_text="bishop",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Läuferzug",
                    large_text="Lauferzug  ",
                    medium_text="Laufer  ",
                    small_text="laufer",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een loperzet",
                    large_text="Zet loper  ",
                    medium_text="Loper   ",
                    small_text="loper ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un fou",
                    large_text="Jouez Fou  ",
                    medium_text="Fou     ",
                    small_text="fou   ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un alfiere",
                    large_text="Muovi Alf. ",
                    medium_text="Alfiere ",
                    small_text="alfier",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un alfil",
                    large_text="Juega Alfil",
                    medium_text="Alfil   ",
                    small_text="alfil ",
                )
            elif "BRAIN_ROOK" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a rook move",
                    large_text="Play Rook  ",
                    medium_text="Rook    ",
                    small_text="rook  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Turmzug",
                    large_text="Turmzug    ",
                    medium_text="Turm    ",
                    small_text="turm  ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een torenzet",
                    large_text="Zet toren  ",
                    medium_text="Toren   ",
                    small_text="toren ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez une tour",
                    large_text="Jouez Tour ",
                    medium_text="Tour    ",
                    small_text="tour  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi una torre",
                    large_text="Muovi Torre",
                    medium_text="Torre   ",
                    small_text="torre ",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega una torre",
                    large_text="Juega Torre",
                    medium_text="Torre   ",
                    small_text="torre ",
                )
            elif "BRAIN_QUEEN" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a queen move",
                    large_text="Play Queen ",
                    medium_text="Queen   ",
                    small_text="queen ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Damenzug",
                    large_text="Damenzug   ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een damezet",
                    large_text="Zet dame   ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez la dame",
                    large_text="Jouez Dame ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi la regina",
                    large_text="Muovi Reg. ",
                    medium_text="Regina  ",
                    small_text="regina",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega la dama",
                    large_text="Juega Dama ",
                    medium_text="Dama    ",
                    small_text="dama  ",
                )
            elif "BRAIN_KING" in msg:
                beep = False
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a king move",
                    large_text="Play King  ",
                    medium_text="King    ",
                    small_text="king  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Königszug",
                    large_text="Koenigszug ",
                    medium_text="Koenig  ",
                    small_text="koenig",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een koningszet",
                    large_text="Zet koning ",
                    medium_text="Koning  ",
                    small_text="koning",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez le roi",
                    large_text="Jouez Roi  ",
                    medium_text="Roi     ",
                    small_text="roi   ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi il re",
                    large_text="Muovi Re   ",
                    medium_text="Re      ",
                    small_text="re    ",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega el rey",
                    large_text="Juega Rey  ",
                    medium_text="Rey     ",
                    small_text="rey   ",
                )
            elif "HAND_PAWN" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a pawn move",
                    large_text="Pawn       ",
                    medium_text="Pawn    ",
                    small_text="pawn  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Bauernzug",
                    large_text="Bauer      ",
                    medium_text="Bauer   ",
                    small_text="bauer ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een pionzet",
                    large_text="Pion       ",
                    medium_text="Pion    ",
                    small_text="pion  ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un pion",
                    large_text="Pion       ",
                    medium_text="Pion    ",
                    small_text="pion  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un pedone",
                    large_text="Pedone     ",
                    medium_text="Pedone  ",
                    small_text="pedone",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un peón",
                    large_text="Peon       ",
                    medium_text="Peon    ",
                    small_text="peon  ",
                )
            elif "HAND_KNIGHT" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a knight move",
                    large_text="Knight     ",
                    medium_text="Knight  ",
                    small_text="knight",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Springerzug",
                    large_text="Springer   ",
                    medium_text="Springer",
                    small_text="sprng ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een paardzet",
                    large_text="Paard      ",
                    medium_text="Paard   ",
                    small_text="paard ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un cavalier",
                    large_text="Cavalier   ",
                    medium_text="Cavalier",
                    small_text="caval ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un cavallo",
                    large_text="Cavallo    ",
                    medium_text="Cavallo ",
                    small_text="cavall",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un caballo",
                    large_text="Caballo    ",
                    medium_text="Caballo ",
                    small_text="caball",
                )
            elif "HAND_BISHOP" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a bishop move",
                    large_text="Bishop     ",
                    medium_text="Bishop  ",
                    small_text="bishop",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Läuferzug",
                    large_text="Laufer     ",
                    medium_text="Laufer  ",
                    small_text="laufer",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een loperzet",
                    large_text="Loper      ",
                    medium_text="Loper   ",
                    small_text="loper ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez un fou",
                    large_text="Fou        ",
                    medium_text="Fou     ",
                    small_text="fou   ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi un alfiere",
                    large_text="Alfiere    ",
                    medium_text="Alfiere ",
                    small_text="alfier",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega un alfil",
                    large_text="Alfil      ",
                    medium_text="Alfil   ",
                    small_text="alfil ",
                )
            elif "HAND_ROOK" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a rook move",
                    large_text="Rook       ",
                    medium_text="Rook    ",
                    small_text="rook  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Turmzug",
                    large_text="Turm       ",
                    medium_text="Turm    ",
                    small_text="turm  ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een torenzet",
                    large_text="Toren      ",
                    medium_text="Toren   ",
                    small_text="toren ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez une tour",
                    large_text="Tour       ",
                    medium_text="Tour    ",
                    small_text="tour  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi una torre",
                    large_text="Torre      ",
                    medium_text="Torre   ",
                    small_text="torre ",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega una torre",
                    large_text="Torre      ",
                    medium_text="Torre   ",
                    small_text="torre ",
                )
            elif "HAND_QUEEN" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a queen move",
                    large_text="Queen      ",
                    medium_text="Queen   ",
                    small_text="queen ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Damenzug",
                    large_text="Dame       ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een damezet",
                    large_text="Dame       ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez la dame",
                    large_text="Dame       ",
                    medium_text="Dame    ",
                    small_text="dame  ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi la regina",
                    large_text="Regina     ",
                    medium_text="Regina  ",
                    small_text="regina",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega la dama",
                    large_text="Dama       ",
                    medium_text="Dama    ",
                    small_text="dama  ",
                )
            elif "HAND_KING" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Play a king move",
                    large_text="King       ",
                    medium_text="King    ",
                    small_text="king  ",
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="Spiele Königszug",
                    large_text="Koenig     ",
                    medium_text="Koenig  ",
                    small_text="koenig",
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text="Speel een koningszet",
                    large_text="Koning     ",
                    medium_text="Koning  ",
                    small_text="koning",
                )
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="Jouez le roi",
                    large_text="Roi        ",
                    medium_text="Roi     ",
                    small_text="roi   ",
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="Muovi il re",
                    large_text="Re         ",
                    medium_text="Re      ",
                    small_text="re    ",
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Juega el rey",
                    large_text="Rey        ",
                    medium_text="Rey     ",
                    small_text="rey   ",
                )
            elif "HAND_NOPIECE" in msg:
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="Hand: no move for this piece type",
                    large_text="No move    ",
                    medium_text="No move ",
                    small_text="nomove",
                )
                detxt = entxt
                nltxt = entxt
                ittxt = entxt
                frtxt = entxt
                estxt = entxt
            elif "HINT" in msg:
                beep = False
                w_msg = "hint move: " + msg[4:]
                w_msg_i = "Suggerimento: " + msg[4:]
                l_msg = "hint " + msg[4:]
                l_msg = l_msg.ljust(11, " ")
                l_move_g = msg[4:]
                l_move_i = msg[4:]
                l_move_g = l_move_g.replace("N", "S")
                l_move_g = l_move_g.replace("Q", "D")
                l_move_g = l_move_g.replace("R", "T")
                l_move_g = l_move_g.replace("B", "L")
                l_move_g = l_move_g.replace("P", "B")
                l_move_i = l_move_i.replace("N", "C")
                l_move_i = l_move_i.replace("Q", "D")
                l_move_i = l_move_i.replace("R", "T")
                l_move_i = l_move_i.replace("B", "A")
                l_move_i = l_move_i.replace("K", "R")
                l_move_i = l_move_i.replace("P", "P")
                l_msg_g = "Tipp: " + l_move_g
                l_msg_g = l_msg_g.ljust(11, " ")
                l_msg_i = "Sugg: " + l_move_i
                l_msg_i = l_msg_i.ljust(11, " ")
                m_move_g = msg[4:]
                m_move_i = msg[4:]
                m_move_g = l_move_g.replace("N", "S")
                m_move_g = l_move_g.replace("Q", "D")
                m_move_g = l_move_g.replace("R", "T")
                m_move_g = l_move_g.replace("B", "L")
                m_move_g = l_move_g.replace("P", "B")
                m_move_i = l_move_i.replace("N", "C")
                m_move_i = l_move_i.replace("Q", "D")
                m_move_i = l_move_i.replace("R", "T")
                m_move_i = l_move_i.replace("B", "A")
                m_move_i = l_move_i.replace("K", "R")
                m_move_i = l_move_i.replace("P", "P")
                l_move_nl = msg[4:]
                l_move_nl = l_move_nl.replace("N", "P")
                l_move_nl = l_move_nl.replace("Q", "D")
                l_move_nl = l_move_nl.replace("R", "T")
                l_move_nl = l_move_nl.replace("B", "L")
                w_msg_nl = "hint: " + l_move_nl
                l_msg_nl = "hnt: " + l_move_nl
                l_msg_nl = l_msg_nl.ljust(11, " ")
                m_move_nl = l_move_nl
                if len(msg[4:]) > 4:
                    m_msg = "hnt" + msg[4:]
                    m_msg_g = "Tip" + m_move_g
                    m_msg_i = "Sug" + m_move_i
                    m_msg_nl = "hnt" + m_move_nl
                elif len(msg[4:]) > 3:
                    m_msg = "hint" + msg[4:]
                    m_msg_g = "Tipp" + m_move_g
                    m_msg_i = "Sugg" + m_move_i
                    m_msg_nl = "hint" + m_move_nl
                else:
                    m_msg = "hint " + msg[4:]
                    m_msg_g = "Tipp " + m_move_g
                    m_msg_i = "Sugg " + m_move_i
                    m_msg_nl = "hint " + m_move_nl
                m_msg = m_msg.ljust(8, " ")
                m_msg_g = m_msg_g.ljust(8, " ")
                m_msg_i = m_msg_i.ljust(8, " ")
                m_msg_nl = m_msg_nl.ljust(8, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=m_msg[:8],
                    small_text=m_msg[:6],
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=l_msg_g[:38],
                    large_text=l_msg_g[:11],
                    medium_text=m_msg_g[:8],
                    small_text=m_msg_g[:6],
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_nl[:38],
                    large_text=l_msg_nl[:11],
                    medium_text=m_msg_nl[:8],
                    small_text=m_msg_nl[:6],
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=l_msg_i[:38],
                    large_text=l_msg_i[:11],
                    medium_text=m_msg_i[:8],
                    small_text=m_msg_i[:6],
                )
                frtxt = entxt
                estxt = entxt
            elif "THREAT" in msg:
                beep = False
                if len(msg[6:]) > 4:
                    l_msg = "threat" + msg[6:]
                    m_msg = "tht" + msg[6:]
                elif len(msg[6:]) > 3:
                    l_msg = "threat " + msg[6:]
                    m_msg = "thrt" + msg[6:]
                else:
                    l_msg = "threat " + msg[6:]
                    m_msg = "thrt " + msg[6:]
                w_msg = "threat: " + msg[6:]
                l_msg = l_msg.ljust(11, " ")
                m_msg = m_msg.ljust(8, " ")
                l_move_g = msg[6:]
                l_move_i = msg[6:]
                l_move_g = l_move_g.replace("N", "S")
                l_move_g = l_move_g.replace("Q", "D")
                l_move_g = l_move_g.replace("R", "T")
                l_move_g = l_move_g.replace("B", "L")
                l_move_g = l_move_g.replace("P", "B")
                l_move_i = l_move_i.replace("N", "C")
                l_move_i = l_move_i.replace("Q", "D")
                l_move_i = l_move_i.replace("R", "T")
                l_move_i = l_move_i.replace("B", "A")
                l_move_i = l_move_i.replace("K", "R")
                l_move_i = l_move_i.replace("P", "P")
                m_move_g = msg[6:]
                m_move_i = msg[6:]
                m_move_g = m_move_g.replace("N", "S")
                m_move_g = m_move_g.replace("Q", "D")
                m_move_g = m_move_g.replace("R", "T")
                m_move_g = m_move_g.replace("B", "L")
                m_move_g = m_move_g.replace("P", "B")
                m_move_i = m_move_i.replace("N", "C")
                m_move_i = m_move_i.replace("Q", "D")
                m_move_i = m_move_i.replace("R", "T")
                m_move_i = m_move_i.replace("B", "A")
                m_move_i = m_move_i.replace("K", "R")
                m_move_i = m_move_i.replace("P", "P")
                l_move_nl = msg[6:]
                l_move_nl = l_move_nl.replace("N", "P")
                l_move_nl = l_move_nl.replace("Q", "D")
                l_move_nl = l_move_nl.replace("R", "T")
                l_move_nl = l_move_nl.replace("B", "L")
                m_move_nl = msg[6:]
                m_move_nl = m_move_nl.replace("N", "P")
                m_move_nl = m_move_nl.replace("Q", "D")
                m_move_nl = m_move_nl.replace("R", "T")
                m_move_nl = m_move_nl.replace("B", "L")
                if len(msg[6:]) > 5:
                    l_msg_g = "droht" + l_move_g
                    l_msg_i = "Minac" + l_move_i
                    l_msg_nl = "dreigt" + l_move_nl
                else:
                    l_msg_g = "droht " + l_move_g
                    l_msg_i = "Minac " + l_move_i
                    l_msg_nl = "dreigt" + l_move_nl
                w_msg_g = "Es droht: " + l_move_g
                l_msg_g = l_msg_g.ljust(11, " ")
                m_msg_g = m_move_g
                m_msg_g = m_msg_g.ljust(8, " ")
                w_msg_i = "Minaccia: " + l_move_i
                l_msg_i = l_msg_i.ljust(11, " ")
                m_msg_i = m_move_i
                m_msg_i = m_msg_i.ljust(8, " ")
                w_msg_nl = "Er dreigt: " + l_move_nl
                l_msg_nl = l_msg_nl.ljust(11, " ")
                m_msg_nl = m_move_nl
                m_msg_nl = m_msg_nl.ljust(8, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=m_msg[:8],
                    small_text=m_msg[:6],
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_g[:38],
                    large_text=l_msg_g[:11],
                    medium_text=m_msg_g[:8],
                    small_text=m_msg_g[:6],
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_i[:38],
                    large_text=l_msg_i[:11],
                    medium_text=m_msg_i[:8],
                    small_text=m_msg_i[:6],
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_nl[:38],
                    large_text=l_msg_nl[:11],
                    medium_text=m_msg_nl[:8],
                    small_text=m_msg_nl[:6],
                )
                frtxt = entxt
                move = msg[6:]
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Amenaza: " + move,
                    large_text="Amen " + move,
                    medium_text="A" + move,
                    small_text="amn " + move[:2],
                )
            elif "BEST" in msg:
                beep = False
                w_msg = "hint move: " + msg[4:]
                l_msg = "hint " + msg[4:]
                l_msg = l_msg.ljust(11, " ")
                l_move_g = msg[4:]
                l_move_i = msg[4:]
                l_move_g = l_move_g.replace("N", "S")
                l_move_g = l_move_g.replace("Q", "D")
                l_move_g = l_move_g.replace("R", "T")
                l_move_g = l_move_g.replace("B", "L")
                l_move_g = l_move_g.replace("P", "B")
                l_move_i = l_move_i.replace("N", "C")
                l_move_i = l_move_i.replace("Q", "D")
                l_move_i = l_move_i.replace("R", "T")
                l_move_i = l_move_i.replace("B", "A")
                l_move_i = l_move_i.replace("K", "R")
                l_move_i = l_move_i.replace("P", "P")
                w_msg_g = "Tipp: " + l_move_g
                l_msg_g = "Tipp " + l_move_g
                l_msg_g = l_msg_g.ljust(11, " ")
                w_msg_i = "Suggerimento: " + l_move_i
                l_msg_i = "Sugg " + l_move_i
                l_msg_i = l_msg_i.ljust(11, " ")
                m_move_g = msg[4:]
                m_move_i = msg[4:]
                m_move_g = m_move_g.replace("N", "S")
                m_move_g = m_move_g.replace("Q", "D")
                m_move_g = m_move_g.replace("R", "T")
                m_move_g = m_move_g.replace("B", "L")
                m_move_g = m_move_g.replace("P", "B")
                m_move_i = m_move_i.replace("N", "C")
                m_move_i = m_move_i.replace("Q", "D")
                m_move_i = m_move_i.replace("R", "T")
                m_move_i = m_move_i.replace("B", "A")
                m_move_i = m_move_i.replace("K", "R")
                m_move_i = m_move_i.replace("P", "P")
                l_move_nl = msg[4:]
                l_move_nl = l_move_nl.replace("N", "P")
                l_move_nl = l_move_nl.replace("Q", "D")
                l_move_nl = l_move_nl.replace("R", "T")
                l_move_nl = l_move_nl.replace("B", "L")
                w_msg_nl = "hint zet: " + l_move_nl
                l_msg_nl = "hnt " + l_move_nl
                l_msg_nl = l_msg_nl.ljust(11, " ")
                m_move_nl = msg[4:]
                m_move_nl = m_move_nl.replace("N", "P")
                m_move_nl = m_move_nl.replace("Q", "D")
                m_move_nl = m_move_nl.replace("R", "T")
                m_move_nl = m_move_nl.replace("B", "L")
                if len(msg[4:]) > 4:
                    m_msg = "hnt" + msg[4:]
                    m_msg_g = "Tip" + m_move_g
                    m_msg_i = "Sug" + m_move_i
                    m_msg_nl = "hnt" + m_move_nl
                elif len(msg[4:]) > 3:
                    m_msg = "hint" + msg[4:]
                    m_msg_g = "Tipp" + m_move_g
                    m_msg_i = "Sugg" + m_move_i
                    m_msg_nl = "hint" + m_move_nl
                else:
                    m_msg = "hint " + msg[4:]
                    m_msg_g = "Tipp " + m_move_g
                    m_msg_i = "Sugg " + m_move_i
                    m_msg_nl = "hint " + m_move_nl
                m_msg = m_msg.ljust(8, " ")
                m_msg_g = m_msg_g.ljust(8, " ")
                m_msg_i = m_msg_i.ljust(8, " ")
                m_msg_nl = m_msg_nl.ljust(8, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=m_msg[:8],
                    small_text=m_msg[:6],
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_g[:38],
                    large_text=l_msg_g[:11],
                    medium_text=m_msg_g[:8],
                    small_text=m_msg_g[:6],
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_i[:38],
                    large_text=l_msg_i[:11],
                    medium_text=m_msg_i[:8],
                    small_text=m_msg_i[:6],
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_nl[:38],
                    large_text=l_msg_nl[:11],
                    medium_text=m_msg_nl[:8],
                    small_text=m_msg_nl[:6],
                )
                frtxt = entxt
                move = msg[4:]
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Mejor jugada: " + move,
                    large_text="Mejor " + move,
                    medium_text="M" + move,
                    small_text="mej " + move[:2],
                )
            elif "POS" in msg:
                beep = False
                l_msg = "eval " + msg[3:]
                w_msg = "position evaluation: " + msg[3:]
                l_msg = l_msg.ljust(11, " ")
                w_msg_de = "Stellungsbewertung: " + msg[3:]
                l_msg_de = "Wert " + msg[3:]
                l_msg_de = l_msg_de.ljust(11, " ")
                w_msg_it = "Valutazione posizione: " + msg[3:]
                l_msg_it = "Val " + msg[3:]
                l_msg_it = l_msg_it.ljust(11, " ")
                w_msg_nl = "evaluatie: " + msg[3:]
                l_msg_nl = "eval " + msg[3:]
                l_msg_nl = l_msg_nl.ljust(11, " ")
                m_msg = "eval" + msg[3:]
                m_msg = m_msg.ljust(8, " ")
                m_msg_de = "Wert" + msg[3:]
                m_msg_de = m_msg_de.ljust(8, " ")
                m_msg_it = "Val." + msg[3:]
                m_msg_it = m_msg_it.ljust(8, " ")
                m_msg_nl = "eval" + msg[3:]
                m_msg_nl = m_msg_nl.ljust(8, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg[:38],
                    large_text=l_msg[:11],
                    medium_text=m_msg[:8],
                    small_text=m_msg[:6],
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_de[:38],
                    large_text=l_msg_de[:11],
                    medium_text=m_msg_de[:8],
                    small_text=m_msg_de[:6],
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_it[:38],
                    large_text=l_msg_it[:11],
                    medium_text=m_msg_it[:8],
                    small_text=m_msg_it[:6],
                )
                nltxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg_nl[:38],
                    large_text=l_msg_nl[:11],
                    medium_text=m_msg_nl[:8],
                    small_text=m_msg_nl[:6],
                )
                frtxt = entxt
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="Evaluación posición: " + msg[3:],
                    large_text="Eval " + msg[3:],
                    medium_text="Eval " + msg[3:],
                    small_text=msg[3:][:6],
                )
            else:
                w_msg = "Pico Tutor: " + msg[:2]
                l_msg = "PicTutor " + msg[:2]
                l_msg = l_msg.ljust(11, " ")
                m_msg = "Tutor " + msg[:2]
                m_msg = m_msg.ljust(9, " ")
                s_msg = "Tut " + msg[:2]
                s_msg = s_msg.ljust(6, " ")
                entxt = Dgt.DISPLAY_TEXT(
                    web_text=w_msg,
                    large_text=l_msg,
                    medium_text=m_msg,
                    small_text=s_msg,
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
        if text_id == "analysis_score":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Score      ",
                medium_text="Score   ",
                small_text="score ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Wert       ",
                medium_text="Wert    ",
                small_text="Wert  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Valutazione analisi ",
                large_text="Valore     ",
                medium_text="Val.    ",
                small_text="Val.  ",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Puntuación de análisis",
                large_text="Puntuación",
                medium_text="Punt.  ",
                small_text="punt ",
            )
        if text_id == "analysis_depth":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Depth      ",
                medium_text="Depth   ",
                small_text="depth ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Tiefe      ",
                medium_text="Tiefe   ",
                small_text="Tiefe ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Profondità analisi ",
                large_text="Profondita ",
                medium_text="Profond.",
                small_text="Prof. ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Plydiepte",
                large_text="Plydiepte  ",
                medium_text="Ply     ",
                small_text="Ply ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Profundidad de análisis",
                large_text="Profundid",
                medium_text="Profund",
                small_text="prof ",
            )
        if text_id == "login":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="login...   ",
                medium_text="login...",
                small_text="login ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="login...   ",
                medium_text="login...",
                small_text="login ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Login...",
                large_text="Login...   ",
                medium_text="Login...",
                small_text="Login ",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Iniciando sesión",
                large_text="login...   ",
                medium_text="login...",
                small_text="login ",
            )
        if text_id == "serverfailed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Server Error",
                large_text="ServerError",
                medium_text="sevr err",
                small_text="serror",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Server Fehler",
                large_text="ServrFehler",
                medium_text="ServFehl",
                small_text="sFehle",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore del Server",
                large_text="Err. Server",
                medium_text="ErrServr",
                small_text="ServEr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Server Fout",
                large_text="Server Fout",
                medium_text="ServFout",
                small_text="s Fout",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Error de servidor",
                large_text="Err serv.",
                medium_text="ErrServ",
                small_text="serr ",
            )
        if text_id == "userfailed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="login error",
                medium_text="loginerr",
                small_text="lgerr ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="LoginFehler",
                medium_text="LoginFeh",
                small_text="LFehlr",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore di Login",
                large_text="Err. Login",
                medium_text="ErrLogin",
                small_text="LogErr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Login fout",
                medium_text="LoginFou",
                small_text="L fout",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Error de login",
                large_text="login error",
                medium_text="loginerr",
                small_text="lgerr ",
            )
        if text_id == "noopponent":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no opponent",
                medium_text="no oppon",
                small_text="no opp",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="kein Gegner",
                medium_text="kein Geg",
                small_text="k.Gegn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Geen tegenstander",
                large_text="Geen tegens",
                medium_text="geen teg",
                small_text="g.tege",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nessun Avversario",
                large_text="NoAvversari",
                medium_text="No Avver",
                small_text="No Avv",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Sin oponente",
                large_text="Sin rival",
                medium_text="Sin op ",
                small_text="sope ",
            )
        if text_id == "newposition":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="new Position",
                large_text="newPosition",
                medium_text="newPosit",
                small_text="newPos",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="neue Stellung",
                large_text="neue Stelng",
                medium_text="neueStlg",
                small_text="neuStl",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Nieuwe stelling",
                large_text="nwe stell.",
                medium_text="nweStell",
                small_text="nweStl",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nuova Posizione",
                large_text="Nuova Pos. ",
                medium_text="NuovaPos",
                small_text="NuoPos",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nueva posición",
                large_text="Nva Pos   ",
                medium_text="NvaPos ",
                small_text="npos ",
            )
        if text_id == "enginename":
            entxt = Dgt.DISPLAY_TEXT(
                web_text=msg.web_text,
                large_text=msg.large_text,
                medium_text=msg.medium_text,
                small_text=msg.small_text,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "restoregame":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="last game  ",
                medium_text="lastGame",
                small_text="l.game",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Letzt.Spiel",
                medium_text="letSpiel",
                small_text="lSpiel",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Laatste partij",
                large_text="Laatste par",
                medium_text="laaParty",
                small_text="lParty",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Riprendi ultima partita",
                large_text="Ult.Partita",
                medium_text="UltParti",
                small_text="u.part",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Reanudar última partida",
                large_text="Ult partida",
                medium_text="UltPart",
                small_text="u.par",
            )
        if text_id == "seeking":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="seeking... ",
                medium_text="seeking ",
                small_text="seek..",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ricerca in corso... ",
                large_text="Ricerca... ",
                medium_text="Ricerca ",
                small_text="Cerco ",
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zoeken...  ",
                medium_text="Zoeken  ",
                small_text="Zoek..",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Buscando oponente...",
                large_text="Buscando  ",
                medium_text="Busca  ",
                small_text="busc ",
            )
        if text_id == "enginesetup":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Engine Setup",
                large_text="EngineSetup",
                medium_text="EngSetup",
                small_text="setup ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Engine Konfiguration",
                large_text="EngineKonfg",
                medium_text="Eng.konf",
                small_text="e.konf",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Configurazione motore",
                large_text="Conf.Motore",
                medium_text="Conf.Mot",
                small_text="Config",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Configuración del motor",
                large_text="Conf motor",
                medium_text="ConfMot",
                small_text="cmot",
            )
        if text_id == "moveretry":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="wrong move ",
                medium_text="wrongMov",
                small_text="wrong",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="falscherZug",
                medium_text="falsch.Z",
                small_text="falsch",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="herhaal zet",
                medium_text="herh.zet",
                small_text="herh.",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ripetere Mossa ",
                large_text="Rifai Mossa",
                medium_text="RifaiMos",
                small_text="RipMos",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Repite jugada",
                large_text="jugada mal",
                medium_text="j.mal ",
                small_text="mal  ",
            )
        if text_id == "movewrong":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="wrong move ",
                medium_text="wrongMov",
                small_text="wrong ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="falscherZug",
                medium_text="falsch.Z",
                small_text="falsch",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="foute zet",
                medium_text="zet fout",
                small_text="fout",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa errata ",
                large_text="MossaErrata",
                medium_text="MossErra",
                small_text="MosErr",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Jugada incorrecta",
                large_text="jugada mal",
                medium_text="j.mal ",
                small_text="mal  ",
            )
        if text_id == "goodbye":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Good bye   ",
                medium_text="Good bye",
                small_text="bye   ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Tschüss",
                large_text="Tschuess",
                medium_text="Tschuess",
                small_text="tschau",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="tot ziens  ",
                medium_text="totziens",
                small_text="dag   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="au revoir  ",
                medium_text="a plus  ",
                small_text="bye   ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="adios      ",
                medium_text="adios   ",
                small_text="adios ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Arrivederci!",
                large_text="Arrivederci",
                medium_text="A presto",
                small_text="Ciao..",
            )
        if text_id == "pleasewait":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Reboot: please wait",
                large_text="please wait",
                medium_text="pls wait",
                small_text="wait  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Neustart: bitte warten",
                large_text="bittewarten",
                medium_text="warten  ",
                small_text="warten",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Reboot: even wachten",
                large_text="wacht even ",
                medium_text="wachten ",
                small_text="wacht ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="patientez  ",
                medium_text="patience",
                small_text="patien",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="espere     ",
                medium_text="espere  ",
                small_text="espere",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Attendere il riavvio..",
                large_text="Riavvio..  ",
                medium_text="Riavvio ",
                small_text="Attesa",
            )
        if text_id == "positionwait":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Please wait",
                large_text="please wait",
                medium_text="pls wait",
                small_text="wait  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Bitte warten",
                large_text="bittewarten",
                medium_text="warten  ",
                small_text="warten",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Even wachten",
                large_text="wacht even ",
                medium_text="wachten ",
                small_text="wacht ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Patientez",
                large_text="patientez  ",
                medium_text="patience",
                small_text="patien",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Espere",
                large_text="espere     ",
                medium_text="espere  ",
                small_text="espere",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Attendere",
                large_text="attendere  ",
                medium_text="attendi ",
                small_text="attesa",
            )
        if text_id == "nomove":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no move    ",
                medium_text="no move ",
                small_text="nomove",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Kein Zug   ",
                medium_text="Kein Zug",
                small_text="kn zug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Geen zet   ",
                medium_text="Geen zet",
                small_text="gn zet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="pas de mouv",
                medium_text="pas mvt ",
                small_text="pasmvt",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="sin mov    ",
                medium_text="sin mov ",
                small_text="no mov",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="No mossa   ",
                medium_text="No mossa",
                small_text="nmossa",
            )
        if text_id == "wb":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Board orientation: W - B",
                large_text=" W       B ",
                medium_text=" W     B",
                small_text="wh  bl",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Brett Orientierung: W - S",
                large_text=" W       S ",
                medium_text=" W     S",
                small_text="we  sc",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" W       Z ",
                medium_text=" W     Z",
                small_text="wi  zw",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" B       N ",
                medium_text=" B     N",
                small_text="bl  no",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" B       N ",
                medium_text=" B     N",
                small_text="bl  ne",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Orientamento scacchiera B...N",
                large_text=" B       N ",
                medium_text=" B     N",
                small_text="bi  ne",
            )
        if text_id == "bw":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Board orientation: B - W",
                large_text=" B       W ",
                medium_text=" B     W",
                small_text="bl  wh",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Brett Orientierung: S - W",
                large_text=" S       W ",
                medium_text=" S     W",
                small_text="sc  we",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" Z       W ",
                medium_text=" Z     W",
                small_text="zw  wi",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" N       B ",
                medium_text=" N     B",
                small_text="no  bl",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=" N       B ",
                medium_text=" N     B",
                small_text="ne  bl",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Orientamento scacchiera N...B",
                large_text=" N       B ",
                medium_text=" N     B",
                small_text="ne  bi",
            )
        if text_id == "960no":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="uci960 game: no",
                large_text="uci960 no  ",
                medium_text="960 no  ",
                small_text="960 no",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="uci960 Spiel: nein",
                large_text="uci960 nein",
                medium_text="960 nein",
                small_text="960 nn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 nee ",
                medium_text="960 nee ",
                small_text="960nee",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 non ",
                medium_text="960 non ",
                small_text="960non",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 no  ",
                medium_text="960 no  ",
                small_text="960 no",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="UCI960 No",
                large_text="UCI960 No  ",
                medium_text="960 no  ",
                small_text="960 no",
            )
        if text_id == "960yes":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="uci960 game: yes",
                large_text="uci960 yes ",
                medium_text="960 yes ",
                small_text="960yes",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="uci960 Spiel: ja",
                large_text="uci960 ja  ",
                medium_text="960 ja  ",
                small_text="960 ja",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 ja  ",
                medium_text="960 ja  ",
                small_text="960 ja",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 oui ",
                medium_text="960 oui ",
                small_text="960oui",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="uci960 si  ",
                medium_text="960 si  ",
                small_text="960 si",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="UCI960 Si",
                large_text="UCI960 Si  ",
                medium_text="960 si  ",
                small_text="960 si",
            )
        if text_id == "picochess":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text=f"PicoChess {self.version}",
                large_text=f"Pico {self.version}",
                medium_text=f"Pico{self.version}",
                small_text=f"v{self.version}",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text=f"PicoChess {self.version}",
                large_text=f"Pico {self.version}",
                medium_text=f"Pico{self.version}",
                small_text=f"v{self.version}",
            )
            ittxt = entxt
        if text_id == "pico_updated_status":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text=f"{self.update_status}",
                large_text=f"{self.update_status}",
                medium_text=f"{self.update_status}",
                small_text=f"{self.update_status}",
            )
            detxt = nltxt = frtxt = estxt = ittxt = entxt
        if text_id == "pico_git_status":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text=f"{self.git_status}",
                large_text=f"{self.git_status}",
                medium_text=f"{self.git_status}",
                small_text=f"{self.git_status}",
            )
            detxt = nltxt = frtxt = estxt = ittxt = entxt
        if text_id == "nofunction":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no function",
                medium_text="no funct",
                small_text="nofunc",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Keine Funkt",
                medium_text="KeineFkt",
                small_text="kn fkt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Geen functie",
                large_text="Geen funct.",
                medium_text="Geen fnc",
                small_text="gn fnc",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no fonction",
                medium_text="no fonct",
                small_text="nofonc",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="sin funcion",
                medium_text="sin func",
                small_text="nofunc",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="No funzione",
                medium_text="no funz ",
                small_text="nofunz",
            )
        if text_id == "erroreng":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Engine error",
                large_text="EngineError",
                medium_text="err engn",
                small_text="erreng",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Engine Fehler",
                large_text="EgineFehler",
                medium_text="err engn",
                small_text="erreng",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="fout engine",
                medium_text="fout eng",
                small_text="e fout",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err moteur ",
                medium_text="err mot ",
                small_text="errmot",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error motor",
                medium_text="err mot ",
                small_text="errmot",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore motore",
                large_text="Err motore ",
                medium_text="Err moto",
                small_text="ErrMot",
            )
        if text_id == "okengine":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok engine  ",
                medium_text="okengine",
                small_text="ok eng",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok engine  ",
                medium_text="okengine",
                small_text="ok eng",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok engine  ",
                medium_text="okengine",
                small_text="ok eng",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok moteur  ",
                medium_text="ok mot  ",
                small_text="ok mot",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok motor   ",
                medium_text="ok motor",
                small_text="ok mot",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ok motore  ",
                medium_text="OkMotore",
                small_text="Ok Mot",
            )
        if text_id == "okmode":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok mode    ",
                medium_text="ok mode ",
                small_text="okmode",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Modus   ",
                medium_text="ok Modus",
                small_text="okmode",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok modus   ",
                medium_text="ok modus",
                small_text="okmode",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok mode    ",
                medium_text="ok mode ",
                small_text="okmode",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok modo    ",
                medium_text="ok modo ",
                small_text="okmodo",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ok modo    ",
                medium_text="Ok modo ",
                small_text="OkModo",
            )
        if text_id == "okbook":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok book    ",
                medium_text="ok book ",
                small_text="okbook",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Buch    ",
                medium_text="ok Buch ",
                small_text="okbuch",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok boek    ",
                medium_text="ok boek ",
                small_text="okboek",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok livre   ",
                medium_text="ok livre",
                small_text="ok liv",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok libro   ",
                medium_text="ok libro",
                small_text="oklibr",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok libro",
                medium_text="ok libro",
                small_text="OkLibr",
            )
        if text_id == "noipadr":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="no IP address",
                large_text="no IP addr",
                medium_text="no IPadr",
                small_text="no ip ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Keine IP Adresse",
                large_text="Keine IPAdr",
                medium_text="Keine IP",
                small_text="kn ip ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Geen IP-adres",
                large_text="Geen IP-adr",
                medium_text="Geen IP",
                small_text="gn ip ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="pas d IP   ",
                medium_text="pas d IP",
                small_text="pd ip ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no IP dir  ",
                medium_text="no IP   ",
                small_text="no ip ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nessun indirizzo IP",
                large_text="No indir ip",
                medium_text="no ip   ",
                small_text="no ip ",
            )
        if text_id == "exitmenu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Exit menu  ",
                medium_text="ExitMenu",
                small_text="Exit M",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="PicoChess ok",
                large_text="ok pico   ",
                medium_text="ok pico",
                small_text="okpc ",
            )
            ittxt = entxt
        if text_id == "errormenu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error menu ",
                medium_text="err menu",
                small_text="errmen",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error Menu ",
                medium_text="err Menu",
                small_text="errmen",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="fout menu  ",
                medium_text="foutmenu",
                small_text="fout m",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error menu ",
                medium_text="err menu",
                small_text="pd men",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error menu ",
                medium_text="err menu",
                small_text="errmen",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore menu",
                large_text="Errore menu",
                medium_text="Err menu",
                small_text="ErrMnu",
            )
        if text_id == "sidewhite":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="side to move: White",
                large_text="side move W",
                medium_text="side W  ",
                small_text="side w",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Weiß am Zug",
                large_text="W am Zug   ",
                medium_text="W am Zug",
                small_text=" w zug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="wit aan zet",
                medium_text="wit zet ",
                small_text=" w zet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="aux blancs ",
                medium_text="mvt bl  ",
                small_text="mvt bl",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="lado blanco",
                medium_text="lado W  ",
                small_text="lado w",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa al Bianco",
                large_text="Mossa al B ",
                medium_text="Muove B ",
                small_text="MuoveB",
            )
        if text_id == "sideblack":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="side to move: Black",
                large_text="side move B",
                medium_text="side B  ",
                small_text="side b",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Schwarz am Zug",
                large_text="S am Zug   ",
                medium_text="S am Zug",
                small_text=" s zug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="zwart aan zet",
                large_text="zw aan zet ",
                medium_text="zw zet  ",
                small_text=" z zet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="aux noirs  ",
                medium_text="mvt n   ",
                small_text="mvt n ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="lado negro ",
                medium_text="lado B  ",
                small_text="lado b",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa al Nero",
                large_text="Mossa al N ",
                medium_text="Muove N ",
                small_text="MuoveN",
            )
        if text_id == "scanboard":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="scan the board",
                large_text="scan board ",
                medium_text="scan    ",
                small_text="scan  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Stellung einlesen",
                large_text="lese Stellg",
                medium_text="lese Stl",
                small_text="lese s",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="scan bord  ",
                medium_text="scan    ",
                small_text="scan  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="scan echiq ",
                medium_text="scan    ",
                small_text="scan  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="escan tabl ",
                medium_text="escan   ",
                small_text="escan ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scansione scacchiera",
                large_text="ScanScacchi",
                medium_text="Scan    ",
                small_text="Scan  ",
            )
        if text_id == "illegalpos":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="illegal position",
                large_text="illegal pos",
                medium_text="invalid ",
                small_text="badpos",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="illegalePos",
                medium_text="illegal ",
                small_text="errpos",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ongeldige stelling",
                large_text="ongeldig   ",
                medium_text="ongeldig",
                small_text="ongeld",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="illegale   ",
                medium_text="illegale",
                small_text="pos il",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="illegal pos",
                medium_text="ileg pos",
                small_text="errpos",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Posizione illegale",
                large_text="PosIllegale",
                medium_text="Illegale",
                small_text="ErrPos",
            )
        if text_id == "error960":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err uci960 ",
                medium_text="err 960 ",
                small_text="err960",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err uci960 ",
                medium_text="err 960 ",
                small_text="err960",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="fout uci960",
                medium_text="fout 960",
                small_text="err960",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err uci960 ",
                medium_text="err 960 ",
                small_text="err960",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err uci960 ",
                medium_text="err 960 ",
                small_text="err960",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore Scacchi 960",
                large_text="Errore 960 ",
                medium_text="Err. 960",
                small_text="Err960",
            )
        if text_id == "oktime":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok time    ",
                medium_text="ok time ",
                small_text="ok tim",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Zeit    ",
                medium_text="ok Zeit ",
                small_text="okzeit",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok tijd",
                large_text="ok tyd    ",
                medium_text="ok tyd ",
                small_text="ok tyd",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok temps   ",
                medium_text="ok temps",
                small_text="ok tps",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok tiempo  ",
                medium_text="okTiempo",
                small_text="ok tpo",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ok tempo",
                large_text="ok tempo   ",
                medium_text="ok tempo",
                small_text="OkTemp",
            )
        if text_id == "okbeep":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok beep    ",
                medium_text="ok beep ",
                small_text="okbeep",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Töne",
                large_text="ok Toene",
                medium_text="ok Toene",
                small_text="ok ton",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok piep    ",
                medium_text="ok piep ",
                small_text="okpiep",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok sons    ",
                medium_text="ok sons ",
                small_text="oksons",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok beep    ",
                medium_text="ok beep ",
                small_text="okbeep",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ok beep",
                large_text="ok beep    ",
                medium_text="ok beep ",
                small_text="OkBeep",
            )
        if text_id == "okpico":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok pico    ",
                medium_text="ok pico ",
                small_text="okpico",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "okuser":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok player  ",
                medium_text="okplayer",
                small_text="okplay",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Spieler ",
                medium_text="ok Splr ",
                small_text="oksplr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok speler  ",
                medium_text="okspeler",
                small_text="oksplr",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok joueur  ",
                medium_text="okjoueur",
                small_text="ok jr ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok usuario ",
                medium_text="okusuari",
                small_text="okuser",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ok utente",
                large_text="ok utente  ",
                medium_text="ok utent",
                small_text="OkUtnt",
            )
        if text_id == "okmove":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok move    ",
                medium_text="ok move ",
                small_text="okmove",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Zug     ",
                medium_text="ok Zug  ",
                small_text="ok zug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok zet     ",
                medium_text="ok zet  ",
                small_text="ok zet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok mouv    ",
                medium_text="ok mouv ",
                small_text="ok mvt",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok jugada  ",
                medium_text="okjugada",
                small_text="ok jug",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa ok",
                large_text="mossa ok   ",
                medium_text="mossa ok",
                small_text="OkMoss",
            )
        if text_id == "altmove":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="alternative move ",
                large_text="altn move  ",
                medium_text="alt move",
                small_text="altmov",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="alternativer Zug",
                large_text="altn. Zug",
                medium_text="alt Zug ",
                small_text="altzug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="alternatieve zet ",
                large_text="andere zet ",
                medium_text="alt zet ",
                small_text="altzet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="autre mouv ",
                medium_text="alt move",
                small_text="altmov",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="altn jugada",
                medium_text="altjugad",
                small_text="altjug",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa alternativa",
                large_text="Alternativa",
                medium_text="Mos.Alt.",
                small_text="MosAlt",
            )
        if text_id == "newgame":
            wait = True  # in case of GAME_ENDS before, wait for "abort"
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="new Game   ",
                medium_text="new Game",
                small_text="newgam",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="neues Spiel",
                medium_text="neuesSpl",
                small_text="neuspl",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="nieuwe partij",
                large_text="nieuw party",
                medium_text="nw party",
                small_text="nwpart",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="nvl partie ",
                medium_text="nvl part",
                small_text="newgam",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="nuev partid",
                medium_text="nuevpart",
                small_text="nuepar",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nuova Partita",
                large_text="NuovPartita",
                medium_text="nuo part",
                small_text="NuoPar",
            )
        if text_id == "ucigame":
            wait = True
            msg = msg.rjust(3)
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="new Game" + msg,
                medium_text="Game " + msg,
                small_text="gam" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="neuSpiel" + msg,
                medium_text="Spiel" + msg,
                small_text="spl" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="nieuwe partij" + msg,
                large_text="nw party" + msg,
                medium_text="party" + msg,
                small_text="par" + msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="nvl part" + msg,
                medium_text="part " + msg,
                small_text="gam" + msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="partid  " + msg,
                medium_text="part " + msg,
                small_text="par" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="NuovPart" + msg,
                medium_text="Part " + msg,
                small_text="Par" + msg,
            )
        if text_id == "takeback":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="takeback   ",
                medium_text="takeback",
                small_text="takbak",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Rücknahme",
                large_text="Ruecknahme ",
                medium_text="Rcknahme",
                small_text="rueckn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="zet terug  ",
                medium_text="zetterug",
                small_text="terug ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="retour     ",
                medium_text="retour  ",
                small_text="retour",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="retrocede  ",
                medium_text="atras   ",
                small_text="atras ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ritiro della mossa",
                large_text="Ritira     ",
                medium_text="ritira ",
                small_text="ritira",
            )
        if text_id == "bookmove":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="book       ",
                medium_text="book    ",
                small_text="book  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Buch       ",
                medium_text="Buch    ",
                small_text="buch  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="boek       ",
                medium_text="boek    ",
                small_text="boek  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="livre      ",
                medium_text="livre   ",
                small_text="livre ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="libro      ",
                medium_text="libro   ",
                small_text="libro ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mossa da libro",
                large_text="libro      ",
                medium_text="libro   ",
                small_text="libro ",
            )
        if text_id == "setpieces":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="set pieces ",
                medium_text="set pcs ",
                small_text="setpcs",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Stellung aufbauen",
                large_text="Stellgskntr",
                medium_text="aufbauen",
                small_text="aufbau",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="zet stukken",
                medium_text="zet stkn",
                small_text="zet st",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="placer pcs ",
                medium_text="set pcs ",
                small_text="setpcs",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="hasta piez ",
                medium_text="hasta pz",
                small_text="hastap",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Sitemare i pezzi",
                large_text="sistema pez",
                medium_text="SistPezz",
                small_text="SisPez",
            )
        if text_id == "errorjack":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error jack ",
                medium_text="err jack",
                small_text="jack  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="err Kabel  ",
                medium_text="errKabel",
                small_text="errkab",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="fout kabel ",
                medium_text="errKabel",
                small_text="errkab",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="jack error ",
                medium_text="jack err",
                small_text="jack  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="jack error ",
                medium_text="jack err",
                small_text="jack  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore jack",
                large_text="errore jack",
                medium_text="Err jack",
                small_text="ErrJac",
            )
        if text_id == "errorroom":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error room ",
                medium_text="err room",
                small_text="noroom",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "errormode":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error mode ",
                medium_text="err mode",
                small_text="errmod",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error Modus",
                medium_text="errModus",
                small_text="errmod",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="fout modus ",
                medium_text="fout mod",
                small_text="errmod",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error mode ",
                medium_text="err mode",
                small_text="errmod",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="error modo ",
                medium_text="err modo",
                small_text="errmod",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Errore modo",
                large_text="errore modo",
                medium_text="Err modo",
                small_text="ErrMod",
            )
        if text_id == "level":
            if msg.startswith("Elo@"):
                msg = str(int(msg[4:])).rjust(4)
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="Elo " + msg,
                    medium_text="Elo " + msg,
                    small_text="el" + msg,
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
            elif msg.startswith("Level@"):
                msg = str(int(msg[6:])).rjust(2)
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="level    " + msg,
                    medium_text="level " + msg,
                    small_text="lvl " + msg,
                )
                detxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="Level    " + msg,
                    medium_text="Level " + msg,
                    small_text="stf " + msg,
                )
                nltxt = entxt
                frtxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="niveau   " + msg,
                    medium_text="niveau" + msg,
                    small_text="niv " + msg,
                )
                estxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="nivel    " + msg,
                    medium_text="nivel " + msg,
                    small_text="nvl " + msg,
                )
                ittxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text="Livello  " + msg,
                    medium_text="Livel " + msg,
                    small_text="Liv " + msg,
                )
            else:
                large_msg = msg
                medium_msg = msg[:8]
                small_msg = msg[:6]
                if msg.startswith("Level ") and " - " in msg:
                    level_number, description = msg[6:].split(" - ", 1)
                    compact_level = f"L{level_number} {description}"
                    large_msg = compact_level
                    medium_msg = compact_level[:8]
                    small_msg = f"L{level_number}{description}"[:6]
                entxt = Dgt.DISPLAY_TEXT(
                    web_text="",
                    large_text=large_msg,
                    medium_text=medium_msg,
                    small_text=small_msg,
                )
                detxt = entxt
                nltxt = entxt
                frtxt = entxt
                estxt = entxt
                ittxt = entxt
        if text_id == "mate":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mate in " + msg,
                medium_text="mate " + msg,
                small_text="mat" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Matt in " + msg,
                medium_text="Matt " + msg,
                small_text="mat" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mat in  " + msg,
                medium_text="mat  " + msg,
                small_text="mat" + msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mat en  " + msg,
                medium_text="mat  " + msg,
                small_text="mat" + msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mate en " + msg,
                medium_text="mate " + msg,
                small_text="mat" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Matto in " + msg,
                large_text="matto " + msg,
                medium_text="Matto" + msg,
                small_text="Mat" + msg,
            )
        if text_id == "score":
            text_s = "no scr" if msg is None else str(msg).rjust(6)
            text_m = "no score" if msg is None else str(msg).rjust(8)
            text_l = "no score" if msg is None else str(msg).rjust(11)
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=text_l,
                medium_text=text_m,
                small_text=text_s,
            )
            text_s = "kein W" if msg is None else str(msg).rjust(6)
            text_m = "keinWert" if msg is None else str(msg).rjust(8)
            text_l = "kein Wert" if msg is None else str(msg).rjust(11)
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=text_l,
                medium_text=text_m,
                small_text=text_s,
            )
            text_s = "No Val" if msg is None else str(msg).rjust(6)
            text_m = "NoValore" if msg is None else str(msg).rjust(8)
            text_l = "Nessun valore" if msg is None else str(msg).rjust(11)
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=text_l,
                medium_text=text_m,
                small_text=text_s,
            )
            text_s = "no scr" if msg is None else str(msg).rjust(6)
            text_m = "geen scr" if msg is None else str(msg).rjust(8)
            text_l = "geen score" if msg is None else str(msg).rjust(11)
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text=text_l,
                medium_text=text_m,
                small_text=text_s,
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "top_mode_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mode       ",
                medium_text="Mode    ",
                small_text="mode  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Modus      ",
                medium_text="Modus   ",
                small_text="modus ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Modus      ",
                medium_text="Modus   ",
                small_text="modus ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mode       ",
                medium_text="Mode    ",
                small_text="mode  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Modo       ",
                medium_text="Modo    ",
                small_text="modo  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Modalità di gioco",
                large_text="Modo       ",
                medium_text="Modo    ",
                small_text="modo  ",
            )
        if text_id == "top_position_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Position   ",
                medium_text="Position",
                small_text="posit ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Position   ",
                medium_text="Position",
                small_text="positn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stelling   ",
                medium_text="Stelling",
                small_text="stelng",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Position   ",
                medium_text="Position",
                small_text="posit ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Posicion   ",
                medium_text="Posicion",
                small_text="posic ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Posizione",
                large_text="Posizione  ",
                medium_text="Posiz. ",
                small_text="Posiz",
            )
        if text_id == "top_time_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Time       ",
                medium_text="Time    ",
                small_text="time  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zeit       ",
                medium_text="Zeit    ",
                small_text="zeit  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Tijd",
                large_text="Tyd        ",
                medium_text="Tyd     ",
                small_text="tyd   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Temps      ",
                medium_text="Temps   ",
                small_text="temps ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Tiempo     ",
                medium_text="Tiempo  ",
                small_text="tiempo",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Menu Tempo",
                medium_text="Tempo   ",
                small_text="tempo ",
            )
        if text_id == "top_book_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Book       ",
                medium_text="Book    ",
                small_text="book  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Buch       ",
                medium_text="Buch    ",
                small_text="buch  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Boek       ",
                medium_text="Boek    ",
                small_text="boek  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Livre      ",
                medium_text="Livre   ",
                small_text="livre ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Libro      ",
                medium_text="Libro   ",
                small_text="libro ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Libro delle aperture",
                large_text="Libro      ",
                medium_text="Libro   ",
                small_text="libro ",
            )
        if text_id == "top_engine_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Engine     ",
                medium_text="Engine  ",
                small_text="engine",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Engine     ",
                medium_text="Engine  ",
                small_text="engine",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Engine     ",
                medium_text="Engine  ",
                small_text="engine",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Moteur     ",
                medium_text="Moteur  ",
                small_text="moteur",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Motor      ",
                medium_text="Motor   ",
                small_text="motor ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Menu Motori",
                medium_text="Motore  ",
                small_text="motore",
            )
        if text_id == "engine_menu_modern":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Modern Engines",
                large_text="Modern Eng.",
                medium_text="Modern  ",
                small_text="modern",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Moderne Engines",
                large_text="Moderne Eng",
                medium_text="Modern  ",
                small_text="modern",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta motori moderni",
                large_text="Mot.moderni",
                medium_text="Moderni ",
                small_text="Modern",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Moderne engines",
                large_text="Moderne Eng",
                medium_text="Modern  ",
                small_text="modern",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Motores modernos",
                large_text="Modernos  ",
                medium_text="Modernos",
                small_text="mod   ",
            )
        if text_id == "engine_menu_retro":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Engines",
                large_text="Retro Eng.",
                medium_text="Retro   ",
                small_text="retro ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta motori storici",
                large_text="Mot.Storici",
                medium_text="Storici",
                small_text="Storic",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Motores clásicos",
                large_text="Clásicos  ",
                medium_text="Clásicos",
                small_text="retro ",
            )
        if text_id == "engine_menu_favorites":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Special & Historical Engines",
                large_text="Special Eng",
                medium_text="Special",
                small_text="specl",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spezial & historische Engines",
                large_text="Spezial Eng",
                medium_text="Special",
                small_text="Spezl.",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta motori speciali e storici",
                large_text="Speciali",
                medium_text="Speciali",
                small_text="Spec. ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Speciale en historische engines",
                large_text="Speciaal",
                medium_text="Speciaal",
                small_text="spec. ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Motores especiales e históricos",
                large_text="Especiales",
                medium_text="Especial",
                small_text="espec.",
            )
        if text_id == "engine_menu_starred":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Favorite Engines",
                large_text="Favorites",
                medium_text="Favorite",
                small_text="fav.  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Favoriten-Engines",
                large_text="Favoriten",
                medium_text="Favorit",
                small_text="fav.  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Favoriete engines",
                large_text="Favorieten",
                medium_text="Favoriet",
                small_text="favor.",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Moteurs favoris",
                large_text="Favoris",
                medium_text="Favoris",
                small_text="favor.",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Motores favoritos",
                large_text="Favoritos",
                medium_text="Favorit",
                small_text="favor.",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Motori preferiti",
                large_text="Preferiti",
                medium_text="Preferit",
                small_text="prefer",
            )
        if text_id == "engine_menu_retrosettings":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Engine Settings",
                large_text="Retro-Settg",
                medium_text="Ret-Sett",
                small_text="rsettg",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni motori storici",
                large_text="Imp.storici",
                medium_text="Imp.stor",
                small_text="ImpSto",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Ajustes de motores clásicos",
                large_text="Ajus Retro",
                medium_text="Ajustes",
                small_text="ajust ",
            )
        if text_id == "engine_menu_sort":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Sort Order",
                large_text="Sort Order",
                medium_text="Sort",
                small_text="sort",
            )
            detxt = entxt
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ordine",
                large_text="Ordine",
                medium_text="Ordine",
                small_text="ordin",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Sorteervolgorde",
                large_text="Sorteerord",
                medium_text="Sorteer",
                small_text="sort",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Orden",
                large_text="Orden",
                medium_text="Orden",
                small_text="orden",
            )
        if text_id == "engine_menu_retrowindow":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Toggle Fullscreen/Window",
                large_text="Full/Window",
                medium_text="Full/Win",
                small_text="fs.win",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Commuta fullscreen/finestra",
                large_text="Full/Finest",
                medium_text="Full/Fin",
                small_text="Fs.Fin",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Wechsel Vollbild/Fenster",
                large_text="Vollb/Fnstr",
                medium_text="VollFnst",
                small_text="volfen",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pantalla completa / ventana",
                large_text="Pantalla  ",
                medium_text="Pantall",
                small_text="pant ",
            )
        if text_id == "engine_menu_retroview":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Next Artwork View",
                large_text="Next View",
                medium_text="NextView",
                small_text="view",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Nächste Artwork-Ansicht",
                large_text="Ansicht",
                medium_text="Ansicht",
                small_text="ansich",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Volgende artwork-weergave",
                large_text="Weergave",
                medium_text="Weergave",
                small_text="weergv",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Vue artwork suivante",
                large_text="Vue suiv",
                medium_text="Vue suiv",
                small_text="vue",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Vista de arte siguiente",
                large_text="Vista sig",
                medium_text="Vista",
                small_text="vista",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Vista grafica successiva",
                large_text="Vista succ",
                medium_text="Vista",
                small_text="vista",
            )
        if text_id == "engine_menu_retrodisplay":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Artwork Display",
                large_text="Retro-Artwk",
                medium_text="RetArtwk",
                small_text="rartwk",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Imp. scacchiera grafica storica",
                large_text="GrafStorica",
                medium_text="GrafStor",
                small_text="GrafSt",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Aspecto gráfico retro",
                large_text="Graf retro",
                medium_text="Retro gr",
                small_text="retro ",
            )
        if text_id == "engine_retrodisplay_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Artwork on",
                large_text="RetroArt on",
                medium_text="Artw.on",
                small_text="Art.on",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Grafica storica: Attiva",
                large_text="GrafStor si",
                medium_text="Graf. Si",
                small_text="GrafSi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Artwork an",
                large_text="RetroArt an",
                medium_text="RArt an",
                small_text="rArtan",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Retro Artwork aan",
                large_text="RetrArt aan",
                medium_text="RArt aan",
                small_text="ratan",
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "engine_retrodisplay_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Artwork off",
                large_text="RetroArtoff",
                medium_text="Artw.off",
                small_text="Artoff",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Grafica storica: Disattiva",
                large_text="GrafStor no",
                medium_text="Graf. No",
                small_text="GrafNo",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Artwork aus",
                large_text="RetroArtaus",
                medium_text="RArt aus",
                small_text="Artaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Retro Artwork uit",
                large_text="RetrArt uit",
                medium_text="RArt uit",
                small_text="ratuit",
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "no_artwork":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="no engine artwork file",
                large_text="no art.file",
                medium_text="noArtFil",
                small_text="noart",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Grafica storica non trovata",
                large_text="GrafNonC'e'",
                medium_text="NoGrafic",
                small_text="NoGraf",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Kein engine artwork file",
                large_text="keinArtFile",
                medium_text="ArtFile?",
                small_text="art?",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "nodesktop":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="no desktop installed",
                large_text="no desktop",
                medium_text="noDeskt",
                small_text="nodesk",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Desktop non installato",
                large_text="No desktop",
                medium_text="NoDeskt",
                small_text="NoDesk",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Kein Desktop installiert",
                large_text="keinDesktop",
                medium_text="desktop?",
                small_text="dsktp?",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "engine_menu_retrosound":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound Setting",
                large_text="Retro-Sound",
                medium_text="RetSound",
                small_text="rsound",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Imp. suono motori storici",
                large_text="SuonStorici",
                medium_text="StoSuono",
                small_text="StSuon",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Sonido retro",
                large_text="SonidoRet",
                medium_text="Sonido ",
                small_text="sonid",
            )
        if text_id == "engine_menu_retroinfo":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Engine Information",
                large_text="Retro-Info",
                medium_text="RetInfo",
                small_text="rinfo",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Informazioni motori storici",
                large_text="InfoStorici",
                medium_text="Info-Sto",
                small_text="InfoSt",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Información motores retro",
                large_text="InfoRetro",
                medium_text="Info   ",
                small_text="info ",
            )
        if text_id == "engine_retroinfo":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Features:" + msg,
                large_text=msg,
                medium_text=msg,
                small_text=msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Funzioni motore:" + msg,
                large_text=msg,
                medium_text=msg,
                small_text=msg,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "engine_retrosound_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound on",
                large_text="RetroSnd on",
                medium_text="Cont.on ",
                small_text="con.on",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Suoni Storici: Attiva",
                large_text="SuoniSto si",
                medium_text="Suoni si",
                small_text="SuoSsi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound an",
                large_text="RetroSnd an",
                medium_text="RSnd an",
                small_text="rsndan",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Retro Sound aan",
                large_text="RetroSd aan",
                medium_text="RSnd aan",
                small_text="rsaan",
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "engine_retrosound_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound off",
                large_text="RetrSnd off",
                medium_text="RSnd.off",
                small_text="rsdoff",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Suoni Storici: Disattiva",
                large_text="SuoniSto no",
                medium_text="Suoni no",
                small_text="SuoSNo",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound aus",
                large_text="RetrSnd aus",
                medium_text="RSnd aus",
                small_text="rsaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Sound uit",
                large_text="RetrSnd uit",
                medium_text="RSnd uit",
                small_text="rsuit",
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "engine_menu_retrospeed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Speed Setting",
                large_text="Retro-Speed",
                medium_text="R.-Speed",
                small_text="rspeed",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Imp. velocità motori storici",
                large_text="VeloStorici",
                medium_text="Vel.Stor",
                small_text="VelSto",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Velocidad retro",
                large_text="VelocRet ",
                medium_text="Veloc  ",
                small_text="veloc",
            )
        if text_id == "retrospeed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Retro-Speed " + msg,
                large_text="Speed " + msg,
                medium_text="spd" + msg,
                small_text="s" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Veloc. Stor. " + msg,
                large_text="Veloc " + msg,
                medium_text="vel" + msg,
                small_text="v" + msg,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "okrdisplay":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Retro-Display",
                large_text="ok R-Displ",
                medium_text="ok displ",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok display storici",
                large_text="ok D.Storic",
                medium_text="ok displ",
                small_text="ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "okrspeed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Retro-Speed",
                large_text="ok R-Speed",
                medium_text="ok speed",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok velocità storici",
                large_text="ok V.Storic",
                medium_text="ok VStor",
                small_text="okVsto",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "okrview":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Next View",
                large_text="ok NextView",
                medium_text="ok view",
                small_text="ok",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Ansicht",
                large_text="ok Ansicht",
                medium_text="okAnsich",
                small_text="ok",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok weergave",
                large_text="ok weergave",
                medium_text="okWeerg",
                small_text="ok",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="ok vue",
                large_text="ok vue",
                medium_text="ok vue",
                small_text="ok",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="ok vista",
                large_text="ok vista",
                medium_text="ok vista",
                small_text="ok",
            )
            ittxt = estxt
        if text_id == "okrinfo":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Retro-Info",
                large_text="ok R-Info",
                medium_text="ok rinfo",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok Informazioni motori storici",
                large_text="ok S-Info",
                medium_text="ok Sinfo",
                small_text="okInfo",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "okrsound":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Retro-Sound",
                large_text="ok R-Sound",
                medium_text="okrsound",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok suoni motori storici",
                large_text="ok S-Suoni",
                medium_text="okSSuoni",
                small_text="okStSu",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "oktakeback":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok",
                large_text="ok",
                medium_text="ok",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok ritiro mossa",
                large_text="ok RitMossa",
                medium_text="ok",
                small_text="ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "top_system_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="System     ",
                medium_text="System  ",
                small_text="system",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="System     ",
                medium_text="System  ",
                small_text="system",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Systeem    ",
                medium_text="Systeem ",
                small_text="system",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Systeme    ",
                medium_text="Systeme ",
                small_text="system",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sistema    ",
                medium_text="Sistema ",
                small_text="sistem",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Sistema",
                large_text="Sistema    ",
                medium_text="Sistema ",
                small_text="sistem",
            )
        if text_id == "system_power_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Power      ",
                medium_text="Power   ",
                small_text="power ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Alimentazione",
                large_text="Alimentazio",
                medium_text="Aliment.",
                small_text="Alimnt",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ein/Aus    ",
                medium_text="Ein/Aus ",
                small_text="power ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Aan/Uit    ",
                medium_text="Aan/Uit ",
                small_text="power ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Opciones de encendido",
                large_text="Alimentac ",
                medium_text="Aliment",
                small_text="energ.",
            )
        if text_id == "power_shut_down_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Shut down  ",
                medium_text="Shutdown",
                small_text="off   ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Spegni Rpi",
                large_text="Spegni",
                medium_text="Spegni",
                small_text="spegni",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ausschalten",
                medium_text="Aus     ",
                small_text="aus   ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zet uit  ",
                medium_text="Zet uit",
                small_text="uit   ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Apagar Raspberry Pi",
                large_text="Apagar    ",
                medium_text="Apagar ",
                small_text="apaga ",
            )
        if text_id == "power_restart_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Restart    ",
                medium_text="Restart ",
                small_text="restrt",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Riavvia Rpi",
                large_text="Riavvia Rpi",
                medium_text="Riavvia",
                small_text="riavv.",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Neu starten",
                medium_text="Neustart",
                small_text="restrt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Opnieuw opstarten",
                large_text="Reboot",
                medium_text="Reboot",
                small_text="reboot",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Reiniciar Raspberry Pi",
                large_text="Reiniciar ",
                medium_text="Reinicia",
                small_text="reini ",
            )
        if text_id == "power_exit_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Exit PicoChess",
                large_text="Exit Pico",
                medium_text="Exit ",
                small_text="exit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Esci da PicoChess",
                large_text="Esci Pico",
                medium_text="Uscita",
                small_text="esci",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="PicoChess beenden",
                large_text="Beenden",
                medium_text="beenden",
                small_text="ende",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Salir de PicoChess",
                large_text="Salir Pico",
                medium_text="Salir  ",
                small_text="salir",
            )
        if text_id == "top_game_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game SetUp ",
                medium_text="GameSet.",
                small_text="game  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partie     ",
                medium_text="Partie  ",
                small_text="partie",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij",
                large_text="Party ",
                medium_text="Party   ",
                small_text="party ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Opciones de partida",
                large_text="Partida    ",
                medium_text="Partida ",
                small_text="partid",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Partita",
                large_text="Partita    ",
                medium_text="Partita ",
                small_text="partit",
            )
        if text_id == "game_end_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Declare Game Ending",
                large_text="Game Ending",
                medium_text="Game End",
                small_text="gamend",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Dichiara la fine della partita",
                large_text="FinePartita",
                medium_text="FinePart",
                small_text="FinPar",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Erkläre Partieende",
                large_text="Partieende",
                medium_text="SplEnde",
                small_text="ende",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij afgelopen",
                large_text="Partyeinde",
                medium_text="ParEind",
                small_text="eind",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Declarar fin de la partida",
                large_text="Fin partida",
                medium_text="Fin part",
                small_text="fin   ",
            )
        if text_id == "game_end_white_wins":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="White wins",
                medium_text="WhiteWin",
                small_text="whitew",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ha vinto il Bianco",
                large_text="BiancoVince",
                medium_text="Bianco",
                small_text="B Vinc",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Weiß gewinnt",
                large_text="W. gewinnt",
                medium_text="Weissgew",
                small_text="weissg",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Wit wint   ",
                medium_text="Wit wint",
                small_text="W wint",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Ganan las blancas",
                large_text="Blanco gana",
                medium_text="B. gana",
                small_text="B gana",
            )
        if text_id == "game_end_black_wins":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Black wins",
                medium_text="BlackWin",
                small_text="blackw",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ha vinto il Nero",
                large_text="Nero Vince",
                medium_text="Nero",
                small_text="N Vinc",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Schwarz gewinnt",
                large_text="S. gewinnt",
                medium_text="Schwgew",
                small_text="schwg",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zwart wint",
                medium_text="Zw. wint",
                small_text="Z wint",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Ganan las negras",
                large_text="Negro gana",
                medium_text="N. gana",
                small_text="N gana",
            )
        if text_id == "game_end_draw":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Draw",
                medium_text="draw",
                small_text="draw",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remis",
                medium_text="unents",
                small_text="unent",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remise",
                medium_text="remi",
                small_text="remi",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Partita patta",
                large_text="Patta",
                medium_text="Patta",
                small_text="patta",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablas",
                large_text="Tablas",
                medium_text="tablas",
                small_text="tabl ",
            )
        if text_id == "okgameend":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok game end",
                medium_text="ok end",
                small_text="okend",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Partieende",
                large_text="okSpielende",
                medium_text="ok ende",
                small_text="okend",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok einde partij",
                large_text="ok einde",
                medium_text="ok eind",
                small_text="okein",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok Fine della partita",
                large_text="ok fine",
                medium_text="ok fine",
                small_text="okFine",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Fin de partida ok",
                large_text="ok fin    ",
                medium_text="ok fin ",
                small_text="okfin",
            )
        if text_id == "game_save_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Save Game  ",
                medium_text="SaveGame",
                small_text="save  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Salva la partita in corso",
                large_text="Salva Parti",
                medium_text="SalvaPar",
                small_text="salva ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Speichern  ",
                medium_text="Sichern ",
                small_text="sicher",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij opslaan",
                large_text="Party opsln",
                medium_text="Opslaan",
                small_text="sla op",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Guardar partida actual",
                large_text="Guardar   ",
                medium_text="Guardar ",
                small_text="guard ",
            )
        if text_id == "game_save_game1":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 1     ",
                medium_text="Game 1  ",
                small_text="game 1",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 1    ",
                medium_text="Spiel 1 ",
                small_text="spiel1",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 1",
                large_text="Party 1    ",
                medium_text="Party 1 ",
                small_text="party1",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Salva come 'Partita 1'",
                large_text="Partita 1  ",
                medium_text="Partita1",
                small_text="part 1",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Guardar como 'Partida 1'",
                large_text="Partida 1  ",
                medium_text="Partida1",
                small_text="par 1",
            )
        if text_id == "game_save_game2":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 2     ",
                medium_text="Game 2  ",
                small_text="game 2",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 2    ",
                medium_text="Spiel 2 ",
                small_text="spiel2",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 2",
                large_text="Party 2    ",
                medium_text="Party 2 ",
                small_text="party2",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partita 2",
                medium_text="Partita2",
                small_text="part 2",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Guardar como 'Partida 2'",
                large_text="Partida 2  ",
                medium_text="Partida2",
                small_text="par 2",
            )
        if text_id == "game_save_game3":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 3     ",
                medium_text="Game 3  ",
                small_text="game 3",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 3    ",
                medium_text="Spiel 3 ",
                small_text="spiel3",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 3",
                large_text="Party 3    ",
                medium_text="Party 3 ",
                small_text="party3",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partita 3",
                medium_text="Partita3",
                small_text="part 3",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Guardar como 'Partida 3'",
                large_text="Partida 3  ",
                medium_text="Partida3",
                small_text="par 3",
            )
        if text_id == "oksavegame":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok save    ",
                medium_text="ok save ",
                small_text="oksave",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok sichern ",
                medium_text="ok sich ",
                small_text="oksich",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok salvataggio partita",
                large_text="ok salva   ",
                medium_text="ok salva",
                small_text="oksalv",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok opslaan",
                large_text="ok opslaan ",
                medium_text="ok opsln",
                small_text="oksave",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Partida guardada",
                large_text="ok guarda  ",
                medium_text="ok guard",
                small_text="okgrd",
            )
        if text_id == "game_read_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Read Game  ",
                medium_text="ReadGame",
                small_text="read  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Einlesen   ",
                medium_text="Einlesen",
                small_text="lesen ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Laad partij",
                large_text="Laad party ",
                medium_text="LaadPart",
                small_text="laden ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica una partita precedente",
                large_text="Leggi Parti",
                medium_text="LeggiPar",
                small_text="leggip",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar partida guardada",
                large_text="Cargar    ",
                medium_text="Cargar ",
                small_text="carga ",
            )
        if text_id == "game_read_gamelast":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="last Game  ",
                medium_text="LastGame",
                small_text="Lgame",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica l'ultima partita giocata",
                large_text="Ult Partita",
                medium_text="UltPart.",
                small_text="Upart",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Letzte Part",
                medium_text="LetztSp.",
                small_text="letzt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Laatste partij",
                large_text="LaatstePart",
                medium_text="LstPart.",
                small_text="laats",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar última partida",
                large_text="Ult partida",
                medium_text="UltPart",
                small_text="u.par",
            )
        if text_id == "game_read_gamereplay":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="last Replay",
                medium_text="lastRepl",
                small_text="replay",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica l'ultimo replay",
                large_text="Ult Replay",
                medium_text="ultRepl",
                small_text="replay",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="letztRepla",
                medium_text="letztRep",
                small_text="replay",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Laatste replay",
                large_text="LaatsteRep",
                medium_text="laatsRep",
                small_text="replay",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar último replay",
                large_text="Ult replay",
                medium_text="UltRepl",
                small_text="replay",
            )
        if text_id == "game_read_game1":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 1     ",
                medium_text="Game 1  ",
                small_text="game 1",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 1    ",
                medium_text="Spiel 1 ",
                small_text="spiel1",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 1",
                large_text="Party 1    ",
                medium_text="Party 1 ",
                small_text="party1",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica la 'Partita 1'",
                large_text="Partita 1  ",
                medium_text="Partita1",
                small_text="part 1",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar 'Partida 1'",
                large_text="Partida 1  ",
                medium_text="Partida1",
                small_text="par 1",
            )
        if text_id == "game_read_game2":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 2     ",
                medium_text="Game 2  ",
                small_text="game 2",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 2    ",
                medium_text="Spiel 2 ",
                small_text="spiel2",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 2",
                large_text="Party 2    ",
                medium_text="Party 2 ",
                small_text="party2",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica la 'Partita 2'",
                large_text="Partita 1  ",
                medium_text="Partita1",
                small_text="part 1",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar 'Partida 2'",
                large_text="Partida 2  ",
                medium_text="Partida2",
                small_text="par 2",
            )
        if text_id == "game_read_game3":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game 3     ",
                medium_text="Game 3  ",
                small_text="game 3",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spiel 3    ",
                medium_text="Spiel 3 ",
                small_text="spiel3",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij 3",
                large_text="Party 3    ",
                medium_text="Party 3 ",
                small_text="party3",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Carica la 'Partita 3'",
                large_text="Partita 3  ",
                medium_text="Partita3",
                small_text="part 3",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Cargar 'Partida 3'",
                large_text="Partida 3  ",
                medium_text="Partida3",
                small_text="par 3",
            )
        if text_id == "okreadgame":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok read    ",
                medium_text="ok read ",
                small_text="okread",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok lesen   ",
                medium_text="ok lesen",
                small_text="ok les",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok laden   ",
                medium_text="ok laden",
                small_text="ok lad",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok caricamento partita",
                large_text="okCaricaPar",
                medium_text="ok caric",
                small_text="okCari",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Partida cargada",
                large_text="ok carga   ",
                medium_text="ok carga",
                small_text="okcar",
            )
        if text_id == "game_takeback_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Takeback last move",
                large_text="take back",
                medium_text="takeback",
                small_text="tkback",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ritira l'ultima mossa",
                large_text="Ritira Moss",
                medium_text="ritira",
                small_text="ritira",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugrücknahme",
                large_text="Ruecknahme",
                medium_text="Zugrueck",
                small_text="rueck",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zet terug",
                large_text="zet terug",
                medium_text="zetterug",
                small_text="terug",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Retirar última jugada",
                large_text="Deshacer  ",
                medium_text="Deshacer",
                small_text="deshac",
            )
        if text_id == "game_new_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Start New Game",
                large_text="New Game",
                medium_text="New Game",
                small_text="newgme",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Starte eine neue Partie",
                large_text="Neue Partie",
                medium_text="neuePart",
                small_text="npart",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Start nieuwe partij",
                large_text="Nwe party",
                medium_text="nweparty",
                small_text="npart",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Inizia nuova partita",
                large_text="Nuova Part.",
                medium_text="Nuova",
                small_text="nuova",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Empezar nueva partida",
                large_text="Nueva part",
                medium_text="Nueva  ",
                small_text="nueva ",
            )
        if text_id == "game_new_yes":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Start New Game: yes",
                large_text="NewGame yes",
                medium_text="NewG:yes",
                small_text="ngyes",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Confermi inizia nuova partita: Sì",
                large_text="Nuova P. Si",
                medium_text="NuovaSi",
                small_text="Si",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Starte eine neue Partie: ja",
                large_text="NeuePart ja",
                medium_text="NeueP ja",
                small_text="np ja",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Start nieuwe partij: ja",
                large_text="NweParty ja",
                medium_text="NweP ja",
                small_text="np ja",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nueva partida: sí",
                large_text="Nueva SÍ ",
                medium_text="NuevaSí",
                small_text="sí   ",
            )
        if text_id == "game_new_no":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Start New Game: no",
                large_text="NewGame no",
                medium_text="NewG yes",
                small_text="ng no",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Confermi inizia nuova partita: No",
                large_text="Nuova P. No",
                medium_text="NuovaNo",
                small_text="No",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Starte eine neue Partie: nein",
                large_text="NePart nein",
                medium_text="NeP nein",
                small_text="npnein",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Start nieuwe partij: nee",
                large_text="NwePart nee",
                medium_text="NwP nee",
                small_text="npnee",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nueva partida: no",
                large_text="Nueva NO ",
                medium_text="NuevaNo",
                small_text="no   ",
            )
        if text_id == "okgamenew":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok",
                medium_text="ok",
                small_text="ok",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nueva partida ok",
                large_text="ok nueva   ",
                medium_text="ok nueva",
                small_text="oknue",
            )
            ittxt = entxt
        if text_id == "game_altmove_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Alternative Move",
                large_text="Altern Move",
                medium_text="Alt.Move",
                small_text="altmov",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni mosse alternative",
                large_text="MossaAltern",
                medium_text="MossaAlt",
                small_text="mosalt",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Alternativer Zug",
                large_text="Altern Zug ",
                medium_text="Alt. Zug",
                small_text="altzug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Alternatieve zet",
                large_text="Altern Zet ",
                medium_text="Alt. Zet",
                small_text="altzet",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Movimiento alternativo",
                large_text="Mov altern",
                medium_text="MovAlt ",
                small_text="m.alt",
            )
        if text_id == "game_altmove_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Alternative Move on",
                large_text="Alt Move on",
                medium_text="AltMovon",
                small_text="amovon",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mosse alternative: Attiva",
                large_text="Mos.Alt. si",
                medium_text="MosAltsi",
                small_text="moalsi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Alternativer Zug ein",
                large_text="Alt Zug ein",
                medium_text="a.Zugein",
                small_text="azugan",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Alternatieve zet ja",
                large_text="Alt Zet ja",
                medium_text="a.Zet ja",
                small_text="azetja",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mov. alternativo: sí",
                large_text="AltMov sí ",
                medium_text="AltMovSi",
                small_text="amsi ",
            )
        if text_id == "game_altmove_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Alternative Move off",
                large_text="Alt Mov off",
                medium_text="AltMvoff",
                small_text="amvoff",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mosse alternative: Disattiva",
                large_text="Mos.Alt. si",
                medium_text="MosAltsi",
                small_text="moalsi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Alternativer Zug aus",
                large_text="Alt Zug aus",
                medium_text="a.Zugaus",
                small_text="azgaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Alternatieve zet nee",
                large_text="Alt Zet nee",
                medium_text="a.Zetnee",
                small_text="aztnee",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mov. alternativo: no",
                large_text="AltMov no ",
                medium_text="AltMovNo",
                small_text="amno ",
            )
        if text_id == "okaltmove":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Alt.Move ok",
                medium_text="AltMovok",
                small_text="amv ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mosse alterntive ok",
                large_text="Mos.Alt. ok",
                medium_text="MosAltok",
                small_text="moalok",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Alt.Zug  ok",
                medium_text="a.Zug ok",
                small_text="azg ok",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok Alternatieve zet",
                large_text="Alt.zet  ok",
                medium_text="a.Zet ok",
                small_text="azt ok",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mov. alternativo ok",
                large_text="AltMov ok ",
                medium_text="AltMovok",
                small_text="am ok",
            )
        if text_id == "game_contlast_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Continue Game",
                large_text="Cont Game",
                medium_text="contGame",
                small_text="contgm",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Continua l'ultima partita giocata",
                large_text="Cont.Partit",
                medium_text="contPart",
                small_text="contpa",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Fortsetzen ",
                medium_text="fortsetz",
                small_text="fortse",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Partij voortzetten",
                large_text="Doorgaan ",
                medium_text="doorgaan",
                small_text="verder",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Continuar última partida",
                large_text="Continuar ",
                medium_text="Continu",
                small_text="cont ",
            )
        if text_id == "game_contlast_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Continue Game on",
                large_text="ContGame on",
                medium_text="Cont.on ",
                small_text="con.on",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Confermi continua ult. partita: Sì",
                large_text="Cont.Par.si",
                medium_text="conParsi",
                small_text="copasi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Fortsetzen ein",
                large_text="Fortset ein",
                medium_text="fort.ein",
                small_text="frt an",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Doorgaan ja",
                large_text="Doorgaan ja",
                medium_text="door ja",
                small_text="vdr ja",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Continuar última: sí",
                large_text="Cont sí   ",
                medium_text="ContSi ",
                small_text="csi ",
            )
        if text_id == "game_contlast_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Continue Game off",
                large_text="ContGameOff",
                medium_text="Cont.off",
                small_text="conoff",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Confermi continua ult. partita: No",
                large_text="Cont.Par.no",
                medium_text="conParno",
                small_text="copano",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Fortsetzen aus",
                large_text="Fortset aus",
                medium_text="fort.aus",
                small_text="frtaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Doorgaan nee",
                large_text="Verder nee",
                medium_text="door nee",
                small_text="vdrnee",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Continuar última: no",
                large_text="Cont no   ",
                medium_text="ContNo ",
                small_text="cno ",
            )
        if text_id == "okcontlast":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Continue Game ok",
                large_text="ContGame ok",
                medium_text="Cont. ok",
                small_text="contok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Continua ultima partita ok",
                large_text="Cont.Par.ok",
                medium_text="conParok",
                small_text="copaok",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Fortsetzen ok",
                large_text="Fortsetz ok",
                medium_text="Cont. ok",
                small_text="contok",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Doorgaan ja",
                large_text="Doorgaan ja",
                medium_text="Door ja",
                small_text="doorja",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Continuar partida ok",
                large_text="ok cont    ",
                medium_text="okcont ",
                small_text="okct",
            )
        if text_id == "top_picotutor_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Pico Tutor ",
                medium_text="PicTutor",
                small_text="tutor ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Menu Pico Tutor",
                large_text="Pico Tutor ",
                medium_text="PicTutor",
                small_text="tutor ",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Opciones Pico Tutor",
                large_text="Pico Tutor ",
                medium_text="PicTutor",
                small_text="tutor ",
            )
        if text_id == "picotutor_picowatcher_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Watcher",
                large_text="PicoWatcher",
                medium_text="PicWatch",
                small_text="watch ",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Vigilante",
                large_text="PicoWatch ",
                medium_text="Vigilant",
                small_text="watch ",
            )
            ittxt = entxt
        if text_id == "picotutor_picocoach_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Pico Coach ",
                medium_text="PicCoach",
                small_text="coach ",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Entrenador",
                large_text="PicoCoach ",
                medium_text="Entrenad",
                small_text="coach ",
            )
            ittxt = entxt
        if text_id == "picotutor_picoexplorer_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorer",
                large_text="PicExplorer",
                medium_text="Explorer",
                small_text="explor",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Explorador",
                large_text="PicoExplor",
                medium_text="Explorad",
                small_text="explor",
            )
            ittxt = entxt
        if text_id == "picotutor_picoprob_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Comment probability",
                large_text="CommentProb",
                medium_text="c-probab",
                small_text="c-prob",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Frequenza commenti Pico Tutor",
                large_text="CommentProb",
                medium_text="c-probab",
                small_text="c-prob",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Kommentar Wahrscheinlichkeit",
                large_text="KommWahrsch",
                medium_text="KWahrsch",
                small_text="wahrsl",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Commentaar percentage",
                large_text="Comm Perc",
                medium_text="CPerc",
                small_text="CPerc",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Frecuencia de comentarios",
                large_text="Frec.coment",
                medium_text="FrecCom",
                small_text="fcom ",
            )
        if text_id == "picocom_prob_list":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Comment probability = " + msg,
                large_text="Prob " + msg,
                medium_text="cprob" + msg,
                small_text=msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Frequenza dei commenti = " + msg,
                large_text="Prob " + msg,
                medium_text="cprob" + msg,
                small_text=msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Wahrscheinlichkeit = " + msg,
                large_text="KWahr " + msg,
                medium_text="KWahr" + msg,
                small_text=msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Commentaar percentage = " + msg,
                large_text="ComPerc " + msg,
                medium_text="CPerc" + msg,
                small_text=msg,
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Prob. comentario = " + msg,
                large_text="Prob " + msg,
                medium_text="cprob" + msg,
                small_text=msg,
            )
        if text_id == "picotutor_picocomment_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments",
                large_text="PicComments",
                medium_text="Comment ",
                small_text="commnt",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments",
                large_text="PicComments",
                medium_text="Comment ",
                small_text="commnt",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Kommentare",
                large_text="Kommentare",
                medium_text="Komment ",
                small_text="Kommnt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Commentaar",
                large_text="Pico Commtr",
                medium_text="Comment ",
                small_text="Commnt",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentarios Pico",
                large_text="PicComent ",
                medium_text="Coment  ",
                small_text="comen",
            )
        if text_id == "picocomment":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments",
                large_text="PicComments",
                medium_text="Comment ",
                small_text="commnt",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments",
                large_text="PicComments",
                medium_text="Comment ",
                small_text="commnt",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Kommentare",
                large_text="Kommentare",
                medium_text="Komment ",
                small_text="Kommnt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Commentaar",
                large_text="Commentaar",
                medium_text="Comment ",
                small_text="Commnt",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentarios Pico",
                large_text="PicComent ",
                medium_text="Coment  ",
                small_text="comen",
            )
        if text_id == "picocomment_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="all off    ",
                medium_text="all off ",
                small_text="alloff",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments: Disattiva",
                large_text="Comm.Spenti",
                medium_text="ComSpent",
                small_text="spenti",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="alle aus   ",
                medium_text="alle aus",
                small_text="aus   ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="alle uit   ",
                medium_text="alle uit",
                small_text="uit   ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentarios: apagados",
                large_text="Coment off",
                medium_text="Com off",
                small_text="cooff",
            )
        if text_id == "picocomment_on_eng":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="single on ",
                medium_text="singleOn",
                small_text="snglon",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments: Attiva singolo",
                large_text="singolo on",
                medium_text="singleOn",
                small_text="snglon",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="einzel an ",
                medium_text="einzelAn",
                small_text="einzan",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="enkel aan ",
                medium_text="enkelAan",
                small_text="enkaan",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentarios: uno",
                large_text="Coment uno",
                medium_text="C uno ",
                small_text="c1  ",
            )
        if text_id == "picocomment_on_all":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="all on     ",
                medium_text="all on  ",
                small_text="all on",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Pico Comments: Attiva tutti",
                large_text="singolo on",
                medium_text="singleOn",
                small_text="snglon",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="alle an    ",
                medium_text="alle an ",
                small_text="alleAn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="alle aan   ",
                medium_text="alle aan",
                small_text="alle:j",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Comentarios: todos",
                large_text="Coment all",
                medium_text="C todos",
                small_text="call ",
            )
        if text_id == "mode_normal_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Normal     ",
                medium_text="Normal  ",
                small_text="normal",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Normal     ",
                medium_text="Normal  ",
                small_text="normal",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Normaal    ",
                medium_text="Normaal ",
                small_text="normal",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Normal     ",
                medium_text="Normal  ",
                small_text="normal",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Normal     ",
                medium_text="Normal  ",
                small_text="normal",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Normale",
                large_text="Normale    ",
                medium_text="Normale ",
                small_text="normal",
            )
        if text_id == "mode_training_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Training   ",
                medium_text="Training",
                small_text="train",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Allenamento",
                large_text="Allenamento",
                medium_text="Allena",
                small_text="Allena",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Training   ",
                medium_text="Training",
                small_text="train",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Modo entrenamiento",
                large_text="Entrenam. ",
                medium_text="Entrena",
                small_text="entren",
            )
        if text_id == "mode_brain_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ponder on  ",
                medium_text="PonderOn",
                small_text="ponder",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Ponder",
                large_text="Mot.Attivo",
                medium_text="MotAttiv",
                small_text="Attivo",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ponder an  ",
                medium_text="PonderAn",
                small_text="ponder",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ponder aan ",
                medium_text="PonderJa",
                small_text="ponder",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Motor pensando siempre",
                large_text="Ponder on ",
                medium_text="PonderOn",
                small_text="ponder",
            )
        if text_id == "mode_pgnreplay_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="PGN Replay ",
                medium_text="PGN Play",
                small_text="PGN  ",
            )
            ittxt = detxt = nltxt = frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Repetir partida PGN",
                large_text="RepetirPGN",
                medium_text="PGNRep ",
                small_text="PGN  ",
            )
        if text_id == "mode_pgnreplay_fast":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Replay    ",
                medium_text="Replay ",
                small_text="replay",
            )
            ittxt = detxt = nltxt = frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Repetir PGN sin tutor",
                large_text="Replay    ",
                medium_text="Replay ",
                small_text="replay",
            )
        if text_id == "mode_pgnreplay_tutor":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="TutorLines",
                medium_text="TutorLin",
                small_text="tutlin",
            )
            ittxt = detxt = nltxt = frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Repetir PGN con líneas tutor",
                large_text="TutorLin",
                medium_text="TutorLin",
                small_text="tutlin",
            )
        if text_id == "mode_analysis_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Move hint  ",
                medium_text="MoveHint",
                small_text="mvhint",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugvorschlag ",
                large_text="Zugvorschlg",
                medium_text="ZugVor. ",
                small_text="zugvor",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Hint  ",
                large_text="Hint",
                medium_text="Hint",
                small_text="hint",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Suggerisci le mosse",
                large_text="Suggeriment",
                medium_text="Sugger.",
                small_text="sugger",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Sugerir jugadas",
                large_text="Sugerir   ",
                medium_text="Sugiere",
                small_text="suger ",
            )
        if text_id == "mode_kibitz_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Eval.Score ",
                medium_text="Score   ",
                small_text="score ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Bewertung  ",
                medium_text="Bewert. ",
                small_text="bewert",
            )
            nltxt = entxt
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Evaluer    ",
                medium_text="Evaluer ",
                small_text="evalue",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mostrar evaluación",
                large_text="Eval. punt",
                medium_text="Evalua ",
                small_text="eval ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Valutazione",
                large_text="Valutazione",
                medium_text="Valutazi",
                small_text="valuta",
            )
        if text_id == "mode_observe_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Observe    ",
                medium_text="Observe ",
                small_text="observ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Beobachten ",
                medium_text="Beobacht",
                small_text="beob. ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Observeren ",
                medium_text="Observr ",
                small_text="observ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Observer   ",
                medium_text="Observer",
                small_text="observ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Observar partida",
                large_text="Observar  ",
                medium_text="Observa",
                small_text="observ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Osserva partita",
                large_text="Osserva    ",
                medium_text="Osserva ",
                small_text="osserv",
            )
        if text_id in ("mode_remote_menu", "mode_engine_match_menu"):
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remote     ",
                medium_text="Remote  ",
                small_text="remote",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remote     ",
                medium_text="Remote  ",
                small_text="remote",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remote     ",
                medium_text="Remote  ",
                small_text="remote",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remote     ",
                medium_text="Remote  ",
                small_text="remote",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remoto     ",
                medium_text="Remoto  ",
                small_text="remoto",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Avversario remoto",
                large_text="Remoto     ",
                medium_text="Remoto  ",
                small_text="remoto",
            )
        if text_id == "mode_ponder_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Analysis   ",
                medium_text="Analysis",
                small_text="analys",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Analyse    ",
                medium_text="Analyse ",
                small_text="analys",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Analyseren ",
                medium_text="Analyse ",
                small_text="analys",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Analyser   ",
                medium_text="Analyser",
                small_text="analys",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Analisis   ",
                medium_text="Analisis",
                small_text="analis",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Modalità: Analisi",
                large_text="Analisi    ",
                medium_text="Analisi ",
                small_text="Analis",
            )
        if text_id == "timemode_fixed_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Move time  ",
                medium_text="Movetime",
                small_text="move t",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zugzeit    ",
                medium_text="Zugzeit ",
                small_text="zug z ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Tijd per zet",
                large_text="Zet tyd    ",
                medium_text="Zet tyd ",
                small_text="zet   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mouv temps ",
                medium_text="Mouv tem",
                small_text="mouv  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mov tiempo ",
                medium_text="mov tiem",
                small_text="mov   ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo fisso per mossa",
                large_text="Mossa tempo",
                medium_text="Mosstemp",
                small_text="mostem",
            )
        if text_id == "timemode_blitz_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game time  ",
                medium_text="Gametime",
                small_text="game t",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spielzeit pro Partie",
                large_text="Spielzeit",
                medium_text="Spielz  ",
                small_text="spielz",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Tijd voor de partij",
                large_text="Party tyd  ",
                medium_text="PartyTyd",
                small_text="spel  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partie temp",
                medium_text="Partie  ",
                small_text="partie",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partid     ",
                medium_text="Partid  ",
                small_text="partid",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo fisso per partita",
                large_text="Game tempo ",
                medium_text="Gametemp",
                small_text="gamtem",
            )
        if text_id == "timemode_fischer_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Fischer    ",
                medium_text="Fischer ",
                small_text="fischr",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo Fischer con incrementi",
                large_text="Fischer    ",
                medium_text="Fischer ",
                small_text="fischr",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tiempo Fischer",
                large_text="Fischer   ",
                medium_text="Fischer ",
                small_text="fischr",
            )
        if text_id == "timemode_tourn_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Tournament Levels",
                large_text="Tournament",
                medium_text="Tourney",
                small_text="tourn ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Turnierstufen",
                large_text="TurnierLevl",
                medium_text="Turnier",
                small_text="turnr ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Toernooiniveaus",
                large_text="ToernooiNiv",
                medium_text="Toernooi",
                small_text="toern ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo da torneo",
                large_text="TempoTorneo",
                medium_text="T.Torneo",
                small_text="torneo",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Niveles de torneo",
                large_text="Torneo    ",
                medium_text="Torneo  ",
                small_text="torneo",
            )
        if text_id == "timemode_node_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Search Nodes",
                large_text="SearchNodes",
                medium_text="Nodes   ",
                small_text="Nodes ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Such-Knoten",
                large_text="Such-Knoten",
                medium_text="Knoten  ",
                small_text="Knoten",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zoekdiepte",
                large_text="Zoekdiepte",
                medium_text="Ply     ",
                small_text="Ply",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ricerca (nodi) prefissata",
                large_text="Profondita ",
                medium_text="Profondi",
                small_text="profon",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nodos de búsqueda",
                large_text="Nodos     ",
                medium_text="Nodos   ",
                small_text="nodos",
            )
        if text_id == "timemode_depth_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Search Depth",
                large_text="SearchDepth",
                medium_text="Depth   ",
                small_text="Depth ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Suchtiefe  ",
                medium_text="Suchtief",
                small_text="tiefe ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zoekdiepte",
                large_text="Zoekdiepte",
                medium_text="Ply ",
                small_text="Ply ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ricerca (semimosse) prefissata",
                large_text="Profondita ",
                medium_text="Profondi",
                small_text="profon",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Profundidad búsqueda",
                large_text="Profundid ",
                medium_text="Profund",
                small_text="prof ",
            )
        if text_id == "info_version_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Version    ",
                medium_text="Version ",
                small_text="vers  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Version    ",
                medium_text="Version ",
                small_text="vers  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Versie     ",
                medium_text="Versie  ",
                small_text="versie",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Version    ",
                medium_text="Version ",
                small_text="vers  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Version    ",
                medium_text="Version ",
                small_text="vers  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mostra la versione di PicoChess",
                large_text="Versione   ",
                medium_text="Versione",
                small_text="versio",
            )
        if text_id == "info_updated_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Update info",
                large_text="Update info",
                medium_text="Upd info",
                small_text="Upd",
            )
            detxt = nltxt = frtxt = estxt = ittxt = entxt
        if text_id == "info_git_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="git info",
                large_text="git info",
                medium_text="git info",
                small_text="git",
            )
            detxt = nltxt = frtxt = estxt = ittxt = entxt
        if text_id == "info_ipadr_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="IP address ",
                medium_text="IP adr  ",
                small_text="ip adr",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="IP adresse ",
                medium_text="IP adr  ",
                small_text="ip adr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="IP-adres   ",
                medium_text="IP adr  ",
                small_text="ip adr",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Adr IP     ",
                medium_text="Adr IP  ",
                small_text="adr ip",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="IP dir     ",
                medium_text="IP dir  ",
                small_text="ip dir",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mostra indirizzo IP di PicoChess",
                large_text="ind IP     ",
                medium_text="ind IP  ",
                small_text="ind ip",
            )
        if text_id == "info_battery_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="BT battery status",
                large_text="BT Battery",
                medium_text="Battery ",
                small_text="bt bat",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="BT Ladezustand",
                large_text="BT Ladestat",
                medium_text="Batterie",
                small_text="bt bat",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Bluetooth accustatus",
                large_text="BT accu",
                medium_text="BT accu",
                small_text="bt acc",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="BT batterie",
                medium_text="batterie",
                small_text="bt bat",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="BT bateria ",
                medium_text="bateria ",
                small_text="bt bat",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mostra info batteria (Bluetooth)",
                large_text="BT batteria",
                medium_text="batteria",
                small_text="bt bat",
            )
        if text_id == "system_sound_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sound      ",
                medium_text="Sound   ",
                small_text="sound ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Töne",
                large_text="Toene      ",
                medium_text="Toene   ",
                small_text="toene ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Geluid     ",
                medium_text="Geluid  ",
                small_text="geluid",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sons       ",
                medium_text="Sons    ",
                small_text="sons  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sonido     ",
                medium_text="Sonido  ",
                small_text="sonido",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni effetti sonori",
                large_text="Suoni      ",
                medium_text="Suoni   ",
                small_text="suoni ",
            )
        if text_id == "system_language_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Language   ",
                medium_text="Language",
                small_text="lang  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sprache    ",
                medium_text="Sprache ",
                small_text="sprach",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Taal       ",
                medium_text="Taal    ",
                small_text="taal  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Langue     ",
                medium_text="Langue  ",
                small_text="langue",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Idioma     ",
                medium_text="Idioma  ",
                small_text="idioma",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta lingua interfaccia",
                large_text="Lingua     ",
                medium_text="Lingua  ",
                small_text="lingua",
            )
        if text_id == "system_logfile_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Send log file via email",
                large_text="mailLogfile",
                medium_text="Log file",
                small_text="logfil",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Invia file di log via e-mail",
                large_text="mailLogfile",
                medium_text="Log file",
                small_text="logfil",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Sende Logfile via email",
                large_text="mailLogfile",
                medium_text="Log file",
                small_text="logfil",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stuur Logfile via email",
                large_text="mailLogfile",
                medium_text="Log file",
                small_text="logfil",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Enviar log por correo",
                large_text="Enviar log",
                medium_text="Log mail",
                small_text="logml",
            )
        if text_id == "system_info_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Information",
                medium_text="Informat",
                small_text="inform",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Information",
                medium_text="Informat",
                small_text="inform",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Informatie ",
                medium_text="Informat",
                small_text="inform",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Information",
                medium_text="Informat",
                small_text="inform",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Información del sistema",
                large_text="Info sist ",
                medium_text="Info   ",
                small_text="info ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Informazioni",
                large_text="Informazion",
                medium_text="Informaz",
                small_text="inform",
            )
        if text_id == "system_voice_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voice      ",
                medium_text="Voice   ",
                small_text="voice ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stimme     ",
                medium_text="Stimme  ",
                small_text="stimme",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stem       ",
                medium_text="Stem    ",
                small_text="stem  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voix       ",
                medium_text="Voix    ",
                small_text="voix  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voz        ",
                medium_text="Voz     ",
                small_text="voz   ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni delle voci",
                large_text="Voce       ",
                medium_text="Voce    ",
                small_text="voce  ",
            )
        if text_id == "system_display_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Display    ",
                medium_text="Display ",
                small_text="dsplay",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni visive",
                large_text="Visualizzaz",
                medium_text="Visualz",
                small_text="Visual",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Ajustes de pantalla",
                large_text="Pantalla  ",
                medium_text="Display ",
                small_text="disp ",
            )
        if text_id == "system_eboard_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="E-Board    ",
                medium_text="E-Board ",
                small_text="eboard",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta scacchiera elettronica",
                large_text="E-Board    ",
                medium_text="E-Board ",
                small_text="eboard",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero electrónico",
                large_text="E-Tablero ",
                medium_text="E-Board ",
                small_text="ebrd ",
            )
        if text_id == "system_wifi_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Wi-Fi      ",
                medium_text="Wi-Fi   ",
                small_text="wifi",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "system_bluetooth_menu":
            # Menu checklist: add translation IDs for new System menu items here
            # so label lookups don't break menu rotation display.
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Bluetooth  ",
                medium_text="BT",
                small_text="bt",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "wifi_hotspot_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Hotspot   ",
                medium_text="Hotspot",
                small_text="hot",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "bluetooth_pair_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Pair phone ",
                medium_text="Pair ph",
                small_text="pair",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "bluetooth_fix_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Fix BT     ",
                medium_text="Fix BT",
                small_text="fixbt",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "bluetooth_reconnect_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Reconn DGT ",
                medium_text="ReconDGT",
                small_text="recon",
            )
            ittxt = entxt
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
        if text_id == "eboard_dgt_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="DGT        ",
                medium_text="DGT     ",
                small_text="dgt   ",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero DGT",
                large_text="DGT        ",
                medium_text="DGT     ",
                small_text="dgt   ",
            )
            ittxt = entxt
        if text_id == "eboard_certabo_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Certabo    ",
                medium_text="Certabo ",
                small_text="certab",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero Certabo",
                large_text="Certabo    ",
                medium_text="Certabo ",
                small_text="certab",
            )
            ittxt = entxt
        if text_id == "eboard_chesslink_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ChessLink  ",
                medium_text="ChessLnk",
                small_text="cheslk",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero ChessLink",
                large_text="ChessLink  ",
                medium_text="ChessLnk",
                small_text="cheslk",
            )
            ittxt = entxt
        if text_id == "eboard_chessnut_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Chessnut   ",
                medium_text="Chessnut",
                small_text="chesnt",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero Chessnut",
                large_text="Chessnut   ",
                medium_text="Chessnut",
                small_text="chesnt",
            )
            ittxt = entxt
        if text_id == "eboard_citrine_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Citrine    ",
                medium_text="Citrine ",
                small_text="citrin",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero Citrine",
                large_text="Citrine    ",
                medium_text="Citrine ",
                small_text="citrin",
            )
            ittxt = entxt
        if text_id == "eboard_ichessone_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="iChessOne  ",
                medium_text="iChess1 ",
                small_text="ichess",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero iChessOne",
                large_text="iChessOne  ",
                medium_text="iChess1 ",
                small_text="ichess",
            )
            ittxt = entxt
        if text_id == "eboard_osa_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Saitek OSA ",
                medium_text="OSA     ",
                small_text="osa   ",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero Saitek OSA",
                large_text="Saitek OSA ",
                medium_text="OSA     ",
                small_text="osa   ",
            )
            ittxt = entxt
        if text_id == "eboard_noeboard_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="no E-Board (Web-Play)",
                large_text="no E-Board",
                medium_text="noeboard",
                small_text="none",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="kein E-Board (Web-Play)",
                large_text="kein EBoard",
                medium_text="ohneEB",
                small_text="ohne",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="geen E-Board (Web-Play)",
                large_text="geen EBoard",
                medium_text="geenEB",
                small_text="geen",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Sin tablero (sólo Web)",
                large_text="sin E-Board",
                medium_text="sin tabl",
                small_text="ning ",
            )
        if text_id == "system_theme_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme",
                large_text="Web-Theme ",
                medium_text="Theme   ",
                small_text="theme ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta colore interfaccia Web",
                large_text="Web-Theme ",
                medium_text="Theme   ",
                small_text="theme ",
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Thema",
                large_text="Web-Thema ",
                medium_text="Thema   ",
                small_text="thema ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema Web",
                large_text="Tema Web  ",
                medium_text="Tema   ",
                small_text="tema ",
            )
        if text_id == "theme_light_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: light",
                large_text="theme light",
                medium_text="light",
                small_text="light",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tema: Chiaro",
                large_text="theme light",
                medium_text="light",
                small_text="light",
            )
            detxt = detxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: hell",
                large_text="Theme hell",
                medium_text="hell",
                small_text="hell",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Thema: licht",
                large_text="thema licht",
                medium_text="licht",
                small_text="licht",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema Web: claro",
                large_text="tema claro",
                medium_text="claro",
                small_text="claro",
            )
        if text_id == "theme_dark_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: dark",
                large_text="theme dark",
                medium_text="dark",
                small_text="dark",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tema: Scuro",
                large_text="theme dark",
                medium_text="dark",
                small_text="dark",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: dunkel",
                large_text="ThemeDunkel",
                medium_text="dunkel",
                small_text="dunkel",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Thema: donker",
                large_text="ThemaDonker",
                medium_text="donker",
                small_text="donker",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema Web: oscuro",
                large_text="tema oscur",
                medium_text="oscuro",
                small_text="oscuro",
            )
        if text_id == "theme_time_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: time",
                large_text="theme time",
                medium_text="time",
                small_text="time",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tema: In base all'orario",
                large_text="theme time",
                medium_text="time",
                small_text="time",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: Zeit",
                large_text="theme Zeit",
                medium_text="Zeit",
                small_text="zeit",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Thema: tijd",
                large_text="thema tijd",
                medium_text="tijd",
                small_text="tijd",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema Web: por hora",
                large_text="tema hora ",
                medium_text="hora  ",
                small_text="hora ",
            )
        if text_id == "theme_auto_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Theme: auto",
                large_text="theme auto",
                medium_text="auto",
                small_text="auto",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tema: Automatico",
                large_text="theme auto",
                medium_text="auto",
                small_text="auto",
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Web-Thema: auto",
                large_text="thema auto",
                medium_text="auto",
                small_text="auto",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema Web: auto",
                large_text="tema auto ",
                medium_text="auto",
                small_text="auto",
            )
        if text_id == "gameresult_mate":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Checkmate  ",
                medium_text="mate    ",
                small_text="mate  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Schachmatt ",
                medium_text="Matt    ",
                small_text="matt  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mat        ",
                medium_text="mat     ",
                small_text="mat   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mat        ",
                medium_text="mat     ",
                small_text="mat   ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="mate       ",
                medium_text="mate    ",
                small_text="mate  ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scacco matto",
                large_text="Scaccomatto",
                medium_text="Matto   ",
                small_text="Matto ",
            )
        if text_id == "gameresult_stalemate":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stalemate  ",
                medium_text="stalemat",
                small_text="stale ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Patt       ",
                medium_text="Patt    ",
                small_text="patt  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="pat        ",
                medium_text="pat     ",
                small_text="pat   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="pat        ",
                medium_text="pat     ",
                small_text="pat   ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ahogado    ",
                medium_text="ahogado ",
                small_text="ahogad",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Stallo",
                large_text="stallo     ",
                medium_text="stallo  ",
                small_text="stallo",
            )
        if text_id == "gameresult_time":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Time       ",
                medium_text="time    ",
                small_text="time  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zeit       ",
                medium_text="Zeit    ",
                small_text="zeit  ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="tijd is om",
                large_text="tyd        ",
                medium_text="tyd     ",
                small_text="tyd   ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="tombe      ",
                medium_text="tombe   ",
                small_text="tombe ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="tiempo     ",
                medium_text="tiempo  ",
                small_text="tiempo",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Fine del tempo",
                large_text="tempo      ",
                medium_text="tempo   ",
                small_text="tempo ",
            )
        if text_id == "gameresult_material":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Material   ",
                medium_text="material",
                small_text="materi",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Material   ",
                medium_text="Material",
                small_text="materi",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="materiaal  ",
                medium_text="material",
                small_text="materi",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="materiel   ",
                medium_text="materiel",
                small_text="materl",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="material   ",
                medium_text="material",
                small_text="mater ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Patta per materiale insufficiente",
                large_text="materiale  ",
                medium_text="material",
                small_text="materi",
            )
        if text_id == "gameresult_moves":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="75 moves   ",
                medium_text="75 moves",
                small_text="75 mov",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="75 Züge Regel",
                large_text="75 Zuege   ",
                medium_text="75 Zuege",
                small_text="75 zug",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="75 zetten  ",
                medium_text="75zetten",
                small_text="75 zet",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="75 mouv    ",
                medium_text="75 mouv ",
                small_text="75 mvt",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="75 mov     ",
                medium_text="75 mov  ",
                small_text="75 mov",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Patta per regola delle 75 mosse",
                large_text="75 mosse   ",
                medium_text="75 mosse",
                small_text="75 mos",
            )
        if text_id == "gameresult_repetition":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Fivefold repetition ",
                large_text="5Repetition",
                medium_text="rep pos ",
                small_text="reppos",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="5fache Stellungswiederholung",
                large_text="5fach Wdhg",
                medium_text="Wiederhg",
                small_text="wdrhlg",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Vijfvoudige zetherhaling",
                large_text="5xherhaling",
                medium_text="5x herh",
                small_text="5xherh",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Répétition quintuple",
                large_text="5eme repet",
                medium_text="5e repet",
                small_text="5 rep",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Quíntuple repetición",
                large_text="repeticion ",
                medium_text="repite 5",
                small_text="rep 5 ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Patta per quintupla ripetizione",
                large_text="5 ripetiz  ",
                medium_text="5 ripeti",
                small_text="5 ripe",
            )
        if text_id == "gameresult_abort":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="abort game ",
                medium_text="abort   ",
                small_text="abort ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spielabbruch",
                large_text="Abbruch",
                medium_text="Abbruch ",
                small_text="abbrch",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="afbreken   ",
                medium_text="afbreken",
                small_text="afbrek",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="sortir     ",
                medium_text="sortir  ",
                small_text="sortir",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="abortar    ",
                medium_text="abortar ",
                small_text="abort ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Partita interrotta",
                large_text="Interrotta",
                medium_text="interrot",
                small_text="interr",
            )
        if text_id == "gameresult_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="White wins ",
                medium_text="W wins  ",
                small_text="w wins",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Weiß gewinnt",
                large_text="W. gewinnt ",
                medium_text="W Gewinn",
                small_text=" w gew",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="wit wint   ",
                medium_text="wit wint",
                small_text="w wint",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="B gagne    ",
                medium_text="B gagne ",
                small_text="b gagn",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="B ganan    ",
                medium_text="B ganan ",
                small_text="b gana",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Il Bianco vince",
                large_text="B vince    ",
                medium_text="B vince ",
                small_text="b vinc",
            )
        if text_id == "gameresult_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Black wins ",
                medium_text="B wins  ",
                small_text="b wins",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Schwarz gewinnt",
                large_text="S. gewinnt ",
                medium_text="S Gewinn",
                small_text=" s gew",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="zwart wint ",
                medium_text="zw wint ",
                small_text="z wint",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="N gagne    ",
                medium_text="N gagne ",
                small_text="n gagn",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="N ganan    ",
                medium_text="N ganan ",
                small_text="n gana",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Il Nero vince",
                large_text="N vince    ",
                medium_text="N vince ",
                small_text="n vinc",
            )
        if text_id == "gameresult_draw":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="draw       ",
                medium_text="draw    ",
                small_text="draw  ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Remis      ",
                medium_text="Remis   ",
                small_text="remis ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="remise     ",
                medium_text="remise  ",
                small_text="remise",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="nulle      ",
                medium_text="nulle   ",
                small_text="nulle ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="tablas     ",
                medium_text="tablas  ",
                small_text="tablas",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Patta",
                large_text="patta      ",
                medium_text="patta   ",
                small_text="patta ",
            )
        if text_id == "gameresult_unknown":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no result  ",
                medium_text="noresult",
                small_text="no res",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="kein Ergebn",
                medium_text="kein Erg",
                small_text="kein E",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="geen uitslag",
                large_text="geen result",
                medium_text="geen res",
                small_text="geen r",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nessun risultato (sconosciuto)",
                large_text="ness risult",
                medium_text="norisult",
                small_text="no ris",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Resultado desconocido",
                large_text="sin result",
                medium_text="sinres",
                small_text="sres ",
            )
        if text_id == "gameresult_3check_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="3x check. 1-0",
                large_text="3 check 1-0",
                medium_text="3chk 1-0",
                small_text="3x 1-0"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="3x Schach. 1-0",
                large_text="3 Schach1-0",
                medium_text="3Sch 1-0",
                small_text="3x 1-0"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="3x schaak. 1-0",
                large_text="3schaak 1-0",
                medium_text="3sch 1-0",
                small_text="3x 1-0"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="3x echec. 1-0",
                large_text="3-echec 1-0",
                medium_text="3ech 1-0",
                small_text="3x 1-0"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="3x jaque. 1-0",
                large_text="3-jaque 1-0",
                medium_text="3jaq 1-0",
                small_text="3j 1-0"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="3 scacchi. 1-0",
                large_text="3scacch 1-0",
                medium_text="3sca 1-0",
                small_text="3s 1-0"
            )
        if text_id == "gameresult_3check_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="3x check. 0-1",
                large_text="3 check 0-1",
                medium_text="3chk 0-1",
                small_text="3x 0-1"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="3x Schach. 0-1",
                large_text="3 Schach0-1",
                medium_text="3Sch 0-1",
                small_text="3x 0-1"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="3x schaak. 0-1",
                large_text="3schaak 0-1",
                medium_text="3sch 0-1",
                small_text="3x 0-1"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="3x echec. 0-1",
                large_text="3-echec 0-1",
                medium_text="3ech 0-1",
                small_text="3x 0-1"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="3x jaque. 0-1",
                large_text="3-jaque 0-1",
                medium_text="3jaq 0-1",
                small_text="3j 0-1"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="3 scacchi. 0-1",
                large_text="3scacch 0-1",
                medium_text="3sca 0-1",
                small_text="3s 0-1"
            )
        if text_id == "gameresult_koth_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King in center. 1-0",
                large_text="K center1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="König im Zentrum. 1-0",
                large_text="K.Zentr 1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning in centrum. 1-0",
                large_text="K.centr 1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi au centre. 1-0",
                large_text="R centre1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey en centro. 1-0",
                large_text="R centro1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re al centro. 1-0",
                large_text="R centro1-0",
                medium_text="KotH 1-0",
                small_text="KH 1-0"
            )
        if text_id == "gameresult_koth_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King in center. 0-1",
                large_text="K center0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="König im Zentrum. 0-1",
                large_text="K.Zentr 0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning in centrum. 0-1",
                large_text="K.centr 0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi au centre. 0-1",
                large_text="R centre0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey en centro. 0-1",
                large_text="R centro0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re al centro. 0-1",
                large_text="R centro0-1",
                medium_text="KotH 0-1",
                small_text="KH 0-1"
            )
        if text_id == "gameresult_atomic_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King exploded. 1-0",
                large_text="Explode 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="König explodiert. 1-0",
                large_text="Explod. 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning ontploft. 1-0",
                large_text="Ontplof 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi explose. 1-0",
                large_text="Explose 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey explota. 1-0",
                large_text="Explota 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re esplode. 1-0",
                large_text="Esplode 1-0",
                medium_text="Atom 1-0",
                small_text="At 1-0"
            )
        if text_id == "gameresult_atomic_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King exploded. 0-1",
                large_text="Explode 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="König explodiert. 0-1",
                large_text="Explod. 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning ontploft. 0-1",
                large_text="Ontplof 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi explose. 0-1",
                large_text="Explose 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey explota. 0-1",
                large_text="Explota 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re esplode. 0-1",
                large_text="Esplode 0-1",
                medium_text="Atom 0-1",
                small_text="At 0-1"
            )
        if text_id == "gameresult_rk_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King on rank 8. 1-0",
                large_text="K Rank8 1-0",
                medium_text="Rnk8 1-0",
                small_text="R8 1-0"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Konig auf 8. Reihe. 1-0",
                large_text="K Reih8 1-0",
                medium_text="Rei8 1-0",
                small_text="R8 1-0"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning op rij 8. 1-0",
                large_text="K rij8. 1-0",
                medium_text="Rij8 1-0",
                small_text="R8 1-0"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi sur 8e rangee. 1-0",
                large_text="R rang8 1-0",
                medium_text="Ran8 1-0",
                small_text="8R 1-0"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey en la 8a fila. 1-0",
                large_text="R fila8 1-0",
                medium_text="Fil8 1-0",
                small_text="8F 1-0"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re sull 8 traversa. 1-0",
                large_text="R 8trav 1-0",
                medium_text="Trv8 1-0",
                small_text="T8 1-0"
            )
        if text_id == "gameresult_rk_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="King on rank 8. 0-1",
                large_text="K Rank8 0-1",
                medium_text="Rnk8 0-1",
                small_text="R8 0-1"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Konig auf 8. Reihe. 0-1",
                large_text="K Reih8 0-1",
                medium_text="Rei8 0-1",
                small_text="R8 0-1"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Koning op 8e rij. 0-1",
                large_text="K rij8. 0-1",
                medium_text="Rij8 0-1",
                small_text="R8 0-1"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Roi sur 8e rangee. 0-1",
                large_text="R rang8 0-1",
                medium_text="Ran8 0-1",
                small_text="8R 0-1"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Rey en la 8a fila. 0-1",
                large_text="R fila8 0-1",
                medium_text="Fil8 0-1",
                small_text="8F 0-1"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Re sull 8 traversa. 0-1",
                large_text="R 8trav 0-1",
                medium_text="Trv8 0-1",
                small_text="T8 0-1"
            )
        if text_id == "gameresult_antichess_white":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Antichess. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Antischach. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Antischaak. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Anti-echecs. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Antiajedrez. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Antiscacchi. 1-0",
                large_text="Anti   1-0",
                medium_text="Anti 1-0",
                small_text="An 1-0"
            )
        if text_id == "gameresult_antichess_black":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Antichess. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Antischach. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Antischaak. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="Anti-echecs. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Antiajedrez. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Antiscacchi. 0-1",
                large_text="Anti   0-1",
                medium_text="Anti 0-1",
                small_text="An 0-1"
            )
        if text_id == "playmode_white_user":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Player White",
                large_text="PlayerWhite",
                medium_text="player W",
                small_text="white ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spieler Weiß",
                large_text="Splr Weiss",
                medium_text="SpielerW",
                small_text="splr w",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Speler wit",
                large_text="speler wit ",
                medium_text="speler W",
                small_text="splr w",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="joueur B   ",
                medium_text="joueur B",
                small_text="blancs",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="jugador B  ",
                medium_text="jugad B ",
                small_text="juga b",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Il giocatore ha il Bianco",
                large_text="gioc bianco",
                medium_text="gi bianc",
                small_text="gioc b",
            )
        if text_id == "playmode_black_user":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Player Black",
                large_text="PlayerBlack",
                medium_text="player B",
                small_text="black ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spieler Schwarz",
                large_text="SplrSchwarz",
                medium_text="SpielerS",
                small_text="splr s",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Speler zwart",
                large_text="speler zw  ",
                medium_text="speler z",
                small_text="splr z",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="joueur n   ",
                medium_text="joueur n",
                small_text="noirs ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="jugador n  ",
                medium_text="jugad n ",
                small_text="juga n",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Il giocatore ha il Nero",
                large_text="gioc nero  ",
                medium_text="gi nero ",
                small_text="gioc n",
            )
        if text_id == "language_en_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="English    ",
                medium_text="English ",
                small_text="englsh",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Englisch   ",
                medium_text="Englisch",
                small_text="en    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Engels     ",
                medium_text="Engels  ",
                small_text="engels",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Anglais    ",
                medium_text="Anglais ",
                small_text="anglai",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ingles     ",
                medium_text="Ingles  ",
                small_text="ingles",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Inglese    ",
                medium_text="Inglese ",
                small_text="ingles",
            )
        if text_id == "language_de_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="German     ",
                medium_text="German  ",
                small_text="german",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Deutsch    ",
                medium_text="Deutsch ",
                small_text="de    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Duits      ",
                medium_text="Duits   ",
                small_text="duits ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Allemand   ",
                medium_text="Allemand",
                small_text="allema",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Aleman     ",
                medium_text="Aleman  ",
                small_text="aleman",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Tedesco    ",
                medium_text="Tedesco ",
                small_text="tedesc",
            )
        if text_id == "language_nl_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Dutch      ",
                medium_text="Dutch   ",
                small_text="dutch ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Niederldsch",
                medium_text="Niederl ",
                small_text="nl    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Nederlands ",
                medium_text="Nederl  ",
                small_text="nederl",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Neerlandais",
                medium_text="Neerlnd ",
                small_text="neer  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Holandes   ",
                medium_text="Holandes",
                small_text="holand",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Olandese   ",
                medium_text="Olandese",
                small_text="olande",
            )
        if text_id == "language_fr_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="French     ",
                medium_text="French  ",
                small_text="french",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Franzosisch",
                medium_text="Franzsch",
                small_text="fr    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Frans      ",
                medium_text="Frans   ",
                small_text="frans ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Francais   ",
                medium_text="Francais",
                small_text="france",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Frances    ",
                medium_text="Frances ",
                small_text="franc ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Francese   ",
                medium_text="Francese",
                small_text="france",
            )
        if text_id == "language_es_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spanish    ",
                medium_text="Spanish ",
                small_text="spanis",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spanisch   ",
                medium_text="Spanisch",
                small_text="es    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spaans     ",
                medium_text="Spaans  ",
                small_text="spaans",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Espagnol   ",
                medium_text="Espagnol",
                small_text="espag ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Espanol    ",
                medium_text="Espanol ",
                small_text="esp   ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spagnolo   ",
                medium_text="Spagnolo",
                small_text="spagno",
            )
        if text_id == "language_it_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italian    ",
                medium_text="Italian ",
                small_text="italia",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italienisch",
                medium_text="Italisch",
                small_text="it    ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italiaans  ",
                medium_text="Italiaan",
                small_text="italia",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italien    ",
                medium_text="Italien ",
                small_text="ital  ",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italiano   ",
                medium_text="Italiano",
                small_text="italia",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Italiano   ",
                medium_text="Italiano",
                small_text="italia",
            )
        if text_id == "beep_off_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Never      ",
                medium_text="Never   ",
                small_text="never ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Nie        ",
                medium_text="Nie     ",
                small_text="nie   ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Nooit      ",
                medium_text="Nooit   ",
                small_text="nooit ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Jamais     ",
                medium_text="Jamais  ",
                small_text="jamais",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Nunca      ",
                medium_text="Nunca   ",
                small_text="nunca ",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Effetti sonori: Nessuno",
                large_text="Nessuno",
                medium_text="nessuno",
                small_text="nessun",
            )
        if text_id == "beep_some_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sometimes  ",
                medium_text="Some    ",
                small_text="sonne ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Manchmal   ",
                medium_text="Manchmal",
                small_text="manch ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Soms       ",
                medium_text="Soms    ",
                small_text="sons  ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Parfois    ",
                medium_text="Parfois ",
                small_text="parfoi",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="A veces    ",
                medium_text="A veces ",
                small_text="aveces",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Effetti sonori: Alcuni",
                large_text="Alcuni    ",
                medium_text="Alcuni ",
                small_text="alcuni",
            )
        if text_id == "beep_on_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Always     ",
                medium_text="Always  ",
                small_text="always",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Immer      ",
                medium_text="Immer   ",
                small_text="immer ",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Altijd",
                large_text="Altyd      ",
                medium_text="Altyd   ",
                small_text="altyd ",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Toujours   ",
                medium_text="Toujours",
                small_text="toujou",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Siempre    ",
                medium_text="Siempre ",
                small_text="siempr",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Effetti sonori: Tutti",
                large_text="Tutti     ",
                medium_text="Tutti  ",
                small_text="tutti",
            )
        if text_id == "beep_sample_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Sample",
                medium_text="Sample",
                small_text="sample",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Emetti effetto sonoro di esempio",
                large_text="Esempio",
                medium_text="Esempi",
                small_text="EsBeep",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Probar sonido",
                large_text="Ejemplo   ",
                medium_text="Ejemplo",
                small_text="sonid",
            )
        if text_id == "oklang":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok language",
                medium_text="ok lang ",
                small_text="oklang",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Sprache ",
                medium_text="okSprach",
                small_text="ok spr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok taal    ",
                medium_text="ok taal ",
                small_text="oktaal",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok langue  ",
                medium_text="okLangue",
                small_text="oklang",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok idioma  ",
                medium_text="okIdioma",
                small_text="oklang",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="lingua ok",
                large_text="lingua ok  ",
                medium_text="okLingua",
                small_text="okling",
            )
        if text_id == "restartpico":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Please stop and start PicoChess",
                large_text="RestartPico",
                medium_text="Rst Pico",
                small_text="restrt",
            )
            detxt = nltxt = frtxt = estxt = ittxt = entxt
        if text_id == "okeboard":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok eboard",
                medium_text="okeboard",
                small_text="ok brd",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tablero ok",
                large_text="ok tablero",
                medium_text="ok ebrd",
                small_text="okbrd",
            )
            ittxt = entxt
        if text_id == "oktheme":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok theme",
                medium_text="ok theme",
                small_text="ok thm",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok tema interfaccia",
                large_text="ok tema",
                medium_text="ok tema",
                small_text="okTema",
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok thema",
                medium_text="ok thema",
                small_text="ok thm",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Tema ok",
                large_text="ok tema   ",
                medium_text="ok tema",
                small_text="oktm ",
            )
        if text_id == "oklogfile":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok log file",
                medium_text="oklogfil",
                small_text="ok log",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok invio file di log",
                large_text="ok log",
                medium_text="oklog",
                small_text="ok log",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Log enviado",
                large_text="ok log    ",
                medium_text="ok log ",
                small_text="oklog",
            )
        if text_id == "voice_speed_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Voice speed",
                large_text="Voice speed",
                medium_text="Vc speed",
                small_text="vspeed",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Stimme-Geschwindigkeit",
                large_text="Geschwkeit",
                medium_text="StmGesch",
                small_text="stmges",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stemsnelheid",
                large_text="Snelheid",
                medium_text="StmSnelh",
                small_text="stmsnl",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. velocità della voce",
                large_text="Veloci voce",
                medium_text="Vel voce",
                small_text="vevoce",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Velocidad de voz",
                large_text="Veloc voz ",
                medium_text="Vel voz",
                small_text="vloc ",
            )
        if text_id == "voice_speed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="VoiceSpeed " + msg,
                large_text="VSpeed " + msg,
                medium_text="Vspeed " + msg,
                small_text="v spe" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Stimme-Geschwindigkeit " + msg,
                large_text="Geschwnkt" + msg,
                medium_text="StmGes " + msg,
                small_text="stm g" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stemsnelheid " + msg,
                large_text="Snelheid" + msg,
                medium_text="StmSnl" + msg,
                small_text="stm s" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Veloc voce" + msg,
                medium_text="Vevoce " + msg,
                small_text="v voc" + msg,
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Velocidad voz " + msg,
                large_text="VeloVoz " + msg,
                medium_text="Vvoz " + msg,
                small_text="v " + msg,
            )
        if text_id == "okspeed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok voice sp",
                medium_text="ok speed",
                small_text="ok spe",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Stimme Geschwindigkeit",
                large_text="ok Geschwk",
                medium_text="okStmGes",
                small_text="okstmg",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok Stemsnelheid",
                large_text="ok snelheid",
                medium_text="okStmSne",
                small_text="okstsn",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok velocità della voce",
                large_text="ok veloc vo",
                medium_text="ok veloc",
                small_text="ok vel",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Velocidad voz ok",
                large_text="ok vel voz",
                medium_text="ok veloc",
                small_text="okvel",
            )
        if text_id == "voice_volume_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voice Vol",
                medium_text="Vc vol  ",
                small_text="vs vol",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Lautstärke ",
                large_text="Lautstaerke",
                medium_text="Stm Vol ",
                small_text="st vol",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stemvolume ",
                large_text="Volume ",
                medium_text="Stm Vol ",
                small_text="st vol",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. volume della voce",
                large_text="Volume voce",
                medium_text="Vol voce",
                small_text="vovoce",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Volumen de voz",
                large_text="Vol voz   ",
                medium_text="Vol voz",
                small_text="vvol ",
            )
        if text_id == "voice_volume":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Voice Volume " + msg,
                large_text="VoiceVol " + msg,
                medium_text="Volume" + msg,
                small_text="vol " + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Lautstärke " + msg,
                large_text="Lautst." + msg,
                medium_text="Lauts" + msg,
                small_text="vol " + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stemvolume " + msg,
                large_text="Volume " + msg,
                medium_text="Volum" + msg,
                small_text="vol " + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Volume: " + msg,
                large_text="VoluVoce " + msg,
                medium_text="Volume" + msg,
                small_text="vol " + msg,
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Volumen voz " + msg,
                large_text="VolVoz " + msg,
                medium_text="Vol " + msg,
                small_text="v " + msg,
            )
        if text_id == "okvolume":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok volume  ",
                medium_text="ok vol  ",
                small_text="ok vol",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Volume  ",
                medium_text="ok vol  ",
                small_text="ok vol",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Volumen ok",
                large_text="ok volumen",
                medium_text="ok vol ",
                small_text="okvol",
            )
            ittxt = entxt
        if text_id == "voice_user_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="User voice ",
                medium_text="UserVoic",
                small_text="user v",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Spieler Stimme",
                large_text="Spieler St",
                medium_text="Splr Stm",
                small_text="splr s",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Speler Stem",
                medium_text="SplrStem",
                small_text="splr s",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Joueur Voix",
                medium_text="JourVoix",
                small_text="jour v",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Jugador Voz",
                medium_text="JugadVoz",
                small_text="juga v",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. voce per il giocatore",
                large_text="Giocat Voce",
                medium_text="GiocVoce",
                small_text="gioc v",
            )
        if text_id == "voice_comp_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Pico voice ",
                medium_text="PicoVoic",
                small_text="pico v",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="PicoChess Stimme",
                large_text="PicoChStimm",
                medium_text="Pico Stm",
                small_text="pico v",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="PicoChsStem",
                medium_text="PicoStem",
                small_text="pico s",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="PicoChsVoix",
                medium_text="PicoVoix",
                small_text="pico v",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="PicoChs Voz",
                medium_text="Pico Voz",
                small_text="pico v",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. voce per PicoChess",
                large_text="PicoChsVoce",
                medium_text="PicoVoce",
                small_text="pico v",
            )
        if text_id == "okvoice":
            # wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Voice   ",
                medium_text="ok Voice",
                small_text="ok voc",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Stimme  ",
                medium_text="okStimme",
                small_text="ok stm",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Stem    ",
                medium_text="ok Stem ",
                small_text="okstem",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Voix    ",
                medium_text="ok Voix ",
                small_text="okvoix",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Voz     ",
                medium_text="ok Voz  ",
                small_text="ok voz",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok voce",
                large_text="ok Voce    ",
                medium_text="ok Voce ",
                small_text="okvoce",
            )
        if text_id == "voice_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voice  on  ",
                medium_text="Voice on",
                small_text="vc  on",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stimme ein ",
                medium_text="Stim ein",
                small_text="st ein",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stem aan   ",
                medium_text="Stem aan",
                small_text="st aan",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voix allume",
                medium_text="Voix ete",
                small_text="vo ete",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voz encend ",
                medium_text="Voz ence",
                small_text="vz enc",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Voce: Attiva",
                large_text="Voce attiva",
                medium_text="Voce att",
                small_text="vc att",
            )
        if text_id == "voice_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voice off  ",
                medium_text="Voiceoff",
                small_text="vc off",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stimme aus ",
                medium_text="Stim aus",
                small_text="st aus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Stem uit   ",
                medium_text="Stem uit",
                small_text="st uit",
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voix eteint",
                medium_text="Voix ete",
                small_text="vo ete",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Voz apagada",
                medium_text="Voz apag",
                small_text="vz apa",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Voce: Disattiva",
                large_text="Voce spenta",
                medium_text="Voce spe",
                small_text="vc spe",
            )
        if text_id == "okvolume":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Volume  ",
                medium_text="okVolume",
                small_text="ok vol",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Lautstärke",
                large_text="ok Lautst.",
                medium_text="okLautst",
                small_text="ok Lau",
            )
            nltxt = entxt
            frtxt = entxt
            estxt = entxt
            ittxt = entxt
        if text_id == "voice_volume_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Voice Volume",
                large_text="VoiceVolume",
                medium_text="VoiceVol",
                small_text="voivol",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Lautstärke ",
                large_text="Lautstaerke",
                medium_text="Lautstr ",
                small_text="lautst",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Stemvolume ",
                large_text="Stemvolume",
                medium_text="StemVolu",
                small_text="volume",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impostazioni volume della voce",
                large_text="Volume voce",
                medium_text="Vol voce",
                small_text="vovoce",
            )
            frtxt = entxt
            estxt = entxt
        if text_id == "display_ponder_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Ponder interval",
                large_text="Ponder intv",
                medium_text="PondIntv",
                small_text="ponint",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. intervallo ponderazione",
                large_text="Ponder intv",
                medium_text="PondIntv",
                small_text="ponint",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Intervalo de ponder",
                large_text="Int ponder",
                medium_text="PondInt",
                small_text="ponint",
            )
        if text_id == "okponder":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Ponder Interval",
                large_text="ok PondIntv",
                medium_text="okPondIv",
                small_text="ok int",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok intervallo",
                large_text="ok interval",
                medium_text="okPondIv",
                small_text="ok int",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Intervalo ok",
                large_text="ok int   ",
                medium_text="okInt  ",
                small_text="okint",
            )
        if text_id == "ponder_interval":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Ponder interval" + msg,
                large_text="PondIntv" + msg,
                medium_text="PInt" + msg,
                small_text="p" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Intervallo: " + msg,
                large_text="Interv:" + msg,
                medium_text="Int:" + msg,
                small_text="I" + msg,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Intervalo ponder " + msg,
                large_text="Int " + msg,
                medium_text="Int " + msg,
                small_text="I " + msg,
            )
        if text_id == "display_clockside_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Clock side",
                large_text="Clock side",
                medium_text="Clckside",
                small_text="clksid",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Scelta lato per l'orologio",
                large_text="Clock side",
                medium_text="Clckside",
                small_text="clksid",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Uhrenposition",
                large_text="Uhren Pos.",
                medium_text="UhrenPos",
                small_text="uhrpos",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Positie van de klok",
                large_text="Klok kant",
                medium_text="Klokkant",
                small_text="klkknt",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Lado del reloj",
                large_text="Lado reloj",
                medium_text="Reloj  ",
                small_text="lado ",
            )
        if text_id == "clockside_left":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Clock position: left",
                large_text="Clock: left",
                medium_text="left",
                small_text="left",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Posizione orologio: Sinistra",
                large_text="Orologio:sx",
                medium_text="sx",
                small_text="sx",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Uhrenposition: links",
                large_text="Uhr: links",
                medium_text="Uhrlinks",
                small_text="links",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Klokpositie: links",
                large_text="Klok links",
                medium_text="Klklinks",
                small_text="links",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Reloj a la izquierda",
                large_text="Reloj izq ",
                medium_text="izq    ",
                small_text="izq ",
            )
        if text_id == "clockside_right":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Clock position: right",
                large_text="Clock right",
                medium_text="right",
                small_text="right",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Posizione orologio: Destra",
                large_text="Orologio:dx",
                medium_text="dx",
                small_text="dx",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Uhrenposition: rechts",
                large_text="Uhr rechts",
                medium_text="Uhr re.",
                small_text="rechts",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Klokpositie: rechts",
                large_text="Klk rechts",
                medium_text="Klk re.",
                small_text="rechts",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Reloj a la derecha",
                large_text="Reloj der ",
                medium_text="der    ",
                small_text="der ",
            )
        if text_id == "okclockside":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok clock side",
                large_text="okClockside",
                medium_text="ok",
                small_text="ok",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok orologio",
                large_text="ok orologio",
                medium_text="okOrolog",
                small_text="ok.oro",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Uhrenposition",
                large_text="okUhrpos",
                medium_text="okUhrPos",
                small_text="ok uhr",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok klokpositie",
                large_text="ok klok",
                medium_text="okklok",
                small_text="okklok",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Lado reloj ok",
                large_text="ok lado   ",
                medium_text="ok reloj",
                small_text="okld",
            )
        if text_id == "display_confirm_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Confirm msg",
                medium_text="Confirm ",
                small_text="confrm",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugbestätigung",
                large_text="Zugbestaet.",
                medium_text="Zugbestg",
                small_text="zugbes",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zetbevestiging",
                large_text="Zetbevesti.",
                medium_text="Zetbeves",
                small_text="zetbev",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. messaggi di conferma",
                large_text="Msg Conferm",
                medium_text="Conferma",
                small_text="confrm",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmar jugadas",
                large_text="Confirmar ",
                medium_text="Confirm",
                small_text="conf ",
            )
        if text_id == "display_capital_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Capital letters",
                large_text="CaptLetters",
                medium_text="Capital ",
                small_text="captal",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Großbuchstaben",
                large_text="Großbuchstb",
                medium_text="Buchstab",
                small_text="buchst",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Hoofdletters",
                large_text="Hoofdlettrs",
                medium_text="Hoofdltt",
                small_text="hoofdl",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. carattere maiuscolo",
                large_text="Maiuscolo  ",
                medium_text="Maiuscol",
                small_text="maiusc",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Letras mayúsculas",
                large_text="Mayúsculas",
                medium_text="Mayusc ",
                small_text="mayus",
            )
        if text_id == "display_notation_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Move notation",
                large_text="Move notatn",
                medium_text="Notation",
                small_text="notati",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugnotation",
                large_text="Zugnotation",
                medium_text="Notation",
                small_text="notati",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zetnotatie",
                large_text="Zetnotatie",
                medium_text="Notatie",
                small_text="notati",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. notazione delle mosse",
                large_text="Notazione m",
                medium_text="Notazion",
                small_text="notazi",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Notación de jugadas",
                large_text="Notación  ",
                medium_text="Notac  ",
                small_text="nota ",
            )
        if text_id == "okconfirm":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok confirm ",
                medium_text="okConfrm",
                small_text="okconf",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Zugbest.",
                medium_text="okZugbes",
                small_text="ok bes",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok zetbevestiging",
                large_text="ok bevest.",
                medium_text="okBevest",
                small_text="ok bev",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok conferma",
                large_text="ok conferma",
                medium_text="okConfrm",
                small_text="okconf",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmación ok",
                large_text="ok confirm",
                medium_text="okConf ",
                small_text="okcnf",
            )
        if text_id == "confirm_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmation on",
                large_text="Confirm on",
                medium_text="Conf  on",
                small_text="cnf on",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugbestätigung ein",
                large_text="Zugbest.ein",
                medium_text="Best ein",
                small_text="besein",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zetbevestiging aan",
                large_text="Zetbeve.aan",
                medium_text="Beve aan",
                small_text="bevaan",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Messaggi di conferma: Attiva",
                large_text="Conferma si",
                medium_text="Conf  si",
                small_text="cnf si",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmación: sí",
                large_text="Conf sí  ",
                medium_text="Conf si",
                small_text="csi ",
            )
        if text_id == "confirm_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmation ff",
                large_text="Confirm off",
                medium_text="Conf off",
                small_text="cnfoff",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Zugbestätigung aus",
                large_text="Zugbest.aus",
                medium_text="Best aus",
                small_text="besaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Zetbevestiging uit",
                large_text="Zetbeve.uit",
                medium_text="Beve uit",
                small_text="bevuit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Messaggi di conferma: Disattiva",
                large_text="Conferma no",
                medium_text="Conf  no",
                small_text="cnf no",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Confirmación: no",
                large_text="Conf no  ",
                medium_text="Conf no",
                small_text="cno ",
            )
        # molli show engine name
        if text_id == "display_enginename_menu":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Show engine name",
                large_text="Engine-Name",
                medium_text="Eng.name",
                small_text="engnam",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Name",
                large_text="Engine-Name",
                medium_text="Eng.Name",
                small_text="engnam",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Naam",
                large_text="Engine-Naam",
                medium_text="Eng.Naam",
                small_text="engnaa",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Impost. nome del motore in uso",
                large_text="Nome Motore",
                medium_text="Nom.Moto",
                small_text="nommot",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mostrar nombre del motor",
                large_text="Nom motor ",
                medium_text="NomMot ",
                small_text="nmot",
            )
        if text_id == "okenginename":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok engine name",
                large_text="ok eng name",
                medium_text="okEngnam",
                small_text="okengn",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Engine-Name",
                large_text="ok Eng-Name",
                medium_text="okEngNam",
                small_text="okengn",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok Engine-Naam",
                large_text="ok Eng-Naam",
                medium_text="okEngNaa",
                small_text="okengn",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok nome motore",
                large_text="ok nom.moto",
                medium_text="okNommot",
                small_text="oknomo",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nombre de motor ok",
                large_text="ok nom mot",
                medium_text="okNom ",
                small_text="oknm",
            )
        if text_id == "enginename_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Engine Name on",
                large_text="Eng name on",
                medium_text="Name On",
                small_text="eng on",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Name an",
                large_text="Eng-Name an",
                medium_text="EngN an",
                small_text="eng an",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Naam aan",
                large_text="Eng-Naa aan",
                medium_text="EngN aan",
                small_text="en aan",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mostra nome motore: Attiva",
                large_text="Nom.Moto si",
                medium_text="NomM si",
                small_text="mot si",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nombre motor: sí",
                large_text="NomMot sí ",
                medium_text="Mot si ",
                small_text="msi ",
            )
        if text_id == "enginename_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Engine name off",
                large_text="EngName off",
                medium_text="EngN off",
                small_text="engoff",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Name aus",
                large_text="EngName aus",
                medium_text="EngN aus",
                small_text="engaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Engine-Naam uit",
                large_text="EngNaam uit",
                medium_text="EngN uit",
                small_text="enguit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Mostra nome motore: Disattiva",
                large_text="Nom.Moto no",
                medium_text="NoMot no",
                small_text="mot no",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nombre motor: no",
                large_text="NomMot no ",
                medium_text="Mot no ",
                small_text="mno ",
            )
        if text_id == "okcapital":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="ok Capital Letters ",
                large_text="ok All Caps",
                medium_text="ok Caps ",
                small_text="ok cap",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="ok Großbuchstaben",
                large_text="ok Grossbst",
                medium_text="ok Bstab",
                small_text="ok bst",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="ok Hoofdletters",
                large_text="ok Hoofdlts",
                medium_text="ok Hfdlt",
                small_text="ok hfd",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok maiuscole",
                large_text="ok Maiuscol",
                medium_text="ok Maius",
                small_text="ok mai",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mayúsculas ok",
                large_text="ok mayusc ",
                medium_text="okMayus",
                small_text="okmy",
            )
        if text_id == "capital_on":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Capital letters on",
                large_text="All Caps on",
                medium_text="Caps  on",
                small_text="cap on",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Großbuchstaben ein",
                large_text="GBchstb ein",
                medium_text="Bstb ein",
                small_text="bstein",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Hoofdletters aan",
                large_text="Hoofdlt aan",
                medium_text="Hfdl aan",
                small_text="hfdaan",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tutto in maiuscolo: Attiva",
                large_text="Maiuscol si",
                medium_text="Maius si",
                small_text="mai si",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mayúsculas: sí",
                large_text="Mayus sí  ",
                medium_text="MayusSi",
                small_text="mysi",
            )
        if text_id == "capital_off":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Capital letters off",
                large_text="AllCaps off",
                medium_text="Caps off",
                small_text="capoff",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Großbuchstaben aus",
                large_text="GBuchstbAus",
                medium_text="Bstb aus",
                small_text="bstaus",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Hoofdletters uit",
                large_text="Hoofdlt uit",
                medium_text="Hfdl uit",
                small_text="hfduit",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tutto in maiuscolo: Disattiva",
                large_text="Maiuscol no",
                medium_text="Maius no",
                small_text="mai no",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Mayúsculas: no",
                large_text="Mayus no  ",
                medium_text="MayusNo",
                small_text="myno",
            )
        if text_id == "oknotation":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Notation",
                medium_text="ok Notat",
                small_text="ok  nt",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Notation",
                medium_text="ok Notat",
                small_text="ok  nt",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="ok Notatie",
                medium_text="ok Notat",
                small_text="ok  nt",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="ok notazione",
                large_text="ok Notazion",
                medium_text="ok Notaz",
                small_text="ok  nt",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Notación ok",
                large_text="ok Notac.",
                medium_text="okNota",
                small_text="oknt",
            )
        if text_id == "notation_short":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Notation short",
                large_text="Nota short",
                medium_text="Nt short",
                small_text="short ",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Notation kurz",
                large_text="Nota kurz",
                medium_text="Ntn kurz",
                small_text="ntkurz",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Korte notatie",
                large_text="Nota kort",
                medium_text="Not kort",
                small_text="ntkort",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Notazione delle mosse: Corta",
                large_text="Notaz corta",
                medium_text="Nt corta",
                small_text="corta ",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Notación corta",
                large_text="Nota corta",
                medium_text="Nt corta",
                small_text="corta",
            )
        if text_id == "notation_long":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Notation long",
                large_text="Notat long ",
                medium_text="Nt  long",
                small_text="  long",
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Notatn lang",
                medium_text="Ntn lang",
                small_text="ntlang",
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Lange notatie",
                large_text="Notat lang",
                medium_text="Not lang",
                small_text="ntlang",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Notazione delle mosse: Lunga",
                large_text="Notaz lunga",
                medium_text="Nt lunga",
                small_text=" lunga",
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Notación larga",
                large_text="Nota larga",
                medium_text="Nt larga",
                small_text="larga",
            )
        if text_id == "tc_fixed":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Move time" + msg,
                medium_text="Move t" + msg,
                small_text="mov " + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Zugzeit  " + msg,
                medium_text="Zug z " + msg,
                small_text="zug " + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Tijd per zet " + msg,
                large_text="Zet tyd  " + msg,
                medium_text="Zet t " + msg,
                small_text="zet " + msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mouv     " + msg,
                medium_text="Mouv  " + msg,
                small_text="mouv" + msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Mov      " + msg,
                medium_text="Mov   " + msg,
                small_text="mov " + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo per mossa (sec): " + msg,
                large_text="TempoMos " + msg,
                medium_text="T Mos " + msg,
                small_text="Tm: " + msg,
            )
        if text_id == "tc_blitz":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Game time" + msg,
                medium_text="Game t" + msg,
                small_text="game" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Spielzeit" + msg,
                medium_text="Spielz" + msg,
                small_text="spl " + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Tijd voor de partij " + msg,
                large_text="Tyd party" + msg,
                medium_text="Spel t" + msg,
                small_text="spel" + msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partie   " + msg,
                medium_text="Partie" + msg,
                small_text="part" + msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Partid   " + msg,
                medium_text="Partid" + msg,
                small_text="part" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo per la partita (min): " + msg,
                large_text="TemPart:" + msg,
                medium_text="Tem:" + msg,
                small_text="T:" + msg,
            )
        if text_id == "tc_fisch":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Fischer " + msg,
                large_text="Fischr" + msg,
                medium_text="Fsh" + msg,
                small_text="f" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo Fischer (min + inc): " + msg,
                large_text="Fischr" + msg,
                medium_text="Fsh" + msg,
                small_text="f" + msg,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Fischer " + msg,
                large_text="Fischr" + msg,
                medium_text="Fsh" + msg,
                small_text="f" + msg,
            )
        if text_id == "tc_tourn":  # molli tournament time control
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Tournament " + msg,
                large_text=msg[:11],
                medium_text=msg[:8],
                small_text=msg[:6],
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Tempo da torneo:  " + msg,
                large_text=msg[:11],
                medium_text=msg[:8],
                small_text=msg[:6],
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Torneo " + msg,
                large_text=msg[:11],
                medium_text=msg[:8],
                small_text=msg[:6],
            )
        if text_id == "tc_depth":  # support of depth per move search
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Depth " + msg,
                medium_text="Depth " + msg,
                small_text="dep " + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Suchtiefe " + msg,
                large_text="Suchtiefe" + msg,
                medium_text="Tiefe " + msg,
                small_text="tief" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Plydiepte ",
                large_text="ply " + msg,
                medium_text="ply " + msg,
                small_text="ply " + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ricerca (semimosse): " + msg,
                large_text="Profo " + msg,
                medium_text="Profo " + msg,
                small_text="pro " + msg,
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Profundidad " + msg,
                large_text="Prof " + msg,
                medium_text="Prof " + msg,
                small_text="pro " + msg,
            )
        if text_id == "tc_node":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Nodes " + msg,
                large_text="Nodes " + msg,
                medium_text="Nodes" + msg,
                small_text="n" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Such-Knoten " + msg,
                large_text="Knoten " + msg,
                medium_text="Knot" + msg,
                small_text="k" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Plydiepte " + msg,
                large_text="Ply " + msg,
                medium_text="Ply" + msg,
                small_text="ply" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Ricerca (nodi): " + msg,
                large_text="Profo " + msg,
                medium_text="Nodi" + msg,
                small_text="n" + msg,
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Nodos " + msg,
                large_text="Nodos " + msg,
                medium_text="Nodos" + msg,
                small_text="nod" + msg,
            )
        if text_id == "noboard":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="no e-" + msg,
                medium_text="no" + msg,
                small_text=msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Nessuna scacchiera collegata! ",
                large_text="no e-" + msg,
                medium_text="no" + msg,
                small_text=msg,
            )
            detxt = entxt
            nltxt = entxt
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Sin tablero conectado",
                large_text="sin tablero",
                medium_text="sin tab",
                small_text="stab",
            )
        if text_id == "update":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="updating...",
                medium_text="updating",
                small_text="update",
            )
            detxt = entxt
            nltxt = entxt
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="actualisePc",
                medium_text="actualis",
                small_text="actual",
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="actualizoPc",
                medium_text="actualiz",
                small_text="actual",
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Aggiornamento",
                large_text="aggiornare ",
                medium_text="aggiorPc",
                small_text="aggior",
            )
        if text_id == "updt_version":
            wait = True
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ver " + msg,
                medium_text=msg,
                small_text=msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ver " + msg,
                medium_text=msg,
                small_text=msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Vers " + msg,
                medium_text=msg,
                small_text=msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ver " + msg,
                medium_text=msg,
                small_text=msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Ver " + msg,
                medium_text=msg,
                small_text=msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Versione: " + msg,
                large_text="Vers " + msg,
                medium_text=msg,
                small_text=msg,
            )
        if text_id == "updt_picochess":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Restart and update Picochess",  # 30
                large_text="Update Pico",  # 11
                medium_text="Upd Pico",  # 8
                small_text="Update",  # 6
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Riavvia e aggiorna Picochess",  # 31
                large_text="Aggiorna",  # 8
                medium_text="Aggiorna",  # 8
                small_text="Agg",  # 3
            )
            detxt = entxt
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Opnieuw opstarten en bijwerken",  # 32
                large_text="Bijwerken",  # 9
                medium_text="Update",  # 6
                small_text="Upd",  # 3
            )
            frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Reiniciar y actualizar PicoChess",
                large_text="Act Pico  ",
                medium_text="Act Pico",
                small_text="Actual",
            )
        if text_id == "power_updt_engines":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="Replace engines with latest",  # 30
                large_text="Upd engines",  # 11
                medium_text="Updt Eng",  # 8
                small_text="UpdEng",  # 6
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Sostituisci con ultimi motori",  # 32
                large_text="Sostitui",  # 8
                medium_text="Sostitui",  # 8
                small_text="Sos",  # 3
            )
            detxt = nltxt = frtxt = entxt
            estxt = Dgt.DISPLAY_TEXT(
                web_text="Actualizar motores a última versión",
                large_text="Act motores",
                medium_text="ActMot ",
                small_text="ActMt",
            )
        if text_id == "bat_percent":
            entxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Batt " + msg,
                medium_text="batt" + msg,
                small_text="b" + msg,
            )
            detxt = Dgt.DISPLAY_TEXT(
                web_text="Ladezustand" + msg,
                large_text="Batt " + msg,
                medium_text="batt" + msg,
                small_text="b" + msg,
            )
            nltxt = Dgt.DISPLAY_TEXT(
                web_text="Batterijpercentage " + msg,
                large_text="accu" + msg,
                medium_text="accu" + msg,
                small_text="b" + msg,
            )
            frtxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Batt " + msg,
                medium_text="batt" + msg,
                small_text="b" + msg,
            )
            estxt = Dgt.DISPLAY_TEXT(
                web_text="",
                large_text="Bat " + msg,
                medium_text="bat" + msg,
                small_text="b" + msg,
            )
            ittxt = Dgt.DISPLAY_TEXT(
                web_text="Stato della batteria: " + msg,
                large_text="Batt " + msg,
                medium_text="batt" + msg,
                small_text="b" + msg,
            )
        for txt in [entxt, detxt, nltxt, frtxt, estxt, ittxt]:
            if txt:
                txt.wait = wait
                txt.beep = beep
                txt.maxtime = maxtime
                txt.devs = devs
        if entxt is None:
            beep = self.bl(BeepLevel.YES)
            entxt = Dgt.DISPLAY_TEXT(
                web_text=text_id,
                large_text=text_id,
                medium_text=text_id,
                small_text=text_id,
                wait=False,
                beep=beep,
                maxtime=0,
                devs=devs,
            )
            logger.warning("unknown text_id %s", text_id)

        if self.language == "de" and detxt is not None:
            return self.capital_text(detxt)
        if self.language == "nl" and nltxt is not None:
            return self.capital_text(nltxt)
        if self.language == "fr" and frtxt is not None:
            return self.capital_text(frtxt)
        if self.language == "es" and estxt is not None:
            return self.capital_text(estxt)
        if self.language == "it" and ittxt is not None:
            return self.capital_text(ittxt)
        return self.capital_text(entxt)
