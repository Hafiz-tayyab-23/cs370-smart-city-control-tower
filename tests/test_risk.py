"""Unit tests for Task 3 Bayesian Network Delivery Risk.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

import math
import unittest

from control_tower.interfaces import RiskQuery
from control_tower.risk.model import (
    DOMAINS,
    MODEL_REVISION,
    NODES,
    DeliveryRiskModel,
    risk_aware_cost,
)
from delivery.identity import STAMP


class DeliveryRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.model = DeliveryRiskModel(n_observations=2000, sim_seed=501426)

    def test_six_nodes_and_cpt_normalization(self) -> None:
        self.assertEqual(len(NODES), 6)
        for node in NODES:
            for combo, dist in self.model.cpts[node].items():
                self.assertEqual(set(dist.keys()), set(DOMAINS[node]))
                self.assertTrue(
                    math.isclose(sum(dist.values()), 1.0, abs_tol=1e-9),
                    f"CPT for {node} {combo} does not sum to 1",
                )

    def test_exact_query_and_stamp(self) -> None:
        q = RiskQuery(
            evidence=(("weather", "rain"), ("rush_hour", "yes")),
            method="exact",
            model_revision=MODEL_REVISION,
        )
        ans = self.model.query(q)
        self.assertIsNone(ans.accepted_samples)
        self.assertEqual(ans.group_stamp, STAMP)
        self.assertGreater(ans.estimate.probability_delay, 0.0)
        self.assertLess(ans.estimate.probability_delay, 1.0)

    def test_explaining_away(self) -> None:
        p_before = self.model.exact_posterior(
            "rush_hour", {"congestion": "high"}
        )["yes"]
        p_after = self.model.exact_posterior(
            "rush_hour", {"congestion": "high", "weather": "rain"}
        )["yes"]
        self.assertLess(p_after, p_before)

    def test_rejection_sampling_tracks_exact(self) -> None:
        ev = (("weather", "rain"), ("rush_hour", "yes"))
        exact = self.model.query(
            RiskQuery(evidence=ev, method="exact", model_revision=MODEL_REVISION)
        ).estimate.probability_delay
        rej = self.model.query(
            RiskQuery(
                evidence=ev,
                method="rejection",
                model_revision=MODEL_REVISION,
                samples=100000,
            )
        )
        self.assertGreater(rej.accepted_samples, 0)
        self.assertLess(abs(rej.estimate.probability_delay - exact), 0.02)

    def test_invalid_evidence_and_revision_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.model.query(
                RiskQuery(
                    evidence=(("unknown_node", "yes"),),
                    method="exact",
                    model_revision=MODEL_REVISION,
                )
            )
        with self.assertRaises(ValueError):
            self.model.query(
                RiskQuery(
                    evidence=(("weather", "snow"),),
                    method="exact",
                    model_revision=MODEL_REVISION,
                )
            )
        with self.assertRaises(ValueError):
            self.model.query(
                RiskQuery(
                    evidence=(("weather", "rain"),),
                    method="exact",
                    model_revision="wrong-rev",
                )
            )

    def test_risk_aware_cost_formula(self) -> None:
        self.assertAlmostEqual(risk_aware_cost(10.0, 0.5, 0.96), 14.8, places=6)


if __name__ == "__main__":
    unittest.main()
