from dataclasses import replace
from datetime import datetime, timedelta, timezone
from math import exp
from unittest import TestCase

from app.agents.coordinator import MultiAgentNegotiationOrchestrator
from app.agents.scoring import CAMPUS_ZONES, HybridMatchingEngine
from app.domain.entities import ItemEntity


class MatchingTests(TestCase):
    def setUp(self) -> None:
        self.engine = HybridMatchingEngine()
        self.lost = ItemEntity(
            id=1, owner_id=1, item_type="lost", title="黑色降噪耳机",
            category="electronics", campus_zone="library",
            public_summary="无线耳机 Sony", event_time=datetime.now(timezone.utc),
        )
        self.found = replace(self.lost, id=2, owner_id=2, item_type="found")

    def test_score_components(self) -> None:
        self.assertEqual(len(CAMPUS_ZONES), 10)
        match = self.engine.score(self.lost, self.found)
        self.assertAlmostEqual(match.total_score, .95)
        self.assertEqual(match.breakdown, {
            "category_score": 1, "text_score": 1, "spatial_score": 1,
            "temporal_score": 1, "attribute_score": .5,
        })
        self.assertTrue(match.explanation)

    def test_temporal_boundaries(self) -> None:
        for hours, expected in [(-25, .1), (-24, .45), (-3, .45), (-2, 1), (72, exp(-1))]:
            found = replace(self.found, event_time=self.lost.event_time + timedelta(hours=hours))
            score = self.engine.score(self.lost, found)
            self.assertAlmostEqual(score.breakdown["temporal_score"], expected)

    def test_normalized_attributes_spatial_and_category(self) -> None:
        lost = replace(self.lost, color="黑色", brand="Sony", tags=["耳机", "降噪"])
        found = replace(self.found, color="black", brand="SONY", tags=["降噪"],
                        category="other", campus_zone="security_office")
        scores = self.engine.score(lost, found).breakdown
        self.assertAlmostEqual(scores["attribute_score"], 2.5 / 3)
        self.assertAlmostEqual(scores["spatial_score"], exp(-.05**2 / (2 * .35**2)))
        self.assertEqual(scores["category_score"], .25)
        self.assertEqual(self.engine.score(lost, replace(found, category="keys"))
                         .breakdown["category_score"], 0)

    def test_public_stable_ranking(self) -> None:
        items = [
            replace(self.found, id=8), replace(self.found, id=4, status="matched"),
            replace(self.found, id=6, title="金色项链", public_summary=""),
            self.lost, self.found,
        ]
        matches = MultiAgentNegotiationOrchestrator().find_matches(self.lost, items, 2)
        self.assertEqual([row.found_item.id for row in matches], [2, 8])
