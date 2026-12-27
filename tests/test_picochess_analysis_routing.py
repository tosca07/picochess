import ast
import asyncio
import unittest
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call, patch

import chess
import chess.engine
import chess.variant

import mainloop
import dgt.display
from analysis_policy import (
    AnalysisCycleAction,
    AnalysisCycleContext,
    AnalysisSourceAction,
    AnalysisSourceContext,
    GameEndAnalysisContext,
    TutorAnalysisContext,
    decide_analysis_cycle_action,
    decide_analysis_source,
    decide_game_end_analysis_stop,
    decide_tutor_analysis,
    selected_engine_analysis_multipv,
    should_stop_analysis_after_game_end,
    tutor_analysis_allowed,
)
from analysis_depth import depth_gated_analysis_info, selected_engine_analysis_depth
from web_analysis import web_analysis_payload
from board_position import board_fen_after_move, previous_position_matching_board_fen
from position_setup import (
    RK_STARTING_BOARD_FEN,
    live_pgn_prefix,
    loaded_pgn_interaction_mode,
    mame_requires_fresh_fen_root,
    pending_set_position_fen_action,
    pgn_with_board_as_fresh_root,
    set_position_new_game_code,
    setup_position_game,
    should_load_pgn_moves,
    should_preserve_loaded_pgn_history,
    should_preserve_set_position_history,
)
from move_policy import (
    analysis_event_matches_position,
    engine_move_event_matches_state,
    remote_move_matches_current_position,
    should_block_takeback,
    should_process_sliding_move,
    should_reject_user_move_after_game_end,
    should_resume_clock_after_rejected_engine_move,
    should_resume_game_after_takeback,
    should_show_setpieces_after_lift_timeout,
    user_move_pre_search_messages,
    user_move_request_matches_position,
    user_move_task_matches_position,
)

from dgt.api import Event, EventApi, Message
from dgt.util import Mode, PicoCoach, PicoComment, PlayMode
from mainloop import (
    rollback_picotutor_for_alternative,
    should_report_local_timeout,
)
from picostate import PicochessState
from picotutor import PicoTutor
from uci.engine import AnalyserStopOutcome, UciShell


def start_patch(test_case, target, attribute, replacement):
    patcher = patch.object(target, attribute, replacement)
    patcher.start()
    test_case.addCleanup(patcher.stop)


class TestLocalTimeoutPolicy(unittest.TestCase):
    def test_local_timeout_is_reported(self):
        self.assertTrue(should_report_local_timeout(False))

    def test_online_timeout_is_left_to_server(self):
        self.assertFalse(should_report_local_timeout(True))

    def test_local_timeout_is_reported_only_once(self):
        self.assertFalse(should_report_local_timeout(False, already_reported=True))


class TestRepeatedLocalTimeoutHandling(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        start_patch(
            self,
            mainloop.ModeInfo,
            "get_online_mode",
            Mock(return_value=False),
        )
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            position_checkpoint_restore_pending=False,
            stop_clock=AsyncMock(),
            local_timeout_reported=False,
        )

    async def test_only_first_local_flag_fall_is_reported(self):
        event = Event.OUT_OF_TIME(color=chess.WHITE)

        await self.controller.process_main_events(event)
        await self.controller.process_main_events(event)

        self.assertEqual(1, self.controller.state.stop_clock.await_count)
        self.assertEqual(1, self.show.await_count)
        self.assertTrue(self.controller.state.local_timeout_reported)
        self.assertTrue(
            all(
                isinstance(args[0], Message.LOST_ON_TIME)
                for args, _ in self.show.await_args_list
            )
        )


class TestNewGameHistoryLifecycle(unittest.IsolatedAsyncioTestCase):
    async def test_new_game_invalidates_preserved_history_before_move_cleanup(self):
        controller = object.__new__(mainloop.MainLoop)
        old_scope = {"gameid": "old", "revision": 1}
        controller.shared = {
            "preserved_mame_history": {"pgn": "1. e4 *"},
            "web_history_scope": old_scope,
        }
        controller.state = SimpleNamespace(position_checkpoint_restore_pending=False, game_generation=0)
        controller.state.local_timeout_reported = True
        controller.engine = SimpleNamespace(is_mame_engine=lambda: False)
        controller._clear_set_position_ack = Mock()
        controller._clear_position_checkpoint = Mock()

        class StopAfterHistoryCheck(Exception):
            pass

        async def check_history_before_continuing():
            self.assertNotIn("preserved_mame_history", controller.shared)
            self.assertNotEqual(old_scope, controller.shared["web_history_scope"])
            self.assertFalse(controller.state.local_timeout_reported)
            raise StopAfterHistoryCheck

        controller.get_rid_of_engine_move = check_history_before_continuing

        with self.assertRaises(StopAfterHistoryCheck):
            await controller.process_main_events(Event.NEW_GAME(pos960=518))


class TestPicochessAnalysisRouting(unittest.TestCase):
    def test_takeback_scan_returns_nearest_earlier_repeated_position(self):
        game = chess.Board()
        knight_cycle = ("g1f3", "g8f6", "f3g1", "f6g8")
        for move in knight_cycle * 2:
            game.push_uci(move)

        previous = previous_position_matching_board_fen(game, chess.STARTING_BOARD_FEN)

        self.assertIsNotNone(previous)
        self.assertEqual(4, len(previous.move_stack))
        self.assertEqual(chess.STARTING_BOARD_FEN, previous.board_fen())

    def test_takeback_scan_does_not_match_current_or_unknown_position(self):
        game = chess.Board()
        game.push_uci("e2e4")

        self.assertIsNone(
            previous_position_matching_board_fen(game, game.board_fen())
        )
        self.assertIsNone(
            previous_position_matching_board_fen(game, "8/8/8/8/8/8/8/8")
        )

    def test_depth_gate_passes_first_line_and_preserves_the_original_list(self):
        best_seen_depth = Mock()
        best_seen_depth.is_better.return_value = True
        game = chess.Board()
        info_list = [{"depth": 12}, {"depth": 11}]

        result = depth_gated_analysis_info(best_seen_depth, info_list, game.fen(), game)

        self.assertIs(info_list, result)
        best_seen_depth.is_better.assert_called_once_with(info_list[0], game.fen(), game)

    def test_depth_gate_suppresses_rejected_analysis(self):
        game = chess.Board()
        info_list = [{"depth": 12}]
        best_seen_depth = Mock()
        best_seen_depth.is_better.return_value = False

        result = depth_gated_analysis_info(
            best_seen_depth, info_list, game.fen(), game
        )

        self.assertIsNone(result)
        best_seen_depth.is_better.assert_called_once_with(
            info_list[0], game.fen(), game
        )

    def test_depth_gate_preserves_accepted_empty_analysis(self):
        game = chess.Board()
        for info_list in (None, []):
            with self.subTest(info_list=info_list):
                best_seen_depth = Mock()
                best_seen_depth.is_better.return_value = True

                result = depth_gated_analysis_info(
                    best_seen_depth, info_list, game.fen(), game
                )

                self.assertIs(info_list, result)
                best_seen_depth.is_better.assert_called_once_with(
                    None, game.fen(), game
                )

    def test_position_tagged_analysis_events_reject_stale_positions(self):
        self.assertTrue(analysis_event_matches_position("current", "current"))
        self.assertFalse(analysis_event_matches_position("previous", "current"))

    def test_keyboard_preview_matches_full_history_copy_without_mutating_game(self):
        game = chess.Board()
        game.push_uci("e2e4")
        game.push_uci("e7e5")
        history = tuple(game.move_stack)
        move = chess.Move.from_uci("g1f3")
        expected = game.copy(stack=True)
        expected.push(move)

        self.assertEqual(expected.board_fen(), board_fen_after_move(game, move))
        self.assertEqual(history, tuple(game.move_stack))

    def test_keyboard_preview_preserves_atomic_capture_effects(self):
        game = chess.variant.AtomicBoard("7k/8/8/3p4/4P3/8/8/K7 w - - 0 1")
        move = chess.Move.from_uci("e4d5")
        expected = game.copy(stack=True)
        expected.push(move)

        self.assertEqual(expected.board_fen(), board_fen_after_move(game, move))
        self.assertEqual([], game.move_stack)

    def test_legacy_untagged_analysis_events_remain_compatible(self):
        legacy_events = (
            Event.NEW_DEPTH(depth=12),
            Event.NEW_PV(pv=[chess.Move.from_uci("e2e4")]),
            Event.NEW_SCORE(score=25, mate=0),
        )

        for event in legacy_events:
            with self.subTest(event=event):
                self.assertFalse(hasattr(event, "fen"))
                self.assertTrue(analysis_event_matches_position(getattr(event, "fen", None), "current"))

    def test_position_tagged_best_move_rejects_stale_position(self):
        event = Event.BEST_MOVE(
            move=chess.Move.from_uci("e7e5"),
            ponder=None,
            inbook=False,
            fen="previous",
            search_revision=3,
        )

        self.assertFalse(analysis_event_matches_position(event.fen, "current"))
        self.assertEqual(3, event.search_revision)

    def test_legacy_untagged_best_move_remains_compatible(self):
        event = Event.BEST_MOVE(
            move=chess.Move.from_uci("e7e5"),
            ponder=None,
            inbook=False,
        )

        self.assertFalse(hasattr(event, "fen"))
        self.assertFalse(hasattr(event, "search_revision"))
        self.assertTrue(analysis_event_matches_position(getattr(event, "fen", None), "current"))

    def test_user_move_task_requires_position_revision_and_no_pending_engine_move(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        board.push(move)
        current_fen = board.fen()

        self.assertTrue(
            user_move_task_matches_position(move, current_fen, 1, board, current_fen, 1, None)
        )
        self.assertFalse(
            user_move_task_matches_position(move, current_fen, 1, board, current_fen, 2, None)
        )
        self.assertFalse(
            user_move_task_matches_position(move, current_fen, 1, board, current_fen, 1, "pending")
        )

        board.pop()
        board.push(move)
        self.assertFalse(user_move_task_matches_position(move, current_fen, 1, board, board.fen(), 2, None))

    def test_rebased_user_move_position_is_owned_without_its_move_stack(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        board.push(move)
        rebased = board.copy(stack=False)
        current_fen = rebased.fen()

        self.assertFalse(
            user_move_task_matches_position(move, current_fen, 1, rebased, current_fen, 1, None)
        )
        self.assertTrue(
            user_move_task_matches_position(
                move, current_fen, 1, rebased, current_fen, 1, None, require_last_move=False
            )
        )
        self.assertFalse(
            user_move_task_matches_position(
                move, current_fen, 1, rebased, current_fen, 2, None, require_last_move=False
            )
        )

    def test_uncommitted_user_move_requires_legal_move_fen_and_revision(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        current_fen = board.fen()

        self.assertTrue(
            user_move_request_matches_position(
                move, current_fen, 3, None, board, current_fen, 3, None
            )
        )
        self.assertFalse(
            user_move_request_matches_position(
                move, current_fen, 3, None, board, current_fen, 4, None
            )
        )
        self.assertFalse(
            user_move_request_matches_position(
                move, current_fen, 3, None, board, current_fen, 3, "pending"
            )
        )
        self.assertTrue(
            user_move_request_matches_position(
                move, current_fen, 3, "pending", board, current_fen, 3, "pending"
            )
        )
        self.assertFalse(
            user_move_request_matches_position(
                move, current_fen, 3, "pending", board, current_fen, 3, "replacement"
            )
        )
        board.push(move)
        self.assertFalse(
            user_move_request_matches_position(
                move, current_fen, 3, None, board, board.fen(), 3, None
            )
        )

    def test_engine_move_event_requires_latest_search_and_no_pending_move(self):
        self.assertTrue(engine_move_event_matches_state("current", "current", 4, 4, None))
        self.assertFalse(engine_move_event_matches_state("current", "current", 3, 4, None))
        self.assertFalse(engine_move_event_matches_state("previous", "current", 4, 4, None))
        self.assertFalse(engine_move_event_matches_state("current", "current", 4, 4, "pending"))

    def test_legacy_engine_move_revision_remains_compatible(self):
        self.assertTrue(engine_move_event_matches_state(None, "current", None, 4, None))

    def test_rejected_engine_move_only_resumes_unclaimed_stopped_clock(self):
        self.assertTrue(should_resume_clock_after_rejected_engine_move(True, False, None))
        self.assertFalse(should_resume_clock_after_rejected_engine_move(False, False, None))
        self.assertFalse(should_resume_clock_after_rejected_engine_move(True, True, None))
        self.assertFalse(should_resume_clock_after_rejected_engine_move(True, False, "pending"))

    def test_analysis_cycle_action_preserves_early_exit_side_effect_boundaries(self):
        cases = (
            (False, False, AnalysisCycleAction.CONTINUE),
            (False, True, AnalysisCycleAction.STOP_AFTER_GAME_END),
            (True, False, AnalysisCycleAction.RECONCILE_CHECKPOINT_RESTORE),
            (True, True, AnalysisCycleAction.RECONCILE_CHECKPOINT_RESTORE),
        )
        for checkpoint_pending, game_end_stopped, expected in cases:
            with self.subTest(
                checkpoint_pending=checkpoint_pending,
                game_end_stopped=game_end_stopped,
            ):
                self.assertEqual(
                    expected,
                    decide_analysis_cycle_action(
                        AnalysisCycleContext(
                            checkpoint_restore_pending=checkpoint_pending,
                            game_end_analysis_stopped=game_end_stopped,
                        )
                    ),
                )

    def test_analysis_source_matrix_preserves_existing_branch_precedence(self):
        def previous_source_selection(
            tutor_is_primary,
            engine_plays,
            pgn_mode,
            is_user_turn,
            engine_thinking,
            tutor_analyser_available,
        ):
            if tutor_is_primary:
                return AnalysisSourceAction.TUTOR_PRIMARY
            if not engine_plays and not pgn_mode:
                return AnalysisSourceAction.ENGINE_NON_PLAYING
            if not pgn_mode:
                if not is_user_turn and engine_thinking:
                    return AnalysisSourceAction.ENGINE_THINKING
                if tutor_analyser_available:
                    return AnalysisSourceAction.TUTOR_WEB_ONLY
                return AnalysisSourceAction.ENGINE_CURRENT
            return AnalysisSourceAction.NONE

        for values in product((False, True), repeat=6):
            with self.subTest(
                tutor_is_primary=values[0],
                engine_plays=values[1],
                pgn_mode=values[2],
                is_user_turn=values[3],
                engine_thinking=values[4],
                tutor_analyser_available=values[5],
            ):
                self.assertEqual(
                    previous_source_selection(*values),
                    decide_analysis_source(AnalysisSourceContext(*values)),
                )

    def test_web_analysis_payload_keeps_english_san_for_browser_figurines(self):
        board = chess.Board()
        info_list = [
            {
                "depth": 10,
                "score": chess.engine.PovScore(chess.engine.Cp(25), chess.WHITE),
                "pv": [chess.Move.from_uci("g1f3"), chess.Move.from_uci("g8f6")],
            }
        ]

        payload = web_analysis_payload(info_list, board.fen(), "engine")

        self.assertEqual(["Nf3", "Nf6"], payload["pv"])

        king_board = chess.Board("4k3/8/8/8/8/8/8/4K3 w - - 0 1")
        king_info = [{
            "depth": 10,
            "score": chess.engine.PovScore(chess.engine.Cp(25), chess.WHITE),
            "pv": [chess.Move.from_uci("e1e2")],
        }]
        self.assertEqual(
            ["Ke2"], web_analysis_payload(king_info, king_board.fen(), "engine")["pv"]
        )

    @patch("analysis_depth.platform.machine", return_value="aarch64")
    def test_aarch64_non_playing_modes_cap_selected_engine_depth(self, _machine):
        self.assertEqual(30, selected_engine_analysis_depth(engine_plays=False))

    @patch("analysis_depth.platform.machine", return_value="aarch64")
    def test_aarch64_playing_modes_keep_selected_engine_depth(self, _machine):
        self.assertEqual(40, selected_engine_analysis_depth(engine_plays=True))

    @patch("analysis_depth.platform.machine", return_value="x86_64")
    def test_desktop_non_playing_modes_keep_selected_engine_depth(self, _machine):
        self.assertEqual(40, selected_engine_analysis_depth(engine_plays=False))

    def test_ponder_requests_three_lines_from_capable_engine(self):
        option = chess.engine.Option("MultiPV", "spin", 1, 1, 500, None)

        self.assertEqual(3, selected_engine_analysis_multipv(Mode.PONDER, {"MultiPV": option}))

    def test_ponder_caps_request_to_engine_multipv_maximum(self):
        option = chess.engine.Option("MultiPV", "spin", 1, 1, 2, None)

        self.assertEqual(2, selected_engine_analysis_multipv(Mode.PONDER, {"MultiPV": option}))

    def test_ponder_keeps_single_pv_when_engine_has_no_multipv_option(self):
        self.assertIsNone(selected_engine_analysis_multipv(Mode.PONDER, {}))

    def test_move_entry_and_replay_modes_request_three_lines(self):
        option = chess.engine.Option("MultiPV", "spin", 1, 1, 500, None)

        for mode in (Mode.ANALYSIS, Mode.KIBITZ, Mode.PGNREPLAY):
            with self.subTest(mode=mode):
                self.assertEqual(3, selected_engine_analysis_multipv(mode, {"MultiPV": option}))

    def test_other_modes_keep_selected_engine_single_pv(self):
        option = chess.engine.Option("MultiPV", "spin", 1, 1, 500, None)

        for mode in (Mode.NORMAL, Mode.BRAIN, Mode.TRAINING, Mode.OBSERVE):
            with self.subTest(mode=mode):
                self.assertIsNone(selected_engine_analysis_multipv(mode, {"MultiPV": option}))

    def test_web_analysis_payload_carries_three_lines_and_mirrors_pv1(self):
        board = chess.Board()
        info_list = [
            {
                "multipv": 1,
                "depth": 18,
                "score": chess.engine.PovScore(chess.engine.Cp(35), chess.WHITE),
                "pv": [chess.Move.from_uci("e2e4"), chess.Move.from_uci("e7e5")],
            },
            {
                "multipv": 2,
                "depth": 17,
                "score": chess.engine.PovScore(chess.engine.Cp(20), chess.WHITE),
                "pv": [chess.Move.from_uci("d2d4"), chess.Move.from_uci("d7d5")],
            },
            {
                "multipv": 3,
                "depth": 16,
                "score": chess.engine.PovScore(chess.engine.Cp(10), chess.WHITE),
                "pv": [chess.Move.from_uci("c2c4"), chess.Move.from_uci("e7e5")],
            },
            {
                "multipv": 4,
                "depth": 15,
                "score": chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE),
                "pv": [chess.Move.from_uci("g1f3"), chess.Move.from_uci("d7d5")],
            },
        ]

        payload = web_analysis_payload(info_list, board.fen(), "tutor", suppress_engine_line=True)

        self.assertEqual(3, len(payload["lines"]))
        self.assertEqual([1, 2, 3], [line["multipv"] for line in payload["lines"]])
        self.assertEqual(["e4", "e5"], payload["lines"][0]["pv"])
        self.assertEqual(["d4", "d5"], payload["lines"][1]["pv"])
        self.assertEqual(["c4", "e5"], payload["lines"][2]["pv"])
        self.assertEqual(payload["lines"][0]["depth"], payload["depth"])
        self.assertEqual(payload["lines"][0]["score"], payload["score"])
        self.assertEqual(payload["lines"][0]["mate"], payload["mate"])
        self.assertEqual(payload["lines"][0]["pv"], payload["pv"])
        self.assertEqual("tutor", payload["source"])
        self.assertTrue(payload["suppress_engine_line"])

    def test_web_analysis_payload_filters_incomplete_lines(self):
        info_list = [
            {
                "multipv": 1,
                "depth": 2,
                "score": chess.engine.PovScore(chess.engine.Cp(12), chess.WHITE),
                "pv": [chess.Move.from_uci("e2e4")],
            },
            {"multipv": 2, "depth": 2, "pv": [chess.Move.from_uci("d2d4")]},
        ]

        payload = web_analysis_payload(info_list, chess.Board().fen(), "engine")

        self.assertEqual(1, len(payload["lines"]))
        self.assertEqual(1, payload["lines"][0]["multipv"])
        self.assertEqual(payload["lines"][0]["pv"], payload["pv"])

    def test_web_analysis_payload_waits_for_complete_pv1(self):
        info_list = [
            {"multipv": 1, "depth": 2, "pv": [chess.Move.from_uci("e2e4")]},
            {
                "multipv": 2,
                "depth": 2,
                "score": chess.engine.PovScore(chess.engine.Cp(12), chess.WHITE),
                "pv": [chess.Move.from_uci("d2d4")],
            },
        ]

        self.assertIsNone(web_analysis_payload(info_list, chess.Board().fen(), "engine"))

    def test_unfinished_custom_fen_load_returns_to_normal_play(self):
        mode = loaded_pgn_interaction_mode(
            previous_mode=Mode.KIBITZ,
            start_replay=False,
            has_custom_fen=True,
            loaded_game_finished=False,
        )

        self.assertEqual(Mode.NORMAL, mode)

    def test_unfinished_custom_fen_load_preserves_previous_playing_mode(self):
        mode = loaded_pgn_interaction_mode(
            previous_mode=Mode.BRAIN,
            start_replay=False,
            has_custom_fen=True,
            loaded_game_finished=False,
        )

        self.assertEqual(Mode.BRAIN, mode)

    def test_finished_custom_fen_load_uses_kibitz(self):
        mode = loaded_pgn_interaction_mode(
            previous_mode=Mode.NORMAL,
            start_replay=False,
            has_custom_fen=True,
            loaded_game_finished=True,
        )

        self.assertEqual(Mode.KIBITZ, mode)

    def test_pgn_replay_takes_precedence_over_unfinished_custom_fen(self):
        mode = loaded_pgn_interaction_mode(
            previous_mode=Mode.NORMAL,
            start_replay=True,
            has_custom_fen=True,
            loaded_game_finished=False,
        )

        self.assertEqual(Mode.PGNREPLAY, mode)

    def test_pgn_load_applies_all_moves_without_picostop(self):
        self.assertTrue(should_load_pgn_moves(stop_at_halfmove=None))

    def test_pgn_load_honors_positive_picostop(self):
        self.assertTrue(should_load_pgn_moves(stop_at_halfmove=2))

    def test_picostop_zero_does_not_load_moves(self):
        self.assertFalse(should_load_pgn_moves(stop_at_halfmove=0))

    def test_picostop_live_tree_matches_loaded_prefix_without_changing_replay(self):
        board = chess.Board()
        for move in ("e4", "e5", "Nf3", "Nc6"):
            board.push_san(move)
        source = chess.pgn.Game.from_board(board)
        source.headers["PicoStop"] = "1"
        source.add_variation(chess.Move.from_uci("d2d4"))
        source[0].comment = "Keep this note"
        source[0].add_variation(chess.Move.from_uci("c7c5"))

        live = live_pgn_prefix(source, 1)
        self.assertEqual(["e2e4"], [move.uci() for move in live.mainline_moves()])
        self.assertEqual(chess.BLACK, live.end().board().turn)
        self.assertEqual("Keep this note", live.end().comment)
        self.assertEqual(2, len(live.variations))
        self.assertNotIn("PicoStop", live.headers)
        self.assertEqual("1", source.headers["PicoStop"])
        self.assertEqual(board.fen(), source.end().board().fen())
        self.assertEqual(2, len(source[0].variations))

    def test_picostop_is_relative_to_custom_root_and_zero_keeps_only_root(self):
        root = chess.Board("4k3/8/8/8/8/8/P7/4K3 b - - 0 42")
        board = root.copy()
        board.push_san("Kd7")
        board.push_san("a4")
        source = chess.pgn.Game.from_board(board)
        for stop in (0, 1, 2, 20):
            with self.subTest(stop=stop):
                source.headers["PicoStop"] = str(stop)
                live = live_pgn_prefix(source, stop)
                self.assertEqual(root.fen(), live.board().fen())
                self.assertEqual(board.move_stack[:stop], list(live.mainline_moves()))
                self.assertNotIn("PicoStop", live.headers)

    def test_read_game_history_policy_is_limited_to_pos_only_mame(self):
        self.assertTrue(
            should_preserve_loaded_pgn_history(False, False, False, False)
        )
        self.assertTrue(
            should_preserve_loaded_pgn_history(True, False, True, True)
        )
        self.assertFalse(
            should_preserve_loaded_pgn_history(True, False, True, False)
        )
        self.assertTrue(
            should_preserve_loaded_pgn_history(True, False, False, False)
        )
        self.assertTrue(
            should_preserve_loaded_pgn_history(True, True, True, False)
        )

    def test_only_pos_without_edit_requires_fresh_mame_root(self):
        self.assertTrue(mame_requires_fresh_fen_root(True, True, False))
        self.assertFalse(mame_requires_fresh_fen_root(True, True, True))
        self.assertFalse(mame_requires_fresh_fen_root(True, False, False))
        self.assertFalse(mame_requires_fresh_fen_root(False, True, False))

    def test_rebased_loaded_pgn_keeps_headers_but_replaces_setup(self):
        source = chess.pgn.Game()
        source.headers["Event"] = "Loaded game"
        board = source.board()
        board.push_uci("e2e4")
        final_fen = board.fen()

        rebased = pgn_with_board_as_fresh_root(source, board)

        self.assertEqual("Loaded game", rebased.headers["Event"])
        self.assertEqual("1", rebased.headers["SetUp"])
        self.assertEqual(final_fen, rebased.headers["FEN"])
        self.assertEqual([], list(rebased.mainline_moves()))

    def test_set_position_preserves_selected_pgn_prefix(self):
        selected_game = chess.Board("4k3/8/8/8/8/8/P7/4K3 w - - 0 1")
        selected_game.push_uci("a2a4")

        live_game = setup_position_game(
            selected_game.fen(),
            uci960=False,
            event_game=selected_game,
        )

        self.assertEqual(selected_game.fen(), live_game.fen())
        self.assertEqual(selected_game.move_stack, live_game.move_stack)
        self.assertEqual(selected_game.root().fen(), live_game.root().fen())

    def test_set_position_can_use_selected_fen_as_fresh_root(self):
        selected_game = chess.Board("4k3/8/8/8/8/8/P7/4K3 w - - 0 1")
        selected_game.push_uci("a2a4")

        live_game = setup_position_game(
            selected_game.fen(),
            uci960=False,
            event_game=selected_game,
            preserve_history=False,
        )

        self.assertEqual(selected_game.fen(), live_game.fen())
        self.assertEqual([], live_game.move_stack)
        self.assertEqual(selected_game.fen(), live_game.root().fen())

    def test_set_position_history_policy_is_limited_to_pos_only_mame(self):
        selected_game = chess.Board()
        selected_game.push_uci("e2e4")

        self.assertTrue(
            should_preserve_set_position_history(
                selected_game,
                is_mame_engine=False,
                supports_position=False,
                supports_edit=False,
            )
        )
        self.assertTrue(
            should_preserve_set_position_history(
                selected_game,
                is_mame_engine=True,
                supports_position=True,
                supports_edit=True,
            )
        )
        self.assertFalse(
            should_preserve_set_position_history(
                selected_game,
                is_mame_engine=True,
                supports_position=True,
                supports_edit=False,
            )
        )
        self.assertTrue(
            should_preserve_set_position_history(
                selected_game,
                is_mame_engine=True,
                supports_position=False,
                supports_edit=False,
            )
        )

    def test_scan_position_is_a_fresh_root_without_history(self):
        fen = "4k3/8/8/8/8/8/P7/4K3 b - - 0 1"

        live_game = setup_position_game(fen, uci960=False, event_game=None)

        self.assertEqual(fen, live_game.fen())
        self.assertEqual([], live_game.move_stack)
        self.assertEqual(fen, live_game.root().fen())

    def test_standard_start_set_position_routes_to_new_game(self):
        self.assertEqual(
            518,
            set_position_new_game_code(chess.STARTING_FEN, uci960=False, variant="chess"),
        )

    def test_chess960_start_set_position_routes_to_its_new_game(self):
        board = chess.Board.from_chess960_pos(0)

        self.assertEqual(
            0,
            set_position_new_game_code(board.fen(), uci960=True, variant="chess"),
        )
        self.assertIsNone(
            set_position_new_game_code(board.fen(), uci960=False, variant="chess"),
        )

    def test_racing_kings_start_set_position_routes_to_new_game(self):
        fen = f"{RK_STARTING_BOARD_FEN} w - - 0 1"

        self.assertEqual(518, set_position_new_game_code(fen, uci960=False, variant="racingkings"))

    def test_non_start_set_position_remains_a_setup(self):
        self.assertIsNone(
            set_position_new_game_code(
                "8/8/8/8/8/8/4K3/7k w - - 0 1",
                uci960=False,
                variant="chess",
            )
        )

    def test_pending_set_position_treats_start_as_new_game(self):
        action, new_game_code = pending_set_position_fen_action(
            chess.STARTING_BOARD_FEN,
            chess.STARTING_BOARD_FEN,
            allow_chess960=False,
            variant="chess",
        )

        self.assertEqual("new_game", action)
        self.assertEqual(518, new_game_code)

    def test_pending_set_position_accepts_only_its_target(self):
        target = "8/8/8/8/8/8/4K3/7k"

        self.assertEqual(
            ("target", None),
            pending_set_position_fen_action(
                target,
                target,
                allow_chess960=False,
                variant="chess",
            ),
        )

    def test_pending_set_position_waits_on_move_or_takeback_positions(self):
        target = chess.Board()
        target.push_uci("e2e4")
        historical_position = target.board_fen()
        target.push_uci("e7e5")
        move_position = target.copy()
        move_position.push_uci("g1f3")

        for intermediate_fen in (move_position.board_fen(), historical_position):
            with self.subTest(fen=intermediate_fen):
                self.assertEqual(
                    ("wait", None),
                    pending_set_position_fen_action(
                        intermediate_fen,
                        target.board_fen(),
                        allow_chess960=False,
                        variant="chess",
                    ),
                )

    def test_user_move_opening_is_queued_before_engine_search(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        game_before = board.copy()
        board.push(move)
        user_move_message = Message.USER_MOVE_DONE(
            move=move,
            fen=game_before.fen(),
            turn=game_before.turn,
            game=board,
        )
        opening_message = Message.SHOW_TEXT(text_string="King's Pawn Game")

        messages = user_move_pre_search_messages(
            user_move_message,
            opening_message=opening_message,
        )

        self.assertIs(messages[0], user_move_message)
        self.assertIs(messages[1], opening_message)

    def test_tutor_reveal_keeps_its_order_before_opening(self):
        user_move_message = Message.USER_MOVE_DONE(
            move=chess.Move.from_uci("e2e4"),
            fen=chess.Board().fen(),
            turn=chess.WHITE,
            game=chess.Board(),
        )
        tutor_move = chess.Move.from_uci("d2d4")
        opening_message = Message.SHOW_TEXT(text_string="Queen's Pawn Game")

        messages = user_move_pre_search_messages(
            user_move_message,
            tutor_reveal_move=tutor_move,
            opening_message=opening_message,
        )

        self.assertIs(messages[0], user_move_message)
        self.assertIsInstance(messages[1], Message.TUTOR_MOVE_REVEAL)
        self.assertEqual(messages[1].move, tutor_move)
        self.assertIs(messages[2], opening_message)

    def test_tutor_analysis_is_disabled_in_ponder_mode(self):
        self.assertFalse(tutor_analysis_allowed(Mode.PONDER, "chess"))
        self.assertFalse(
            decide_tutor_analysis(
                TutorAnalysisContext(
                    variant="chess",
                    interaction_mode=Mode.PONDER,
                    pgn_mode=False,
                    engine_should_skip_analyser=False,
                    engine_is_playing=False,
                    is_user_turn=True,
                )
            )
        )

    def test_non_playing_analysis_mode_still_prefers_tutor_when_allowed(self):
        self.assertTrue(tutor_analysis_allowed(Mode.ANALYSIS, "chess"))
        self.assertFalse(tutor_analysis_allowed(Mode.ANALYSIS, "atomic"))
        self.assertTrue(
            decide_tutor_analysis(
                TutorAnalysisContext(
                    variant="chess",
                    interaction_mode=Mode.ANALYSIS,
                    pgn_mode=False,
                    engine_should_skip_analyser=False,
                    engine_is_playing=False,
                    is_user_turn=True,
                )
            )
        )

    def test_playing_user_turn_prefers_tutor_for_cpu_saving(self):
        self.assertTrue(
            decide_tutor_analysis(
                TutorAnalysisContext(
                    variant="chess",
                    interaction_mode=Mode.NORMAL,
                    pgn_mode=False,
                    engine_should_skip_analyser=False,
                    engine_is_playing=True,
                    is_user_turn=True,
                )
            )
        )

    def test_playing_engine_turn_keeps_tutor_out_of_playing_search(self):
        self.assertFalse(
            decide_tutor_analysis(
                TutorAnalysisContext(
                    variant="chess",
                    interaction_mode=Mode.NORMAL,
                    pgn_mode=False,
                    engine_should_skip_analyser=False,
                    engine_is_playing=True,
                    is_user_turn=False,
                )
            )
        )

    def test_tutor_analysis_routing_matrix(self):
        """Lock every current input combination before routing is reorganized."""
        for mode, variant, pgn_mode, skip_engine, engine_plays, user_turn in product(
            Mode.items(),
            ("chess", "atomic"),
            (False, True),
            (False, True),
            (False, True),
            (False, True),
        ):
            expected = mode not in (Mode.PONDER, Mode.EXTERNAL) and variant == "chess" and (
                pgn_mode or skip_engine or not engine_plays or user_turn
            )
            with self.subTest(
                mode=mode,
                variant=variant,
                pgn_mode=pgn_mode,
                skip_engine=skip_engine,
                engine_plays=engine_plays,
                user_turn=user_turn,
            ):
                self.assertEqual(
                    expected,
                    decide_tutor_analysis(
                        TutorAnalysisContext(
                            interaction_mode=mode,
                            variant=variant,
                            pgn_mode=pgn_mode,
                            engine_should_skip_analyser=skip_engine,
                            engine_is_playing=engine_plays,
                            is_user_turn=user_turn,
                        )
                    ),
                )

    def test_ponder_always_allows_takeback(self):
        for guard in (
            {"take_back_locked": True},
            {"online_mode": True},
            {"emulation_mode": True},
            {
                "take_back_locked": True,
                "online_mode": True,
                "emulation_mode": True,
            },
        ):
            args = {
                "take_back_locked": False,
                "online_mode": False,
                "emulation_mode": False,
                "automatic_takeback": False,
                "ponder_mode": True,
            }
            args.update(guard)
            with self.subTest(guard=guard):
                self.assertFalse(should_block_takeback(**args))

    def test_normal_takeback_guards_remain_unchanged(self):
        self.assertTrue(should_block_takeback(True, False, False, False))
        self.assertTrue(should_block_takeback(False, True, False, False))
        self.assertTrue(should_block_takeback(False, False, True, False))
        self.assertFalse(should_block_takeback(False, False, True, True))
        self.assertFalse(should_block_takeback(False, False, False, False))

    def test_king_lift_reaches_setpieces_threshold_before_coach(self):
        self.assertTrue(should_show_setpieces_after_lift_timeout("K", is_hand_mode=False))
        self.assertTrue(should_show_setpieces_after_lift_timeout("k", is_hand_mode=True))

    def test_quick_switch_threshold_still_applies_to_non_hand_lifts(self):
        self.assertTrue(should_show_setpieces_after_lift_timeout("Q", is_hand_mode=False))
        self.assertFalse(should_show_setpieces_after_lift_timeout("Q", is_hand_mode=True))
        self.assertFalse(should_show_setpieces_after_lift_timeout("", is_hand_mode=False))

    def test_playing_mode_rejects_moves_after_declared_game_end(self):
        self.assertTrue(
            should_reject_user_move_after_game_end(
                interaction_mode=Mode.NORMAL,
                game_declared=True,
                game_ending="*",
            )
        )
        self.assertTrue(
            should_reject_user_move_after_game_end(
                interaction_mode=Mode.NORMAL,
                game_declared=False,
                game_ending="0-1",
            )
        )
        self.assertTrue(
            should_reject_user_move_after_game_end(
                interaction_mode=Mode.REMOTE,
                game_declared=False,
                game_ending="0-1",
            )
        )

    def test_non_playing_mode_can_still_review_after_game_end(self):
        self.assertFalse(
            should_reject_user_move_after_game_end(
                interaction_mode=Mode.ANALYSIS,
                game_declared=True,
                game_ending="0-1",
            )
        )

    def test_playing_mode_accepts_moves_when_game_has_no_result(self):
        self.assertFalse(
            should_reject_user_move_after_game_end(
                interaction_mode=Mode.NORMAL,
                game_declared=False,
                game_ending="*",
            )
        )

    def test_sliding_move_cannot_mutate_ended_playing_game(self):
        self.assertFalse(
            should_process_sliding_move(
                interaction_mode=Mode.NORMAL,
                game_declared=False,
                game_ending="1-0",
            )
        )

    def test_sliding_move_remains_available_during_active_game(self):
        self.assertTrue(
            should_process_sliding_move(
                interaction_mode=Mode.NORMAL,
                game_declared=False,
                game_ending="*",
            )
        )

    def test_non_playing_mode_keeps_sliding_after_game_end(self):
        self.assertTrue(
            should_process_sliding_move(
                interaction_mode=Mode.ANALYSIS,
                game_declared=True,
                game_ending="1-0",
            )
        )

    def test_takeback_reopens_a_finished_game_at_a_playable_position(self):
        self.assertTrue(
            should_resume_game_after_takeback(
                game_over=False,
                game_declared=False,
                game_ending="1-0",
            )
        )
        self.assertTrue(
            should_resume_game_after_takeback(
                game_over=False,
                game_declared=True,
                game_ending="*",
            )
        )

    def test_takeback_does_not_reopen_a_terminal_or_active_game(self):
        self.assertFalse(
            should_resume_game_after_takeback(
                game_over=True,
                game_declared=False,
                game_ending="1-0",
            )
        )
        self.assertFalse(
            should_resume_game_after_takeback(
                game_over=False,
                game_declared=False,
                game_ending="*",
            )
        )

    def test_playing_mode_stops_analysis_after_game_end(self):
        self.assertTrue(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.NORMAL,
                game_over=True,
                game_declared=False,
                game_ending="*",
            )
        )
        self.assertTrue(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.BRAIN,
                game_over=False,
                game_declared=True,
                game_ending="*",
            )
        )
        self.assertTrue(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.TRAINING,
                game_over=False,
                game_declared=False,
                game_ending="1-0",
            )
        )

    def test_non_playing_mode_can_still_analyse_finished_positions(self):
        self.assertFalse(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.ANALYSIS,
                game_over=True,
                game_declared=True,
                game_ending="0-1",
            )
        )
        self.assertFalse(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.PONDER,
                game_over=True,
                game_declared=False,
                game_ending="1-0",
            )
        )

    def test_playing_mode_keeps_analysis_available_during_active_game(self):
        self.assertFalse(
            should_stop_analysis_after_game_end(
                interaction_mode=Mode.NORMAL,
                game_over=False,
                game_declared=False,
                game_ending="*",
            )
        )

    def test_game_end_analysis_stop_matrix(self):
        """Keep playing and review modes distinct for every game-end signal."""
        playing_modes = (Mode.NORMAL, Mode.BRAIN, Mode.TRAINING)
        for mode, game_over, game_declared, game_ending in product(
            Mode.items(),
            (False, True),
            (False, True),
            (None, "*", "1-0"),
        ):
            has_ended = game_over or game_declared or game_ending == "1-0"
            expected = mode in playing_modes and has_ended
            with self.subTest(
                mode=mode,
                game_over=game_over,
                game_declared=game_declared,
                game_ending=game_ending,
            ):
                self.assertEqual(
                    expected,
                    should_stop_analysis_after_game_end(
                        interaction_mode=mode,
                        game_over=game_over,
                        game_declared=game_declared,
                        game_ending=game_ending,
                    ),
                )
                self.assertEqual(
                    expected,
                    decide_game_end_analysis_stop(
                        GameEndAnalysisContext(
                            interaction_mode=mode,
                            game_over=game_over,
                            game_declared=game_declared,
                            game_ending=game_ending,
                        )
                    ),
                )

    def test_remote_move_matches_current_live_position(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        posted = board.copy()
        posted.push(move)

        self.assertTrue(remote_move_matches_current_position(move, posted.fen(), board))

    def test_remote_move_rejects_stale_pgn_position(self):
        live_board = chess.Board()
        live_board.push(chess.Move.from_uci("e2e4"))
        live_board.push(chess.Move.from_uci("e7e5"))

        stale_board = chess.Board()
        move = chess.Move.from_uci("d2d4")
        stale_board.push(move)

        self.assertFalse(remote_move_matches_current_position(move, stale_board.fen(), live_board))

    def test_remote_move_rejects_stale_illegal_move(self):
        live_board = chess.Board()
        live_board.push(chess.Move.from_uci("e2e4"))
        live_board.push(chess.Move.from_uci("e7e5"))

        stale_board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        stale_board.push(move)

        self.assertFalse(remote_move_matches_current_position(move, stale_board.fen(), live_board))

    def test_remote_move_without_fen_keeps_legacy_acceptance(self):
        self.assertTrue(
            remote_move_matches_current_position(
                chess.Move.from_uci("e2e4"),
                "",
                chess.Board(),
            )
        )


class TestPicochessAlternativeTutorRollback(unittest.IsolatedAsyncioTestCase):
    async def test_successful_rollback_does_not_force_resync(self):
        board = chess.Board()
        picotutor = Mock()
        picotutor.pop_last_move = AsyncMock(return_value=True)
        resync = AsyncMock()

        valid = await rollback_picotutor_for_alternative(picotutor, board, resync)

        self.assertTrue(valid)
        picotutor.pop_last_move.assert_awaited_once_with(board)
        resync.assert_not_awaited()

    async def test_failed_rollback_resynchronizes_before_replacement_search(self):
        board = chess.Board()
        picotutor = Mock()
        picotutor.pop_last_move = AsyncMock(return_value=False)
        resync = AsyncMock()

        valid = await rollback_picotutor_for_alternative(picotutor, board, resync)

        self.assertFalse(valid)
        picotutor.pop_last_move.assert_awaited_once_with(board)
        resync.assert_awaited_once_with()


class TestUserMoveSearchOwnership(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.think = AsyncMock()
        self.board = chess.Board()
        self.move = chess.Move.from_uci("e2e4")
        self.board.push(self.move)
        self.controller.state = SimpleNamespace(
            game=self.board,
            get_fen=self.board.fen,
            user_move_revision=1,
            done_computer_fen=None,
        )

    async def test_current_user_move_starts_exactly_one_search(self):
        started = await self.controller._think_after_current_user_move(
            self.move, self.board.fen(), 1, None
        )

        self.assertTrue(started)
        self.controller.think.assert_awaited_once_with(
            None,
            user_move_owner=(self.move, self.board.fen(), 1),
        )

    async def test_replayed_same_move_invalidates_old_task(self):
        original_fen = self.board.fen()
        self.board.pop()
        self.board.push(self.move)
        self.controller.state.user_move_revision = 2

        started = await self.controller._think_after_current_user_move(
            self.move, original_fen, 1, None
        )

        self.assertFalse(started)
        self.controller.think.assert_not_awaited()

    async def test_pending_engine_move_invalidates_delayed_user_task(self):
        self.controller.state.done_computer_fen = "pending"

        started = await self.controller._think_after_current_user_move(
            self.move, self.board.fen(), 1, None
        )

        self.assertFalse(started)
        self.controller.think.assert_not_awaited()


class TestThinkAfterMameRecoveryRebase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        start_patch(self, mainloop.Observable, "fire", AsyncMock())
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller._set_game_started = Mock()
        # Returning None stops think() right after it decides to start a search.
        self.controller._prepare_engine_for_search = AsyncMock(return_value=None)
        self.controller.bookreader = None
        self.move = chess.Move.from_uci("e2e4")
        board = chess.Board()
        board.push(self.move)
        self.owner = (self.move, board.fen(), 1)
        self.controller.state = SimpleNamespace(
            engine_search_revision=0,
            game=board,
            get_fen=lambda: self.controller.state.game.fen(),
            user_move_revision=1,
            done_computer_fen=None,
            variant="chess",
        )

        async def rebase():
            self.controller.state.game = self.controller.state.game.copy(stack=False)
            return True

        self.controller._apply_pending_mame_recovery_rebase = AsyncMock(side_effect=rebase)

    async def test_rebase_before_search_keeps_the_user_move_search(self):
        await self.controller.think(None, user_move_owner=self.owner)

        self.assertFalse(self.controller.state.game.move_stack)
        self.controller._prepare_engine_for_search.assert_awaited_once_with(1)

    async def test_rebase_does_not_revive_a_superseded_user_move(self):
        self.controller.state.user_move_revision = 2

        await self.controller.think(None, user_move_owner=self.owner)

        self.controller._prepare_engine_for_search.assert_not_awaited()


class TestEngineSearchIdlePreparation(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.engine = Mock()
        self.controller.engine.stop = AsyncMock()
        self.controller.engine.wait_until_idle = AsyncMock(return_value=True)
        self.controller.engine.cancel_playing_search = AsyncMock(return_value=True)
        self.controller.state = SimpleNamespace(engine_search_revision=7)

    async def test_idle_engine_needs_no_stop(self):
        self.controller.engine.is_waiting.return_value = True

        self.assertTrue(await self.controller._prepare_engine_for_search(7))

        self.controller.engine.stop.assert_not_awaited()
        self.controller.engine.wait_until_idle.assert_not_awaited()

    async def test_busy_engine_is_stopped_before_search(self):
        self.controller.engine.is_waiting.return_value = False

        self.assertTrue(await self.controller._prepare_engine_for_search(7))

        self.controller.engine.stop.assert_awaited_once_with()
        self.controller.engine.wait_until_idle.assert_awaited_once_with(mainloop.ENGINE_SEARCH_IDLE_TIMEOUT)
        self.controller.engine.cancel_playing_search.assert_not_awaited()

    async def test_stuck_engine_is_cancelled_after_timeout(self):
        self.controller.engine.is_waiting.return_value = False
        self.controller.engine.wait_until_idle.return_value = False

        self.assertTrue(await self.controller._prepare_engine_for_search(7))

        self.controller.engine.cancel_playing_search.assert_awaited_once_with(
            mainloop.ENGINE_SEARCH_CANCEL_TIMEOUT
        )

    async def test_failed_cancellation_refuses_new_search(self):
        self.controller.engine.is_waiting.return_value = False
        self.controller.engine.wait_until_idle.return_value = False
        self.controller.engine.cancel_playing_search.return_value = False

        self.assertFalse(await self.controller._prepare_engine_for_search(7))

    async def test_superseded_wait_does_not_cancel_newer_search(self):
        self.controller.engine.is_waiting.return_value = False

        async def supersede_search(_timeout):
            self.controller.state.engine_search_revision = 8
            return False

        self.controller.engine.wait_until_idle.side_effect = supersede_search

        self.assertIsNone(await self.controller._prepare_engine_for_search(7))
        self.controller.engine.cancel_playing_search.assert_not_awaited()


class TestEngineSearchIdleFailure(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fire = AsyncMock()
        start_patch(self, mainloop.Observable, "fire", self.fire)
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(pending_engine_result=None)

    async def test_idle_failure_uses_existing_best_move_recovery(self):
        await self.controller._publish_engine_search_failure("test-fen", 12)

        self.assertEqual("*", self.controller.state.pending_engine_result)
        self.fire.assert_awaited_once()
        event = self.fire.await_args.args[0]
        self.assertEqual(EventApi.BEST_MOVE, repr(event))
        self.assertIsNone(event.move)
        self.assertEqual("test-fen", event.fen)
        self.assertEqual(12, event.search_revision)


class TestThinkEngineIdleContract(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fire = AsyncMock()
        start_patch(self, mainloop.Observable, "fire", self.fire)
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller._apply_pending_mame_recovery_rebase = AsyncMock()
        self.controller._set_game_started = Mock()
        self.controller._prepare_engine_for_search = AsyncMock(return_value=True)
        self.controller._publish_engine_search_failure = AsyncMock()
        self.controller._cache_engine_abort_result = AsyncMock()
        self.controller.online_mode = Mock(return_value=False)
        self.controller.emulation_mode = Mock(return_value=False)
        self.controller.pgn_mode = Mock(return_value=False)
        self.controller.bookreader = None
        self.controller.engine = Mock()

        async def finish_without_move(result_queue, **_kwargs):
            await result_queue.put(None)
            return True

        self.controller.engine.go = AsyncMock(side_effect=finish_without_move)
        board = chess.Board()
        self.controller.state = SimpleNamespace(
            engine_search_revision=0,
            game=board,
            get_fen=board.fen,
            get_variant_board=Mock(return_value=None),
            start_clock=AsyncMock(),
            time_control=SimpleNamespace(uci=Mock(return_value={})),
            searchmoves=SimpleNamespace(all=Mock(return_value=[])),
            variant="chess",
            automatic_takeback=True,
            ignore_next_engine_move=False,
        )

    async def test_failed_idle_preparation_never_starts_clock_or_engine(self):
        self.controller._prepare_engine_for_search.return_value = False

        await self.controller.think(None)

        self.controller.state.start_clock.assert_not_awaited()
        self.controller.engine.go.assert_not_awaited()
        self.controller._publish_engine_search_failure.assert_awaited_once_with(
            self.controller.state.game.fen(),
            1,
        )

    async def test_ready_engine_starts_clock_and_exactly_one_search(self):
        await self.controller.think(None)

        # The engine's clock runs from here, so go() must not wait for the clock to settle (#529).
        self.controller.state.start_clock.assert_awaited_once_with(settle=False)
        self.controller.engine.go.assert_awaited_once()
        self.controller._cache_engine_abort_result.assert_awaited_once_with()
        self.fire.assert_awaited_once()

    async def test_search_not_started_does_not_wait_for_engine_result(self):
        # go() puts nothing on the result queue when it starts no search, e.g. while the
        # engine is being replaced; think() must finish instead of waiting forever (#522).
        self.controller.engine.go = AsyncMock(return_value=False)
        self.controller.state.ignore_next_engine_move = True

        await asyncio.wait_for(self.controller.think(None), timeout=1)

        self.controller.engine.go.assert_awaited_once()
        self.fire.assert_not_awaited()
        self.controller._cache_engine_abort_result.assert_not_awaited()
        # A search that is still running keeps its pending ignore request.
        self.assertTrue(self.controller.state.ignore_next_engine_move)

    def finish_with(self, result):
        async def go(result_queue, **_kwargs):
            await result_queue.put(result)
            return True

        self.controller.engine.go = AsyncMock(side_effect=go)

    async def test_illegal_bestmove_recovers_instead_of_resigning(self):
        # #581: the engine still runs, so the resignation check must not see this result
        self.finish_with(chess.engine.EngineError("illegal uci: 'd7f3'"))

        await self.controller.think(None)

        self.controller._publish_engine_search_failure.assert_awaited_once_with(
            self.controller.state.game.fen(),
            1,
        )
        self.controller._cache_engine_abort_result.assert_not_awaited()
        self.fire.assert_not_awaited()

    async def test_illegal_bestmove_in_pgn_and_online_mode_keeps_general_handling(self):
        for mode in ("pgn_mode", "online_mode"):
            with self.subTest(mode=mode):
                self.fire.reset_mock()
                self.controller._publish_engine_search_failure.reset_mock()
                self.controller.pgn_mode.return_value = mode == "pgn_mode"
                self.controller.online_mode.return_value = mode == "online_mode"
                self.finish_with(chess.engine.EngineError("illegal uci: 'd7f3'"))

                await self.controller.think(None)

                self.controller._publish_engine_search_failure.assert_not_awaited()
                self.fire.assert_awaited_once()
                event = self.fire.await_args.args[0]
                self.assertEqual(EventApi.BEST_MOVE, repr(event))
                self.assertIsNone(event.move)

    async def test_illegal_bestmove_after_takeback_is_ignored(self):
        self.controller.state.ignore_next_engine_move = True
        self.finish_with(chess.engine.EngineError("illegal uci: 'd7f3'"))

        await self.controller.think(None)

        self.controller._publish_engine_search_failure.assert_not_awaited()
        self.fire.assert_not_awaited()

    async def test_null_move_keeps_the_resignation_check(self):
        # bestmove 0000: resignation, or the PGN replay engine's wrong guess
        self.finish_with(chess.engine.PlayResult(chess.Move.null(), None))

        await self.controller.think(None)

        self.controller._cache_engine_abort_result.assert_awaited_once_with()
        self.controller._publish_engine_search_failure.assert_not_awaited()
        self.fire.assert_awaited_once()
        self.assertIsNone(self.fire.await_args.args[0].move)

    async def test_superseded_result_has_no_feedback_or_shared_state_side_effects(self):
        for result in (None, chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None)):
            with self.subTest(result=result):
                self.controller.state.ignore_next_engine_move = True

                async def superseded_result(result_queue, **_kwargs):
                    self.controller._invalidate_engine_search_results()
                    await result_queue.put(result)
                    return True

                self.controller.engine.go = AsyncMock(side_effect=superseded_result)
                await self.controller.think(None)

                self.controller._cache_engine_abort_result.assert_not_awaited()
                self.fire.assert_not_awaited()
                self.assertTrue(self.controller.state.automatic_takeback)
                self.assertTrue(self.controller.state.ignore_next_engine_move)


class TestTutorSyncWarning(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        game = chess.Board()
        game.push_san("d4")
        self.tutor_board = game.copy()
        move = self.tutor_board.push_san("d6")
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            game=game,
            done_move=move,
            done_computer_fen=self.tutor_board.board_fen(),
            interaction_mode=Mode.NORMAL,
            position_checkpoint_restore_pending=False,
            is_user_turn=lambda: False,
            best_sent_depth=Mock(),
            picotutor=SimpleNamespace(
                can_use_coach_analyser=lambda: True,
                get_analysis=AsyncMock(return_value={}),
                get_board=lambda: self.tutor_board,
            ),
        )
        self.controller.engine = Mock()
        self.controller.playing_game_analysis_stopped = lambda: False
        self.controller.is_coach_analyser = lambda: True
        self.controller.eng_plays = lambda: True
        self.controller.pgn_mode = lambda: False

    async def test_announced_move_advances_only_tutor_until_board_confirmation(self):
        state = self.controller.state
        before = state.game.fen()
        with self.assertNoLogs("picochess", level="WARNING"):
            await self.controller.analyse(allow_autoplay=False)
            self.assertEqual(before, state.game.fen())
            state.game.push(state.done_move)
            self.controller._clear_pending_engine_move()
            await self.controller.analyse(allow_autoplay=False)

    async def test_wrong_tutor_position_still_warns_with_or_without_pending_move(self):
        self.tutor_board.pop()
        self.tutor_board.push_san("d5")
        for pending in (True, False):
            if not pending:
                self.controller._clear_pending_engine_move()
            with self.subTest(pending=pending), self.assertLogs("picochess", level="WARNING") as logs:
                await self.controller.analyse(allow_autoplay=False)
            self.assertIn("picotutor board out of sync", logs.output[0])


class TestWebAnalysisWidthAfterModeChange(unittest.IsolatedAsyncioTestCase):
    async def test_play_publishes_only_pv1_from_a_ponder_snapshot(self):
        controller = object.__new__(mainloop.MainLoop)
        board = chess.Board()
        controller.state = SimpleNamespace(game=board, get_fen=board.fen)
        controller.eng_plays = lambda: controller.state.interaction_mode == Mode.NORMAL
        lines = [
            {
                "multipv": rank,
                "depth": 15,
                "score": chess.engine.PovScore(chess.engine.Cp(30 - rank), chess.WHITE),
                "pv": [chess.Move.from_uci(move)],
            }
            for rank, move in enumerate(("e2e4", "d2d4", "g1f3"), start=1)
        ]

        with patch.object(mainloop.DisplayMsg, "show", AsyncMock()) as show:
            controller.state.interaction_mode = Mode.PONDER
            await controller.send_web_analysis(lines, board.fen(), "engine")
            self.assertEqual(3, len(show.await_args.args[0].analysis["lines"]))

            controller.state.interaction_mode = Mode.NORMAL
            await controller.send_web_analysis(lines, board.fen(), "engine")
            self.assertEqual(1, len(show.await_args.args[0].analysis["lines"]))

            await controller.send_web_analysis(lines, board.fen(), "tutor")
            self.assertEqual(3, len(show.await_args.args[0].analysis["lines"]))

        self.assertEqual(3, len(lines))


class TestModeChangeUpdatesDgtMenuMode(unittest.IsolatedAsyncioTestCase):
    """Every accepted mode change also sets the DGT menu's mode, which the clock display follows (#541)."""

    def setUp(self):
        self.calls = Mock()
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.args = SimpleNamespace(remote_picochess_url="")
        self.controller.get_rid_of_engine_move = AsyncMock()
        self.controller.stop_search_and_clock = AsyncMock()
        self.controller._clear_position_checkpoint = Mock()
        self.controller._save_position_checkpoint = AsyncMock()
        self.controller._set_pgn_replay_autoplay = Mock()
        self.controller.engine_mode = AsyncMock()
        self.controller.set_wait_state = AsyncMock(side_effect=lambda msg, **kwargs: self.calls.announce(msg.mode))
        self.controller.think = AsyncMock()
        self.dgtmenu = Mock()
        self.dgtmenu.set_mode.side_effect = lambda mode: self.calls.menu(mode)
        self.controller.state = SimpleNamespace(
            engine_search_revision=0,
            position_checkpoint_restore_pending=False,
            best_sent_depth=Mock(),
            dgtmenu=self.dgtmenu,
            interaction_mode=Mode.NORMAL,
            game=chess.Board(),
            play_mode=PlayMode.USER_WHITE,
            done_computer_fen=None,
            get_move_check_board=lambda: self.controller.state.game,
            game_declared=False,
            newgame_happened=False,
            picotutor=None,
            can_preserve_position_checkpoint_play_mode=Mock(return_value=False),
            check_game_state=Mock(return_value=False),
        )
        self.controller.state.is_user_turn = lambda: True

    async def switch(self, mode, show_ok=True):
        await self.controller.process_main_events(
            Event.SET_INTERACTION_MODE(mode=mode, mode_text=mode.name, show_ok=show_ok)
        )

    async def test_web_switches_set_the_menu_mode_before_the_announcement(self):
        for old_mode, new_mode in (
            (Mode.NORMAL, Mode.PONDER),
            (Mode.PONDER, Mode.NORMAL),
            (Mode.NORMAL, Mode.KIBITZ),
            (Mode.KIBITZ, Mode.NORMAL),
        ):
            with self.subTest(old_mode=old_mode, new_mode=new_mode):
                self.calls.reset_mock()
                self.controller.state.interaction_mode = old_mode

                await self.switch(new_mode)

                self.assertEqual(new_mode, self.controller.state.interaction_mode)
                # The display reacts to the announcement, so the menu must already know the mode.
                self.assertEqual([call.menu(new_mode), call.announce(new_mode)], self.calls.mock_calls)

    async def test_checkpoint_return_to_engine_match_keeps_remote_in_menu(self):
        self.controller.state.interaction_mode = Mode.PONDER
        self.controller.state.can_preserve_position_checkpoint_play_mode.return_value = True
        self.controller._arm_engine_match = AsyncMock(return_value=True)
        self.controller._engine_search_needed_after_restore = Mock(return_value=False)

        # Checkpoint return requests the saved internal mode, not public REMOTE.
        await self.switch(Mode.ENGINE_MATCH)

        self.assertEqual(Mode.ENGINE_MATCH, self.controller.state.interaction_mode)
        self.assertEqual(
            [call.menu(Mode.REMOTE), call.announce(Mode.ENGINE_MATCH)], self.calls.mock_calls
        )
        self.assertTrue(self.controller.set_wait_state.call_args.kwargs["preserve_play_mode"])

    async def test_rejected_switch_keeps_the_old_menu_mode(self):
        # An announced engine move still waits to be played on the e-board.
        self.controller.state.done_computer_fen = "fen after the announced engine move"
        self.controller.state.dgttranslate = Mock()

        with patch.object(mainloop.DisplayMsg, "show", AsyncMock()) as show:
            await self.switch(Mode.PONDER)

        self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
        self.dgtmenu.set_mode.assert_called_once_with(Mode.NORMAL)
        self.assertFalse(any(isinstance(call.args[0], Message.EXIT_MENU) for call in show.await_args_list))

    async def test_return_to_play_updates_display_policy_while_analyser_stop_is_pending(self):
        self.controller.state.interaction_mode = Mode.PONDER
        current_menu_mode = Mode.PONDER
        stop_started = asyncio.Event()
        release_stop = asyncio.Event()

        def set_menu_mode(mode):
            nonlocal current_menu_mode
            current_menu_mode = mode

        async def delayed_stop():
            stop_started.set()
            await release_stop.wait()

        self.dgtmenu.set_mode.side_effect = set_menu_mode
        self.dgtmenu.get_mode.side_effect = lambda: current_menu_mode
        self.dgtmenu.get_rolldispnorm.return_value = False
        self.controller.stop_search_and_clock.side_effect = delayed_stop

        display = object.__new__(dgt.display.DgtDisplay)
        display.dgtmenu = self.dgtmenu
        display._inside_main_menu = Mock(return_value=False)
        display.show_move_or_value = 0
        display._combine_depth_and_score = Mock(return_value=SimpleNamespace(wait=False))

        with (
            patch.object(dgt.display.Rev2Info, "get_web_only", return_value=False),
            patch.object(dgt.display.DispatchDgt, "fire", AsyncMock()) as dispatch,
            patch.object(mainloop.DisplayMsg, "show", AsyncMock()) as show,
        ):
            switch_task = asyncio.create_task(self.switch(Mode.NORMAL))
            await stop_started.wait()

            self.assertEqual(Mode.NORMAL, current_menu_mode)
            await display._process_once_per_second()
            dispatch.assert_not_awaited()

            release_stop.set()
            await switch_task

        exit_messages = [call.args[0] for call in show.await_args_list if isinstance(call.args[0], Message.EXIT_MENU)]
        self.assertEqual(1, len(exit_messages))

    async def test_nonplaying_transition_updates_display_policy_without_exit_menu(self):
        self.controller.state.interaction_mode = Mode.PONDER
        current_menu_mode = Mode.PONDER
        stop_started = asyncio.Event()
        release_stop = asyncio.Event()

        def set_menu_mode(mode):
            nonlocal current_menu_mode
            current_menu_mode = mode

        async def delayed_stop():
            stop_started.set()
            await release_stop.wait()

        self.dgtmenu.set_mode.side_effect = set_menu_mode
        self.dgtmenu.get_mode.side_effect = lambda: current_menu_mode
        self.controller.stop_search_and_clock.side_effect = delayed_stop

        display = object.__new__(dgt.display.DgtDisplay)
        display.dgtmenu = self.dgtmenu
        display._inside_main_menu = Mock(return_value=False)

        with (
            patch.object(dgt.display.DispatchDgt, "fire", AsyncMock()) as dispatch,
            patch.object(mainloop.DisplayMsg, "show", AsyncMock()) as show,
        ):
            switch_task = asyncio.create_task(self.switch(Mode.ANALYSIS))
            await stop_started.wait()

            self.assertEqual(Mode.ANALYSIS, current_menu_mode)
            await display._process_once_per_second()
            dispatch.assert_not_awaited()

            release_stop.set()
            await switch_task

        self.assertFalse(any(isinstance(call.args[0], Message.EXIT_MENU) for call in show.await_args_list))

    async def test_return_to_play_restores_display_with_or_without_confirmation(self):
        for show_ok in (True, False):
            with self.subTest(show_ok=show_ok):
                self.controller.state.interaction_mode = Mode.PONDER
                self.controller.stop_search_and_clock.reset_mock(side_effect=True)
                self.controller.stop_search_and_clock.side_effect = None
                with patch.object(mainloop.DisplayMsg, "show", AsyncMock()) as show:
                    await self.switch(Mode.NORMAL, show_ok=show_ok)

                exit_messages = [
                    call.args[0] for call in show.await_args_list if isinstance(call.args[0], Message.EXIT_MENU)
                ]
                self.assertEqual(1, len(exit_messages))

    async def test_failed_pgn_replay_restores_the_backend_menu_mode(self):
        self.controller.state.loaded_pgn_game = None
        self.controller.state.loaded_pgn_filename = None
        self.controller.read_pgn_file = AsyncMock()
        self.controller._start_or_stop_analysis_as_needed = AsyncMock()

        await self.switch(Mode.PGNREPLAY)

        self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
        self.assertEqual(
            [call.menu(Mode.PGNREPLAY), call.menu(Mode.NORMAL)],
            self.calls.mock_calls,
        )
        self.controller.read_pgn_file.assert_awaited_once_with("last_game.pgn", start_replay=True)

    async def test_clock_analysis_still_publishes_after_return_to_play(self):
        self.controller.state.interaction_mode = Mode.PONDER
        self.controller.state.pb_move = chess.Move.null()
        board = self.controller.state.game
        self.controller.state.get_fen = board.fen
        info = {
            "depth": 12,
            "pv": [chess.Move.from_uci("e2e4"), chess.Move.from_uci("e7e5")],
            "score": chess.engine.PovScore(chess.engine.Cp(24), board.turn),
        }

        with patch.object(mainloop.Observable, "fire", AsyncMock()) as fire:
            await self.switch(Mode.NORMAL)
            await self.controller.send_analyse(info, board.fen())

        self.assertEqual(3, fire.await_count)
        self.assertEqual(
            [EventApi.NEW_DEPTH, EventApi.NEW_PV, EventApi.NEW_SCORE],
            [repr(call.args[0]) for call in fire.await_args_list],
        )


class TestCheckpointReturnResumesEngineSearch(unittest.IsolatedAsyncioTestCase):
    """Returning from PONDER to a checkpoint saved on the engine's turn restarts its search (#523)."""

    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.args = SimpleNamespace(remote_picochess_url="")
        self.controller.get_rid_of_engine_move = AsyncMock()
        self.controller.stop_search_and_clock = AsyncMock()
        self.controller._clear_position_checkpoint = Mock()
        self.controller._set_pgn_replay_autoplay = Mock()
        self.controller.engine_mode = AsyncMock()
        self.controller.set_wait_state = AsyncMock()
        self.controller.think = AsyncMock()
        board = chess.Board()
        board.push_uci("e2e4")  # the user (White) moved; the engine (Black) was thinking
        self.controller.state = SimpleNamespace(
            position_checkpoint_restore_pending=False,
            best_sent_depth=Mock(),
            dgtmenu=Mock(),
            interaction_mode=Mode.PONDER,
            game=board,
            play_mode=PlayMode.USER_WHITE,
            done_computer_fen=None,
            game_declared=False,
            newgame_happened=False,
            picotutor=None,
            can_preserve_position_checkpoint_play_mode=Mock(return_value=True),
            check_game_state=Mock(return_value=False),
        )
        self.controller.state.is_user_turn = lambda: (
            (self.controller.state.game.turn == chess.WHITE)
            == (self.controller.state.play_mode == PlayMode.USER_WHITE)
        )

    async def return_to_normal(self):
        await self.controller.process_main_events(
            Event.SET_INTERACTION_MODE(mode=Mode.NORMAL, mode_text="Normal", show_ok=True)
        )

    async def test_restored_engine_turn_restarts_engine_search(self):
        await self.return_to_normal()

        self.controller.set_wait_state.assert_awaited_once()
        self.assertTrue(self.controller.set_wait_state.await_args.kwargs["preserve_play_mode"])
        self.controller.think.assert_awaited_once_with(None)

    async def test_restored_user_turn_waits_for_the_user(self):
        self.controller.state.play_mode = PlayMode.USER_BLACK

        await self.return_to_normal()

        self.controller.think.assert_not_awaited()

    async def test_ordinary_mode_change_out_of_ponder_does_not_start_engine(self):
        # Without a restored checkpoint the user keeps the move, as after other interruptions.
        self.controller.state.can_preserve_position_checkpoint_play_mode.return_value = False

        await self.return_to_normal()

        self.assertFalse(self.controller.set_wait_state.await_args.kwargs["preserve_play_mode"])
        self.controller.think.assert_not_awaited()

    async def test_restored_game_over_does_not_start_engine(self):
        self.controller.state.check_game_state.return_value = True

        await self.return_to_normal()

        self.controller.think.assert_not_awaited()

    async def test_announced_engine_move_is_not_searched_again(self):
        self.controller.state.done_computer_fen = "fen after the announced engine move"

        await self.return_to_normal()

        self.controller.think.assert_not_awaited()


class TestStopSearchTimeout(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(best_sent_depth=Mock())
        self.controller.engine = Mock()
        self.controller.engine.stop_with_outcome = AsyncMock(
            return_value=AnalyserStopOutcome(completed=True)
        )
        self.controller.engine.wait_until_idle = AsyncMock(return_value=True)
        self.controller.emulation_mode = Mock(return_value=False)

    async def test_default_wait_is_bounded_and_succeeds(self):
        self.assertTrue(await self.controller.stop_search())
        self.controller.engine.wait_until_idle.assert_awaited_once_with(
            mainloop.ENGINE_SEARCH_IDLE_TIMEOUT
        )

    async def test_timeout_is_reported_to_caller(self):
        self.controller.engine.wait_until_idle.return_value = False

        self.assertFalse(await self.controller.stop_search())

    async def test_forced_emulation_stop_resets_cache_without_claiming_idle(self):
        self.controller.engine.stop_with_outcome.return_value = AnalyserStopOutcome(
            completed=True, forced=True
        )
        self.controller.emulation_mode.return_value = True

        outcome = await self.controller.stop_search_with_outcome()

        self.assertTrue(outcome.analysis_stop_completed)
        self.assertTrue(outcome.forced_analyser_stop)
        self.assertIsNone(outcome.engine_idle)
        self.assertTrue(outcome.legacy_result())
        self.controller.state.best_sent_depth.reset.assert_called_once_with()
        self.controller.engine.wait_until_idle.assert_not_awaited()

    async def test_incomplete_analysis_stop_preserves_legacy_false(self):
        self.controller.engine.stop_with_outcome.return_value = AnalyserStopOutcome(
            completed=False, forced=True
        )

        outcome = await self.controller.stop_search_with_outcome()

        self.assertFalse(outcome.analysis_stop_completed)
        self.assertFalse(outcome.legacy_result())
        self.controller.state.best_sent_depth.reset.assert_not_called()
        self.controller.engine.wait_until_idle.assert_not_awaited()


class TestStopSearchAndClockOutcome(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            interaction_mode=Mode.NORMAL,
            stop_clock=AsyncMock(),
        )
        self.controller.engine = SimpleNamespace(
            is_waiting=Mock(return_value=True),
            is_thinking=Mock(return_value=False),
        )
        self.controller.stop_search_with_outcome = AsyncMock(
            return_value=mainloop.SearchStopOutcome(engine_idle=True)
        )

    async def test_already_waiting_skips_stop_and_is_idle(self):
        outcome = await self.controller.stop_search_and_clock_with_outcome()

        self.assertTrue(outcome.analysis_stop_completed)
        self.assertTrue(outcome.engine_idle)
        self.controller.state.stop_clock.assert_awaited_once_with()
        self.controller.stop_search_with_outcome.assert_not_awaited()

    async def test_ponder_hit_skips_stop_without_claiming_idle(self):
        self.controller.engine.is_waiting.return_value = False

        outcome = await self.controller.stop_search_and_clock_with_outcome(
            ponder_hit=True
        )

        self.assertTrue(outcome.analysis_stop_completed)
        self.assertFalse(outcome.engine_idle)
        self.controller.state.stop_clock.assert_awaited_once_with()
        self.controller.stop_search_with_outcome.assert_not_awaited()


class TestInteractionModeSwitch(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.args = SimpleNamespace(remote_picochess_url="")
        self.controller.state = SimpleNamespace(
            best_sent_depth=SimpleNamespace(reset=Mock()),
            interaction_mode=Mode.NORMAL,
            engine_search_revision=7,
            position_checkpoint_restore_pending=False,
            can_preserve_position_checkpoint_play_mode=Mock(return_value=False),
            done_computer_fen=None,
            newgame_happened=True,
            picotutor=None,
            dgtmenu=SimpleNamespace(set_mode=Mock()),
            dgttranslate=SimpleNamespace(text=Mock(return_value="wrong mode")),
        )
        self.controller._arm_engine_match = AsyncMock(return_value=True)
        self.controller._stop_engine_match = AsyncMock()
        self.controller.get_rid_of_engine_move = AsyncMock()
        self.controller._set_pgn_replay_autoplay = Mock()
        self.controller.stop_search_and_clock = AsyncMock()
        self.controller._save_position_checkpoint = AsyncMock()
        self.controller._clear_position_checkpoint = Mock()
        self.controller.engine_mode = AsyncMock()
        self.controller.set_wait_state = AsyncMock()

    @staticmethod
    def mode_event(mode):
        return Event.SET_INTERACTION_MODE(
            mode=mode,
            mode_text=SimpleNamespace(large_text=mode.name),
            show_ok=True,
        )

    async def test_play_to_analysis_stops_play_before_entering_ponder(self):
        order = []

        async def stop_old_mode():
            self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
            order.append("stop")

        async def activate_new_mode():
            self.assertEqual(Mode.PONDER, self.controller.state.interaction_mode)
            order.append("engine_mode")

        self.controller.stop_search_and_clock.side_effect = stop_old_mode
        self.controller.engine_mode.side_effect = activate_new_mode

        await self.controller.process_main_events(self.mode_event(Mode.PONDER))

        self.assertEqual(["stop", "engine_mode"], order)
        self.assertEqual(Mode.PONDER, self.controller.state.interaction_mode)
        self.assertFalse(self.controller.state.newgame_happened)
        self.controller.get_rid_of_engine_move.assert_awaited_once_with()
        self.controller.stop_search_and_clock.assert_awaited_once_with()
        self.controller._save_position_checkpoint.assert_awaited_once_with(Mode.NORMAL)
        self.controller._clear_position_checkpoint.assert_not_called()
        self.controller.set_wait_state.assert_awaited_once()
        self.controller.state.best_sent_depth.reset.assert_called_once_with()
        self.assertEqual(8, self.controller.state.engine_search_revision)

    async def test_analysis_to_play_stops_analysis_before_entering_normal(self):
        self.controller.state.interaction_mode = Mode.PONDER
        order = []

        async def stop_old_mode():
            self.assertEqual(Mode.PONDER, self.controller.state.interaction_mode)
            order.append("stop")

        async def activate_new_mode():
            self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
            order.append("engine_mode")

        self.controller.stop_search_and_clock.side_effect = stop_old_mode
        self.controller.engine_mode.side_effect = activate_new_mode

        await self.controller.process_main_events(self.mode_event(Mode.NORMAL))

        self.assertEqual(["stop", "engine_mode"], order)
        self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
        self.controller.get_rid_of_engine_move.assert_not_awaited()
        self.controller.stop_search_and_clock.assert_awaited_once_with()
        self.controller._save_position_checkpoint.assert_not_awaited()
        self.controller._clear_position_checkpoint.assert_called_once_with()
        self.controller._set_pgn_replay_autoplay.assert_called_once_with(
            False, mode=Mode.NORMAL
        )
        self.controller.set_wait_state.assert_awaited_once()
        self.controller.state.best_sent_depth.reset.assert_called_once_with()

    async def test_pending_move_rejects_every_existing_guarded_target_without_mutation(self):
        pending_fen = "pending engine position"
        self.controller.state.done_computer_fen = pending_fen
        allowed_targets = (Mode.NORMAL, Mode.REMOTE, Mode.TRAINING, Mode.ENGINE_MATCH)

        for target_mode in (mode for mode in Mode if mode not in allowed_targets):
            with self.subTest(target_mode=target_mode):
                self.show.reset_mock()
                self.controller.state.dgtmenu.set_mode.reset_mock()

                await self.controller.process_main_events(self.mode_event(target_mode))

                self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
                self.assertEqual(7, self.controller.state.engine_search_revision)
                self.assertEqual(pending_fen, self.controller.state.done_computer_fen)
                self.controller.state.dgtmenu.set_mode.assert_called_once_with(Mode.NORMAL)
                self.show.assert_awaited_once()

        self.controller.get_rid_of_engine_move.assert_not_awaited()
        self.controller._arm_engine_match.assert_not_awaited()
        self.controller._stop_engine_match.assert_not_awaited()
        self.controller.stop_search_and_clock.assert_not_awaited()
        self.controller.state.best_sent_depth.reset.assert_not_called()

    async def test_pending_engine_match_move_is_rejected_before_stopping_match(self):
        self.controller.state.interaction_mode = Mode.ENGINE_MATCH
        self.controller.state.done_computer_fen = "pending engine position"

        await self.controller.process_main_events(self.mode_event(Mode.PONDER))

        self.assertEqual(Mode.ENGINE_MATCH, self.controller.state.interaction_mode)
        self.assertEqual(7, self.controller.state.engine_search_revision)
        self.controller._stop_engine_match.assert_not_awaited()
        self.controller.get_rid_of_engine_move.assert_not_awaited()

    async def test_search_revision_is_invalidated_before_first_transition_await(self):
        async def check_revision_before_getting_rid_of_move():
            self.assertEqual(8, self.controller.state.engine_search_revision)

        self.controller.get_rid_of_engine_move.side_effect = check_revision_before_getting_rid_of_move

        await self.controller.process_main_events(self.mode_event(Mode.PONDER))

        self.controller.get_rid_of_engine_move.assert_awaited_once_with()
        self.assertEqual(Mode.PONDER, self.controller.state.interaction_mode)
        self.assertEqual(8, self.controller.state.engine_search_revision)


class TestBestMoveModeTransitionRace(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.args = SimpleNamespace(remote_picochess_url="")
        self.controller.board_type = mainloop.dgt.util.EBoard.DGT
        self.controller.engine_match_remote_move_pending = False
        self.controller.engine_match_local_move_wait_started = None
        self.controller.online_mode = Mock(return_value=False)
        self.controller.emulation_mode = Mock(return_value=False)
        self.controller.pgn_mode = Mock(return_value=False)
        self.controller.picotutor_mode = Mock(return_value=True)
        self.controller.set_picotutor_position = AsyncMock()
        self.controller.get_rid_of_engine_move = AsyncMock()
        self.controller._arm_engine_match = AsyncMock(return_value=True)
        self.controller._stop_engine_match = AsyncMock()
        self.controller._set_pgn_replay_autoplay = Mock()
        self.controller.stop_search_and_clock = AsyncMock()
        self.controller._save_position_checkpoint = AsyncMock()
        self.controller._clear_position_checkpoint = Mock()
        self.controller.engine_mode = AsyncMock()
        self.controller.set_wait_state = AsyncMock()
        self.controller._update_variant_shared = Mock()
        self.controller._current_opening_message = Mock(return_value=None)
        self.controller._retry_early_user_fen = AsyncMock()
        self.controller.start_brain_hint_timer = Mock()
        self.controller.reset_setpieces_window_switch = Mock()

        self.board = chess.Board()
        self.board.push_uci("e2e4")
        self.move = chess.Move.from_uci("e7e6")
        self.search_fen = self.board.fen()
        self.expected = self.board.copy()
        self.expected.push(self.move)
        self.picotutor = SimpleNamespace(
            push_move=AsyncMock(return_value=True),
        )
        self.time_control = SimpleNamespace(
            internal_running=Mock(return_value=True),
            add_time=Mock(),
            moves_to_go_orig=0,
        )
        self.controller.state = SimpleNamespace(
            game=self.board,
            game_copy=lambda: self.board.copy(),
            get_fen=lambda: self.board.fen(),
            get_board_fen=lambda: self.board.board_fen(),
            get_move_check_board=lambda: self.board,
            get_variant_board=Mock(return_value=None),
            is_not_user_turn=Mock(return_value=True),
            stop_clock=AsyncMock(),
            start_clock=AsyncMock(),
            push_move=self.board.push,
            check_game_state=Mock(return_value=None),
            time_control=self.time_control,
            searchmoves=SimpleNamespace(exclude=Mock(), reset=Mock()),
            interaction_mode=Mode.NORMAL,
            engine_search_revision=7,
            done_computer_fen=None,
            done_move=chess.Move.null(),
            pb_move=chess.Move.null(),
            legal_fens_after_cmove=[],
            flag_startup=True,
            take_back_locked=True,
            best_move_posted=False,
            takeback_active=True,
            engine_move_was_book=False,
            newgame_happened=False,
            game_started=True,
            game_generation=1,
            game_declared=False,
            variant="chess",
            error_fen=None,
            fen_error_occured=False,
            position_mode=False,
            delay_fen_error=4,
            stop_fen_timer=Mock(),
            set_position_ack_target_fen=None,
            legal_fens=[],
            last_legal_fens=[],
            picotutor=self.picotutor,
            best_sent_depth=SimpleNamespace(reset=Mock()),
            position_checkpoint_restore_pending=False,
            can_preserve_position_checkpoint_play_mode=Mock(return_value=False),
            dgtmenu=SimpleNamespace(set_mode=Mock(), get_flip_board=Mock(return_value=True)),
            dgttranslate=SimpleNamespace(text=Mock(return_value="wrong mode")),
        )

    def best_move_event(self):
        return Event.BEST_MOVE(
            move=self.move,
            ponder=None,
            inbook=False,
            fen=self.search_fen,
            search_revision=7,
        )

    @staticmethod
    def ponder_event():
        return Event.SET_INTERACTION_MODE(
            mode=Mode.PONDER,
            mode_text=SimpleNamespace(large_text=Mode.PONDER.name),
            show_ok=True,
        )

    async def test_mode_change_during_stop_clock_invalidates_unclaimed_best_move(self):
        stop_clock_started = asyncio.Event()
        release_stop_clock = asyncio.Event()

        async def delayed_stop_clock():
            stop_clock_started.set()
            await release_stop_clock.wait()

        self.controller.state.stop_clock.side_effect = delayed_stop_clock
        best_move_task = asyncio.create_task(
            self.controller.process_main_events(self.best_move_event())
        )
        await stop_clock_started.wait()

        await self.controller.process_main_events(self.ponder_event())
        self.assertEqual(Mode.PONDER, self.controller.state.interaction_mode)
        self.assertEqual(8, self.controller.state.engine_search_revision)
        self.assertIsNone(self.controller.state.done_computer_fen)

        release_stop_clock.set()
        await best_move_task

        self.assertIsNone(self.controller.state.done_computer_fen)
        self.assertEqual(chess.Move.null(), self.controller.state.done_move)
        self.controller.state.start_clock.assert_not_awaited()
        self.picotutor.push_move.assert_not_awaited()
        self.show.assert_not_awaited()

    async def test_claimed_best_move_rejects_mode_change_while_tutor_waits(self):
        tutor_started = asyncio.Event()
        release_tutor = asyncio.Event()

        async def delayed_tutor_push(_move, _game):
            tutor_started.set()
            await release_tutor.wait()
            return True

        self.picotutor.push_move.side_effect = delayed_tutor_push
        best_move_task = asyncio.create_task(
            self.controller.process_main_events(self.best_move_event())
        )
        await tutor_started.wait()

        self.assertEqual(self.expected.board_fen(), self.controller.state.done_computer_fen)
        self.assertEqual(self.move, self.controller.state.done_move)
        await self.controller.process_main_events(self.ponder_event())

        self.assertEqual(Mode.NORMAL, self.controller.state.interaction_mode)
        self.assertEqual(7, self.controller.state.engine_search_revision)
        self.assertEqual(self.expected.board_fen(), self.controller.state.done_computer_fen)
        self.controller.get_rid_of_engine_move.assert_not_awaited()
        self.controller.stop_search_and_clock.assert_not_awaited()

        release_tutor.set()
        await best_move_task

        await self.controller.process_fen(
            self.expected.board_fen(),
            self.controller.state,
        )
        self.assertEqual(self.move, self.board.peek())
        self.assertIsNone(self.controller.state.done_computer_fen)

    async def test_noeboard_engine_move_game_end_updates_elo_with_result(self):
        self.controller.board_type = mainloop.dgt.util.EBoard.NOEBOARD
        self.controller.update_elo = AsyncMock()
        self.controller._show_game_end = AsyncMock()
        self.controller.state.check_game_state.return_value = Message.GAME_ENDS(
            tc_init=None,
            result=mainloop.GameResult.MATE,
            play_mode=mainloop.PlayMode.USER_WHITE,
            game=self.board,
            mode=Mode.NORMAL,
        )

        with patch.object(mainloop.asyncio, "sleep", AsyncMock()):
            await self.controller.process_main_events(self.best_move_event())

        self.controller.update_elo.assert_awaited_once_with(mainloop.GameResult.MATE)

    async def test_direct_alternative_move_game_end_updates_elo_with_result(self):
        alternative = self.board.copy()
        alternative.push_uci("e7e5")
        self.controller.update_elo = AsyncMock()
        self.controller._show_game_end = AsyncMock()
        self.controller.state.play_mode = mainloop.PlayMode.USER_WHITE
        self.controller.state.done_computer_fen = self.expected.board_fen()
        self.controller.state.done_move = self.move
        self.controller.state.takeback_active = False
        self.controller.state.dgtmenu.get_game_altmove = Mock(return_value=True)
        self.controller.state.check_game_state.return_value = Message.GAME_ENDS(
            tc_init=None,
            result=mainloop.GameResult.MATE,
            play_mode=mainloop.PlayMode.USER_WHITE,
            game=self.board,
            mode=Mode.NORMAL,
        )

        with patch.object(mainloop.asyncio, "sleep", AsyncMock()):
            await self.controller.process_fen(alternative.board_fen(), self.controller.state)

        self.controller.update_elo.assert_awaited_once_with(mainloop.GameResult.MATE)

    async def test_no_other_task_runs_between_final_best_move_validation_and_claim(self):
        async def yielding(*_args, **_kwargs):
            await asyncio.sleep(0)
            return True

        # Every awaited collaborator really yields, so another task could run there.
        self.show.side_effect = yielding
        self.controller.state.stop_clock.side_effect = yielding
        self.picotutor.push_move.side_effect = yielding
        validations = []
        loop = asyncio.get_running_loop()

        def recording_validation(*args):
            matches = engine_move_event_matches_state(*args)
            if matches:
                claimed = []
                validations.append(claimed)
                # Runs as soon as process_main_events lets another task in.
                loop.call_soon(lambda: claimed.append(self.controller.state.done_computer_fen))
            return matches

        with patch.object(mainloop, "engine_move_event_matches_state", recording_validation):
            await self.controller.process_main_events(self.best_move_event())
        await asyncio.sleep(0)

        self.assertEqual([self.expected.board_fen()], validations[-1])


class TestTutorMessageOwnership(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        self.sleep = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        start_patch(self, mainloop.asyncio, "sleep", self.sleep)
        self.controller = object.__new__(mainloop.MainLoop)
        self.board = chess.Board()
        self.move = chess.Move.from_uci("e2e4")
        self.board.push(self.move)
        self.controller.state = SimpleNamespace(
            game=self.board,
            get_fen=self.board.fen,
            user_move_revision=1,
            done_computer_fen=None,
        )
        self.owner = (self.move, self.board.fen(), 1)

    async def test_current_move_delivers_all_tutor_messages(self):
        messages = [("warning", 3.0), ("hint", None)]

        await self.controller._deliver_picotutor_messages(messages, self.owner)

        self.assertEqual(
            [call("warning"), call("hint")],
            self.show.await_args_list,
        )
        self.sleep.assert_awaited_once_with(3.0)
        self.assertEqual([], messages)

    async def test_tutor_delay_is_carried_as_display_duration(self):
        message = Message.PICOTUTOR_MSG(eval_str="??")
        messages = [(message, 3.0)]

        await self.controller._deliver_picotutor_messages(messages, self.owner)

        delivered = self.show.await_args.args[0]
        self.assertEqual(3.0, delivered.display_maxtime)

    async def test_replacement_move_discards_remaining_tutor_messages(self):
        async def replace_move(_delay):
            self.controller.state.user_move_revision = 2

        self.sleep.side_effect = replace_move
        messages = [("warning", 3.0), ("threat", 5.0), ("hint", None)]

        await self.controller._deliver_picotutor_messages(messages, self.owner)

        self.show.assert_awaited_once_with("warning")
        self.sleep.assert_awaited_once_with(3.0)
        self.assertEqual([], messages)


class EngineStopReached(Exception):
    pass


class TestEarlyUserMoveInvalidation(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.board = chess.Board()
        for uci in ("e2e4", "e7e5", "g1f3"):
            self.board.push_uci(uci)
        self.controller.state = SimpleNamespace(user_move_revision=7)
        self.revision_at_stop = []

        async def stop_search_and_clock(ponder_hit=False):
            self.revision_at_stop.append(self.controller.state.user_move_revision)
            # Only the order up to the engine stop matters here.
            raise EngineStopReached

        self.controller.stop_search_and_clock = stop_search_and_clock

    def test_invalidation_advances_the_owner_revision(self):
        revision = self.controller._invalidate_user_move_tasks()

        self.assertEqual(8, revision)
        self.assertEqual(8, self.controller.state.user_move_revision)

    async def test_takeback_invalidates_before_waiting_for_engine_and_clock(self):
        self.controller.state.game = self.board

        with self.assertRaises(EngineStopReached):
            await self.controller.takeback()

        self.assertEqual([8], self.revision_at_stop)

    async def test_board_takeback_invalidates_before_waiting_for_engine_and_clock(self):
        previous = self.board.copy()
        previous.pop()
        self.controller.board_type = mainloop.dgt.util.EBoard.NOEBOARD
        self.controller.artwork_shown = Mock(return_value=False)
        self.controller.online_mode = Mock(return_value=False)
        self.controller.emulation_mode = Mock(return_value=False)
        self.controller.state = SimpleNamespace(
            user_move_revision=7,
            game=self.board,
            get_move_check_board=lambda: self.board,
            get_variant_board=Mock(return_value=None),
            get_board_fen=self.board.board_fen,
            position_checkpoint_restore_pending=False,
            set_position_ack_target_fen=None,
            variant="chess",
            game_started=True,
            interaction_mode=Mode.NORMAL,
            legal_fens=[],
            last_legal_fens=[],
            legal_fens_after_cmove=[],
            done_computer_fen=None,
            take_back_locked=False,
            automatic_takeback=False,
        )

        with self.assertRaises(EngineStopReached):
            await self.controller.process_fen(previous.board_fen(), self.controller.state)

        self.assertEqual([8], self.revision_at_stop)


class TestCoachPositionOwnership(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        self.sleep = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        start_patch(self, mainloop.asyncio, "sleep", self.sleep)
        self.controller = object.__new__(mainloop.MainLoop)
        self.board = chess.Board()
        self.dgtmenu = SimpleNamespace(get_dgt_fen=Mock(return_value=self.board.board_fen()))
        self.controller.board_type = mainloop.dgt.util.EBoard.NOEBOARD
        self.controller.state = SimpleNamespace(
            interaction_mode=Mode.NORMAL,
            variant="chess",
            play_mode=mainloop.PlayMode.USER_WHITE,
            game=self.board,
            get_fen=self.board.fen,
            get_board_fen=self.board.board_fen,
            user_move_revision=4,
            coach_triggered=True,
            position_mode=False,
            error_fen="transient",
            dgtmenu=self.dgtmenu,
            stop_clock=AsyncMock(),
            start_clock=AsyncMock(),
            stop_fen_timer=Mock(),
            done_computer_fen=None,
            is_user_turn=lambda: self.board.turn == chess.WHITE,
            time_control=SimpleNamespace(internal_running=Mock(return_value=False)),
            picotutor=SimpleNamespace(
                get_pos_analysis=AsyncMock(
                    return_value=(chess.Move.null(), 25, 0, [])
                )
            ),
        )

    async def test_completed_coach_releases_position_mode_and_restarts_clock(self):
        await self.controller.call_pico_coach()

        self.assertFalse(self.controller.state.position_mode)
        self.assertFalse(self.controller.state.coach_triggered)
        self.assertIsNone(self.controller.state.error_fen)
        self.controller.state.start_clock.assert_awaited_once_with()

    async def test_coach_announces_scoreless_move_without_position_score(self):
        move = chess.Move.from_uci("e2e4")
        self.controller.state.picotutor.get_pos_analysis.return_value = (move, None, 0, [])
        await self.controller.call_pico_coach()

        messages = [c.args[0] for c in self.show.await_args_list if isinstance(c.args[0], Message.PICOTUTOR_MSG)]
        self.assertEqual([msg.eval_str for msg in messages], ["ANALYSIS", "BESTe4"])
        self.assertEqual(messages[-1].game.peek(), move)
        self.assertEqual(self.board, chess.Board())
        self.controller.state.start_clock.assert_awaited_once_with()

    async def test_coach_rejects_illegal_scoreless_move(self):
        move = chess.Move.from_uci("e2e5")
        self.controller.state.picotutor.get_pos_analysis.return_value = (move, None, 0, [])
        await self.controller.call_pico_coach()

        messages = [c.args[0] for c in self.show.await_args_list if isinstance(c.args[0], Message.PICOTUTOR_MSG)]
        self.assertEqual([msg.eval_str for msg in messages], ["ANALYSIS", "NOEVAL"])
        self.controller.state.start_clock.assert_awaited_once_with()

    async def test_coach_announces_mate_for_the_side_that_has_it(self):
        # get_pos_analysis scores for the side to move, which is the user during Coach
        for mate, expected in ((2, "USRMATE_2"), (-2, "PICMATE_2")):
            with self.subTest(mate=mate):
                self.show.reset_mock()
                self.controller.state.coach_triggered = True
                self.controller.state.picotutor.get_pos_analysis.return_value = (chess.Move.null(), 999, mate, [])

                await self.controller.call_pico_coach()

                eval_strs = [
                    msg.eval_str for (msg,), _ in self.show.await_args_list if isinstance(msg, Message.PICOTUTOR_MSG)
                ]
                self.assertIn(expected, eval_strs)
                self.assertFalse(any(s.startswith(("USRMATE", "PICMATE")) and s != expected for s in eval_strs))

    async def test_coach_without_tutor_analysis_says_so_and_restarts_clock_at_once(self):
        self.controller.state.picotutor.get_pos_analysis.return_value = None

        await self.controller.call_pico_coach()

        self.assertFalse(self.controller.state.position_mode)
        self.assertFalse(self.controller.state.coach_triggered)
        self.assertIsNone(self.controller.state.error_fen)
        self.controller.state.start_clock.assert_awaited_once_with()
        shown = [c.args[0] for c in self.show.await_args_list]
        eval_strs = [msg.eval_str for msg in shown if isinstance(msg, Message.PICOTUTOR_MSG)]
        self.assertEqual(["ANALYSIS", "NOEVAL"], eval_strs)
        # no pause for the reply: the only delays are the ones before "Analysis"
        self.assertEqual([call(0.5), call(0.5), call(2)], self.sleep.await_args_list)

    async def test_coach_does_not_claim_position_mode_during_engine_turn(self):
        self.controller.state.game.turn = chess.BLACK

        await self.controller.call_pico_coach()

        self.assertFalse(self.controller.state.position_mode)
        self.assertTrue(self.controller.state.coach_triggered)
        self.controller.state.stop_clock.assert_not_awaited()
        self.controller.state.start_clock.assert_not_awaited()
        self.show.assert_not_awaited()

    async def test_physical_position_change_stops_coach_and_gives_back_the_clock(self):
        self.controller.board_type = mainloop.dgt.util.EBoard.DGT
        self.dgtmenu.get_dgt_fen.return_value = "8/8/8/8/8/8/8/8"

        await self.controller.call_pico_coach()

        # The return event's position-mode path still clears the Coach display.
        self.assertTrue(self.controller.state.position_mode)
        self.controller.state.start_clock.assert_awaited_once_with()
        self.show.assert_not_awaited()

    async def test_abandoned_coach_does_not_restart_clock_for_pending_engine_move(self):
        self.controller.board_type = mainloop.dgt.util.EBoard.DGT
        self.dgtmenu.get_dgt_fen.return_value = "8/8/8/8/8/8/8/8"
        self.controller.state.done_computer_fen = "pending"

        await self.controller.call_pico_coach()

        self.controller.state.start_clock.assert_not_awaited()

    async def test_abandoned_coach_does_not_restart_running_clock(self):
        self.controller.board_type = mainloop.dgt.util.EBoard.DGT
        self.dgtmenu.get_dgt_fen.return_value = "8/8/8/8/8/8/8/8"
        self.controller.state.time_control.internal_running.return_value = True

        await self.controller.call_pico_coach()

        self.controller.state.start_clock.assert_not_awaited()

    async def test_move_during_coach_stops_old_output_and_does_not_restart_clock(self):
        async def advance_revision(delay):
            if delay == 2:
                self.controller._release_coach_position_mode_for_move()
                self.controller.state.user_move_revision += 1

        self.sleep.side_effect = advance_revision

        await self.controller.call_pico_coach()

        self.assertFalse(self.controller.state.position_mode)
        self.assertFalse(self.controller.state.coach_triggered)
        self.controller.state.start_clock.assert_not_awaited()
        self.assertEqual(1, self.show.await_count)

    def test_confirmed_move_releases_coach_mode_before_invalidating_old_tasks(self):
        self.controller.state.position_mode = True
        self.controller._release_coach_position_mode_for_move()

        self.assertFalse(self.controller.state.position_mode)
        self.assertFalse(self.controller.state.coach_triggered)


class TestOnlineTimeControl(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.show = AsyncMock()
        start_patch(self, mainloop.DisplayMsg, "show", self.show)
        self.state = object.__new__(PicochessState)
        self.state.stop_clock = AsyncMock()
        self.state.stop_fen_timer = Mock()
        self.state.dgttranslate = SimpleNamespace(text=Mock(return_value="ok"))
        self.state.time_control = Mock()

    async def test_online_time_control_replaces_old_clock_and_publishes_it(self):
        old_time_control = self.state.time_control

        await self.state.set_online_tctrl("5", "3")

        self.state.stop_clock.assert_awaited_once_with()
        old_time_control.stop_internal.assert_called_once_with(log=False)
        parameters = self.state.time_control.get_parameters()
        self.assertEqual(mainloop.TimeMode.FISCHER, parameters["mode"])
        self.assertEqual(5, parameters["blitz"])
        self.assertEqual(3, parameters["fischer"])
        self.assertEqual(
            {chess.WHITE: 303, chess.BLACK: 303},
            parameters["internal_time"],
        )
        self.show.assert_awaited_once()
        self.state.stop_fen_timer.assert_called_once_with()

    async def test_switch_online_resets_start_time_of_the_new_time_control(self):
        old_time_control = self.state.time_control
        new_time_control = Mock()

        async def set_online_tctrl(game_time, fischer_inc):
            await asyncio.sleep(0)
            self.state.time_control = new_time_control

        self.state.set_online_tctrl = set_online_tctrl
        self.state.game = chess.Board()
        controller = object.__new__(mainloop.MainLoop)
        controller.state = self.state
        controller.online_mode = Mock(return_value=True)
        controller.pgn_mode = Mock(return_value=False)
        start_patch(
            self, mainloop, "read_online_user_info",
            Mock(return_value=("ok", "w", "me", "them", 5, 3)),
        )
        start_patch(self, mainloop, "ModeInfo", Mock(spec=mainloop.ModeInfo))

        await controller.switch_online()

        new_time_control.reset_start_time.assert_called_once_with()
        old_time_control.reset_start_time.assert_not_called()

    async def test_switch_online_publishes_online_user_names(self):
        controller = object.__new__(mainloop.MainLoop)
        controller.online_mode = Mock(return_value=True)
        controller.state = SimpleNamespace(
            set_online_tctrl=AsyncMock(),
            time_control=Mock(),
            game=chess.Board(),
            play_mode=mainloop.PlayMode.USER_WHITE,
            engine_file="",
        )
        user_info = ("ok", "w", "me", "them", 5, 3)
        mode_info = mainloop.ModeInfo
        saved = {
            name: getattr(mode_info, name)
            for name in ("online_mode", "online_own_user", "online_opponent", "pgn_mode", "emulation_mode")
        }

        with patch.multiple(mode_info, **saved), patch.object(
            mainloop, "read_online_user_info", return_value=user_info
        ):
            await controller.switch_online()
            own_user, opponent = mode_info.get_online_own_user(), mode_info.get_online_opponent()

        self.assertEqual("me", own_user)
        self.assertEqual("them", opponent)

    def test_mainloop_has_no_self_self_attribute_access(self):
        source = ast.parse(Path(mainloop.__file__).read_text(encoding="utf-8"))
        damaged = [
            node.lineno
            for node in ast.walk(source)
            if isinstance(node, ast.Attribute)
            and node.attr == "self"
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
        ]

        self.assertEqual([], damaged)


class TestAlternativeMovePendingState(unittest.TestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            done_computer_fen="pending engine position",
            done_move=chess.Move.from_uci("e7e5"),
        )

    def test_clearing_pending_move_allows_replacement_result(self):
        self.controller._clear_pending_engine_move()

        self.assertIsNone(self.controller.state.done_computer_fen)
        self.assertEqual(chess.Move.null(), self.controller.state.done_move)
        self.assertTrue(
            engine_move_event_matches_state(
                "replacement position",
                "replacement position",
                2,
                2,
                self.controller.state.done_computer_fen,
            )
        )


class TestAlternativeMoveRequests(unittest.IsolatedAsyncioTestCase):
    """Both ways of asking for another engine move release the announced one first."""

    def setUp(self):
        start_patch(self, mainloop.DisplayMsg, "show", AsyncMock())
        start_patch(self, mainloop.asyncio, "sleep", AsyncMock())
        self.board = chess.Board()
        self.board.push_uci("e2e4")
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            position_checkpoint_restore_pending=False,
            game=self.board,
            play_mode=PlayMode.USER_WHITE,
            interaction_mode=Mode.NORMAL,
            done_computer_fen="announced engine position",
            done_move=chess.Move.from_uci("e7e5"),
            is_not_user_turn=Mock(return_value=True),
            check_game_state=Mock(return_value=False),
            time_control=SimpleNamespace(mode=mainloop.TimeMode.BLITZ),
        )
        self.controller.engine = SimpleNamespace(is_thinking=Mock(return_value=False))
        self.controller.pgn_mode = Mock(return_value=False)
        self.controller.emulation_mode = Mock(return_value=False)
        self.controller.picotutor_mode = Mock(return_value=False)
        self.controller.eng_plays = Mock(return_value=True)
        self.pending_at_search = []

        async def think(_message, searchlist=False):
            state = self.controller.state
            self.pending_at_search.append((state.done_computer_fen, state.done_move, searchlist))

        self.controller.think = think

    async def assert_replacement_search_starts_without_pending_move(self, event):
        await self.controller.process_main_events(event)

        self.assertEqual([(None, chess.Move.null(), True)], self.pending_at_search)

    async def test_pause_resume_on_pending_engine_move(self):
        await self.assert_replacement_search_starts_without_pending_move(Event.PAUSE_RESUME())

    async def test_alternative_move_request(self):
        await self.assert_replacement_search_starts_without_pending_move(Event.ALTERNATIVE_MOVE())


class CommentFileReached(Exception):
    pass


class TestColdStartAllowsEngineAnalysis(unittest.IsolatedAsyncioTestCase):
    """The cold start must complete the engine setup like an engine change does (#528)."""

    async def test_initialise_enables_engine_analysis_after_engine_startup(self):
        engine = Mock()
        engine.open_engine = AsyncMock()
        engine.startup = AsyncMock(return_value=True)
        engine.newgame = AsyncMock()
        engine.loaded_ok.return_value = True
        start_patch(self, mainloop, "UciEngine", Mock(return_value=engine))
        start_patch(self, mainloop, "ModeInfo", Mock(spec=mainloop.ModeInfo))
        start_patch(self, mainloop.DisplayMsg, "show", AsyncMock())
        start_patch(self, mainloop.asyncio, "sleep", AsyncMock())
        controller = object.__new__(mainloop.MainLoop)
        controller.state = SimpleNamespace(
            engine_file="/opt/picochess/engines/x86_64/stockfish",
            get_variant_board=Mock(return_value=None),
            rating=None,
            dgtmenu=SimpleNamespace(get_engine_rdisplay=Mock(return_value=False)),
            dgttranslate=Mock(),
            game_copy=Mock(),
            interaction_mode=Mode.NORMAL,
            play_mode=PlayMode.USER_WHITE,
            time_control=Mock(),
            engine_board_copy=Mock(),
        )
        controller.args = SimpleNamespace(
            pgn_elo="", rating_deviation="", engine_level=None, pgn_user="Player",
            email="", rspeed=1.0, def_timectrl="5 0",
        )
        controller.get_last_update_status = Mock(return_value=None)
        controller.get_git_status = Mock(return_value=None)
        controller.remote_engine_mode = Mock(return_value=False)
        controller.uci_local_shell = None
        controller.calc_engine_mame_par = Mock(return_value="")
        controller.loop = None
        controller.display_ip_info = AsyncMock()
        controller.get_engine_level_dict = AsyncMock(return_value=({}, None))
        controller._init_variant_from_engine = Mock()
        controller.emulation_mode = Mock(return_value=False)
        controller.pgn_mode = Mock(return_value=False)
        controller.online_mode = Mock(return_value=False)
        controller.all_books = []
        controller.book_index = 0
        controller.show_loaded_mame_capabilities = AsyncMock()
        controller.update_elo_display = AsyncMock()
        # The engine is set up before the comment file is read for PicoTutor.
        controller.get_comment_file = Mock(side_effect=CommentFileReached)

        with self.assertRaises(CommentFileReached):
            await controller.initialise("5 min")

        engine_setup = [
            name for name, _args, _kwargs in engine.mock_calls
            if name in ("startup", "set_mode")
        ]
        self.assertEqual(["startup", "set_mode"], engine_setup)
        engine.set_mode.assert_called_once_with(ponder=False)


class TestUserMoveLegalFenPublication(unittest.TestCase):
    def setUp(self):
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = SimpleNamespace(
            interaction_mode=Mode.NORMAL,
            last_legal_fens=[],
            legal_fens=["stale"],
            game=chess.Board(),
            get_variant_board=lambda: None,
        )

    def test_playing_mode_publishes_replacement_positions_and_clears_current_cache(self):
        previous_legal_fens = ["position after Ke1", "position after Kg2"]

        self.controller._publish_user_move_legal_fens(previous_legal_fens)

        self.assertEqual(previous_legal_fens, self.controller.state.last_legal_fens)
        self.assertEqual([], self.controller.state.legal_fens)

    def test_analysis_mode_refreshes_current_position_alternatives(self):
        self.controller.state.interaction_mode = Mode.ANALYSIS
        previous_legal_fens = ["previous position"]

        self.controller._publish_user_move_legal_fens(previous_legal_fens)

        self.assertEqual(previous_legal_fens, self.controller.state.last_legal_fens)
        self.assertEqual(
            mainloop.compute_legal_fens(self.controller.state.game),
            self.controller.state.legal_fens,
        )


class TestPonderHitContinuationClockEvents(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fire = AsyncMock()
        start_patch(self, mainloop.Observable, "fire", self.fire)
        self.controller = object.__new__(mainloop.MainLoop)
        self.board = chess.Board()
        self.pre_move_fen = self.board.fen()
        self.user_move = chess.Move.from_uci("e2e4")
        self.reply = chess.Move.from_uci("e7e5")
        self.controller.state = SimpleNamespace(
            game=self.board,
            get_fen=self.board.fen,
            get_move_check_board=lambda: self.board,
            best_sent_depth=SimpleNamespace(set_best=Mock()),
            pb_move=chess.Move.null(),
        )
        self.info = {
            "depth": 22,
            "pv": [self.user_move, self.reply, chess.Move.from_uci("g1f3")],
            "score": chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE),
        }

    def fired_events(self):
        return [fired.args[0] for fired in self.fire.await_args_list]

    async def test_continuation_survives_the_user_move_push(self):
        events = await self.controller.send_analyse(
            self.info, self.pre_move_fen, ponder_move=self.reply, defer_events=True
        )
        self.fire.assert_not_awaited()
        self.assertEqual(3, len(events))
        # The depth handover is cached while the analysed position is still live.
        self.controller.state.best_sent_depth.set_best.assert_called_once_with(
            self.info, self.pre_move_fen, self.board, self.reply
        )
        self.board.push(self.user_move)
        await self.controller._publish_analysis_events_for_position(events, self.board.fen())

        published = self.fired_events()
        self.assertEqual(3, len(published))
        for event in published:
            with self.subTest(event=event):
                self.assertEqual(self.board.fen(), event.fen)
                self.assertTrue(analysis_event_matches_position(event.fen, self.board.fen()))
        self.board.push(self.reply)
        for event in published:
            with self.subTest(stale_event=event):
                self.assertFalse(analysis_event_matches_position(event.fen, self.board.fen()))

    async def test_regular_clock_analysis_stays_tied_to_its_position(self):
        await self.controller.send_analyse(self.info, self.pre_move_fen)
        self.board.push(self.user_move)

        events = self.fired_events()
        self.assertEqual(3, len(events))
        for event in events:
            with self.subTest(event=event):
                self.assertFalse(analysis_event_matches_position(event.fen, self.board.fen()))


class _StopAfterEngineSwitch(Exception):
    pass


class TestTutorFollowsVariantSwitch(unittest.IsolatedAsyncioTestCase):
    """Tutor analyses standard chess only: a switch to a variant engine stops it, the switch back resyncs it."""

    def setUp(self):
        self.tutor = PicoTutor(
            i_ucishell=UciShell(hostname="", username="", key_file="", password=""),
            i_engine_path="engines/x86_64/a-stock8",
        )
        for name in ("best_engine", "obvious_engine"):
            tutor_engine = Mock(start_analysis=AsyncMock(), stop=AsyncMock())
            tutor_engine.loaded_ok.return_value = True
            setattr(self.tutor, name, tutor_engine)
        dgtmenu = SimpleNamespace(
            get_picowatcher=Mock(return_value=True),
            get_picocoach=Mock(return_value=PicoCoach.COACH_OFF),
            get_picoexplorer=Mock(return_value=False),
            get_picocomment=Mock(return_value=PicoComment.COM_OFF),
            get_engine_rspeed=Mock(return_value=1.0),
            get_engine_rdisplay=Mock(return_value=False),
        )
        self.state = SimpleNamespace(
            position_checkpoint_restore_pending=False,
            interaction_mode=Mode.ANALYSIS,
            play_mode=PlayMode.USER_WHITE,
            variant="chess",
            game=chess.Board(),
            _threecheck_board=None,
            _atomic_board=None,
            _racingkings_board=None,
            _antichess_board=None,
            picotutor=self.tutor,
            flag_picotutor=True,
            dgtmenu=dgtmenu,
            engine_file="engines/x86_64/stockfish",
            artwork_in_use=False,
            rating=None,
            game_declared=False,
            loaded_pgn_finished=False,
            best_sent_depth=SimpleNamespace(reset=Mock()),
            engine_board_copy=Mock(),
            new_game_msg=Mock(return_value="new game"),
            is_user_turn=Mock(return_value=True),
        )
        self.controller = object.__new__(mainloop.MainLoop)
        self.controller.state = self.state
        self.controller.engine = self.fake_engine("chess")
        self.controller.shared = None
        self.controller.loop = None
        self.controller.uci_local_shell = None
        self.controller._clear_set_position_ack = Mock()
        self.controller._clear_position_checkpoint = Mock()
        self.controller.get_rid_of_engine_move = AsyncMock()
        self.controller.stop_search = AsyncMock()
        self.controller._start_or_stop_analysis_as_needed = AsyncMock()
        self.controller.emulation_mode = Mock(return_value=False)
        self.controller.remote_engine_mode = Mock(return_value=False)
        self.controller.pgn_mode = Mock(return_value=False)
        self.controller.calc_engine_mame_par = Mock(return_value="")
        for target, attribute in (
            (mainloop.DisplayMsg, "show"),
            (mainloop.ModeInfo, "set_variant"),
            (mainloop.ModeInfo, "set_retro_features"),
        ):
            start_patch(self, target, attribute, AsyncMock() if attribute == "show" else Mock())
        # stop the handler once the engine switch has reached Tutor and analysis routing
        start_patch(self, mainloop, "clear_preserved_mame_history", Mock(side_effect=_StopAfterEngineSwitch))

    def fake_engine(self, variant):
        return SimpleNamespace(
            variant=variant,
            get_name=Mock(return_value="Engine"),
            get_pgn_options=Mock(return_value={}),
            open_engine=AsyncMock(),
            loaded_ok=Mock(return_value=True),
            startup=AsyncMock(return_value=True),
            newgame=AsyncMock(),
            quit=AsyncMock(),
            set_mode=Mock(),
            should_skip_engine_analyser=Mock(return_value=False),
            is_thinking=Mock(return_value=False),
            get_mame_capabilities=Mock(return_value=SimpleNamespace(retro_info=Mock(return_value=""))),
        )

    async def select_engine(self, variant):
        start_patch(self, mainloop, "UciEngine", Mock(return_value=self.fake_engine(variant)))
        with self.assertRaises(_StopAfterEngineSwitch):
            await self.controller.process_main_events(
                Event.NEW_ENGINE(eng={"file": f"engines/x86_64/{variant}"}, eng_text={}, options={}, show_ok=False)
            )

    def tutor_owns_analysis(self):
        return self.controller.is_coach_analyser() and self.tutor.can_use_coach_analyser()

    async def test_engine_selections_run_in_order_without_blocking_clock_events(self):
        queue = asyncio.Queue()
        release = asyncio.Event()
        seen = []
        first, level, second, clock = Event.NEW_ENGINE(), Event.LEVEL(), Event.NEW_ENGINE(), Event.CLOCK_TIME()

        async def handle(event):
            seen.append(event)
            if event is first:
                await release.wait()

        self.controller.event_tasks = set()
        self.controller.process_main_events = handle
        for event in (first, level, second, clock, None):
            queue.put_nowait(event)
        with patch.object(mainloop, "evt_queue", queue):
            await asyncio.wait_for(self.controller.event_consumer(), 2)
            release.set()
            await asyncio.wait_for(queue.join(), 2)
        self.assertEqual([first, clock, level, second], seen)

    async def test_leaving_pgn_engine_retires_headers_at_move_zero(self):
        self.state.engine_file = "engines/x86_64/extra/pgn_engine"
        self.controller.pgn_mode = mainloop.MainLoop.pgn_mode.__get__(self.controller)
        self.controller.shared = {"headers": {"Event": "Replay", "Result": "1/2-1/2"}}
        with patch.object(mainloop.ModeInfo, "pgn_mode", True):
            await self.select_engine("chess")
            self.assertFalse(mainloop.ModeInfo.get_pgn_mode())
            self.assertNotIn("headers", self.controller.shared)

    async def test_variant_engine_stops_tutor_and_standard_engine_resyncs_it(self):
        self.state.game.push_san("e4")
        await self.controller.set_picotutor_position(new_game=True)
        await self.controller.engine_mode()
        self.assertTrue(self.tutor_owns_analysis())

        await self.select_engine("atomic")
        self.assertEqual("atomic", self.state.variant)
        self.assertFalse(self.controller.picotutor_mode())
        self.assertFalse(self.tutor_owns_analysis())  # the selected engine drives the clock
        self.tutor.best_engine.stop.assert_awaited()
        self.state.game.push_san("e5")  # Tutor no longer follows the game

        self.tutor.best_engine.start_analysis.reset_mock()
        await self.select_engine("chess")
        self.assertEqual("chess", self.state.variant)
        self.assertTrue(self.state.dgtmenu.get_picowatcher())
        # leaving atomic resets the game, and Tutor follows it before it analyses again
        self.assertEqual(self.state.game.fen(), self.tutor.board.fen())
        self.assertEqual(self.state.game.move_stack, self.tutor.board.move_stack)
        self.assertTrue(self.tutor.analyse_both_sides)
        self.assertTrue(self.tutor_owns_analysis())
        analysed_board = self.tutor.best_engine.start_analysis.await_args.args[0]
        self.assertEqual(self.state.game.fen(), analysed_board.fen())
