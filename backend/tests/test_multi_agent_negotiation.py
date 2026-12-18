from dataclasses import replace
from unittest import TestCase

from app.agents.arbiter_agent import ArbiterAgent, RiskScoringPolicy
from app.agents.coordinator import MultiAgentNegotiationOrchestrator
from app.agents.finder_agent import FinderAgent
from app.agents.protocol import NegotiationBlackboard, NegotiationStateMachine
from app.agents.scoring import answer_similarity, valid_slot
from app.domain.entities import HandoverPlanEntity, ItemEntity, NegotiationSessionEntity, NegotiationRecord


class DecisionTests(TestCase):
    def test_admin_plan_and_approval_invariant(self) -> None:
        approved = NegotiationSessionEntity(state="APPROVED")
        with self.assertRaises(ValueError):
            NegotiationRecord(approved)
        invalid = HandoverPlanEntity(meeting_point="off_campus", time_slot="tomorrow")
        with self.assertRaises(ValueError):
            NegotiationRecord(approved, handover_plan=invalid)
        escalated = NegotiationRecord(NegotiationSessionEntity(
            state="ESCALATED", arbiter_decision="ESCALATE_ADMIN"))
        resolved = NegotiationStateMachine.approve_escalation(escalated)
        self.assertEqual(resolved.session.state, "APPROVED")
        self.assertEqual(resolved.session.arbiter_decision, "ESCALATE_ADMIN")
        self.assertEqual(resolved.session.admin_decision, "approve")
        self.assertEqual(resolved.handover_plan.meeting_point, "security_office")
        self.assertEqual(resolved.handover_plan.time_slot, "工作日 12:30-13:00")
        self.assertEqual(resolved.handover_plan.round_agreed, 0)

    def test_invalid_time_and_dates(self) -> None:
        self.assertTrue(valid_slot("2028-02-29 12:00-12:30"))
        for invalid in ("随时", "2026-02-29 12:00-13:00", "次日 01:00-00:30", "周一 25:00-26:00"):
            self.assertFalse(valid_slot(invalid))

    def test_p1_to_p6(self) -> None:
        arbiter = ArbiterAgent()
        for score, risk, value, attempt, agreed, expected in [
            (.44, 0, 500, 1, True, "REJECT_SUSPICIOUS"),
            (.45, 0, 0, 1, True, "REQUIRE_MORE_EVIDENCE"),
            (.54, .35, 0, 1, True, "REQUIRE_MORE_EVIDENCE"),
            (.55, .35, 0, 1, True, "ESCALATE_ADMIN"),
            (.71, .34, 0, 2, False, "REQUIRE_MORE_EVIDENCE"),
            (.71, .34, 500, 3, True, "REJECT_SUSPICIOUS"),
            (.72, .34, 499.99, 3, True, "AUTO_APPROVE"),
            (.72, .34, 499.99, 1, False, "ESCALATE_ADMIN"),
            (.72, .34, 500, 1, True, "ESCALATE_ADMIN"),
            (.72, .34, 500.01, 1, True, "ESCALATE_ADMIN"),
            (.72, .74, 0, 1, True, "ESCALATE_ADMIN"),
            (.72, .75, 0, 1, True, "REJECT_SUSPICIOUS"),
        ]:
            with self.subTest(score=score, risk=risk, value=value):
                self.assertEqual(arbiter.adjudicate(score, risk, value, attempt, agreed), expected)

    def test_risk_and_verification(self) -> None:
        self.assertAlmostEqual(RiskScoringPolicy.score(.5, 200, 50, 2, 3), .525)
        self.assertAlmostEqual(RiskScoringPolicy.score(1, 500, 150, 0, 1), .14)
        self.assertFalse(FinderAgent.passed(.64))
        self.assertTrue(FinderAgent.passed(.65))
        self.assertGreaterEqual(answer_similarity("小猫", "有猫咪图案"), .85)
        self.assertLess(answer_similarity("红色三角贴纸", "红"), .45)
        self.assertEqual(answer_similarity("ＡB-123", "ab123"), 1)
        self.assertEqual(answer_similarity("!!!", "!!"), 0)

    def test_transition_constraints(self) -> None:
        move = NegotiationStateMachine.transition
        plan = HandoverPlanEntity(meeting_point="library", time_slot="次日 12:30-13:00")
        self.assertEqual(move("ESCALATED", "APPROVED", plan), "APPROVED")
        self.assertEqual(move("APPROVED", "COMPLETED"), "COMPLETED")
        self.assertEqual(move("CHALLENGING", "REJECTED"), "REJECTED")
        with self.assertRaises(ValueError):
            move("ESCALATED", "APPROVED")
        with self.assertRaises(ValueError):
            move("REJECTED", "APPROVED", plan)


class NegotiationTests(TestCase):
    def setUp(self) -> None:
        self.engine = MultiAgentNegotiationOrchestrator()
        lost = ItemEntity(id=1, owner_id=1, item_type="lost", campus_zone="library")
        found = replace(lost, id=2, owner_id=2, item_type="found", _private_features=[
            {"feature_key": "sticker", "prompt_hint": "隐私提示", "expected_answer": "红色三角贴纸"},
            {"feature_key": "engraving", "prompt_hint": "私密内容", "expected_answer": "AB-123"},
        ])
        self.board = NegotiationBlackboard(NegotiationSessionEntity(), lost, found)
        self.answers = {1: "背面红色三角贴纸", 2: "ab123"}

    def start(self, **changes: object) -> NegotiationBlackboard:
        board = replace(self.board, found_item=replace(self.board.found_item, **changes))
        result = self.engine.start_negotiation(board)
        self.assertEqual(board.session.state, "INIT")
        self.assertEqual(result.session.state, "CHALLENGING")
        return replace(board, session=result.session, challenges=result.challenges)

    def test_approval_and_privacy(self) -> None:
        board = self.start()
        result = self.engine.process_claim_response(board, self.answers, {})
        self.assertEqual(result.session.state, "APPROVED")
        self.assertEqual(result.handover_plan.round_agreed, 1)
        public = str([c.question for c in board.challenges]) + str(result.messages)
        for secret in ("隐私提示", "私密内容", "红色三角贴纸", "AB-123", "ab123"):
            self.assertNotIn(secret, public)
        self.assertEqual(len(result.challenges[0].attempt_history), 1)

    def test_value_and_failed_claim(self) -> None:
        board = self.start(estimated_value=3500)
        result = self.engine.process_claim_response(board, self.answers, {})
        self.assertEqual(result.session.state, "ESCALATED")
        self.assertIsNotNone(result.handover_plan)
        failed = self.engine.process_claim_response(board, {1: "不知道", 2: "没有"}, {})
        self.assertEqual(failed.session.state, "REJECTED")
        self.assertEqual(failed.session.round_count, 0)
        self.assertIsNone(failed.handover_plan)
        with self.assertRaises(ValueError):
            self.engine.process_claim_response(board, {7: "abc"}, {})

    def test_supplements(self) -> None:
        board = self.start()
        for attempt in (1, 2, 3):
            result = self.engine.process_claim_response(board, {1: "红色三角贴纸", 2: "未知"}, {})
            self.assertEqual(result.session.evidence_attempt_count, attempt)
            self.assertEqual(len(result.challenges[1].attempt_history), attempt)
            if attempt < 3:
                self.assertEqual(result.session.state, "NEED_EVIDENCE")
                self.assertEqual(result.messages[-1].content, {
                    "action": "require_more_evidence", "remaining_attempts": 3 - attempt,
                })
            board = replace(board, session=result.session, challenges=result.challenges)
        self.assertEqual(result.session.state, "REJECTED")
        with self.assertRaises(ValueError):
            self.engine.process_claim_response(board, self.answers, {})

    def test_fourth_round_and_impossible_dates(self) -> None:
        finder = {"preferred_zones": ["gym"], "preferred_slots": ["2026-12-19 12:30-13:00"]}
        board = self.start(finder_preferences=finder)
        for day, expected in [(19, "APPROVED"), (20, "ESCALATED")]:
            prefs = {"preferred_zones": ["dorm_north"],
                     "preferred_slots": [f"2026-12-{day} 18:00-18:30"]}
            result = self.engine.process_claim_response(board, self.answers, prefs)
            self.assertEqual(result.session.round_count, 4)
            self.assertEqual(result.session.state, expected)
            self.assertEqual(result.handover_plan is not None, day == 19)

    def test_fallback(self) -> None:
        board = self.start(_private_features=[], category="book", title="线性代数")
        self.assertEqual(len(board.challenges), 1)
        self.assertIn("书", board.challenges[0].question)

    def test_invalid_claim(self) -> None:
        board = self.start()
        with self.assertRaises(ValueError):
            self.engine.start_negotiation(board)
        with self.assertRaises(ValueError):
            self.engine.process_claim_response(board, {1: "红色三角贴纸"})
        with self.assertRaises(ValueError):
            self.engine.process_claim_response(board, self.answers, {"preferred_zones": ["unknown"]})

    def test_multiple_rounds_and_counteroffer(self) -> None:
        board = self.start(finder_preferences={
            "preferred_zones": ["library", "gym"], "preferred_slots": ["次日 12:30-13:00"],
        })
        result = self.engine.process_claim_response(board, self.answers, {
            "preferred_zones": ["gym"], "preferred_slots": ["次日 18:00-18:30"],
        })
        self.assertEqual(result.session.round_count, 2)
        self.assertEqual(result.handover_plan.meeting_point, "gym")
        self.assertEqual(result.handover_plan.time_slot, "次日 12:30-13:00")
