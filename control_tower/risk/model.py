"""Task 3: 6-node Bayesian Network for Delivery Risk.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

from collections import Counter
from itertools import product
from math import isfinite
import random
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination
from pgmpy.models import DiscreteBayesianNetwork

from control_tower.contracts import RiskEstimate
from control_tower.interfaces import RiskAnswer, RiskQuery
from delivery.identity import STAMP

MODEL_REVISION = "bn-risk-v1"
RISK_LAMBDA = 0.96

NODES: Tuple[str, ...] = (
    "weather",
    "rush_hour",
    "sensor_outage",
    "vehicle_condition",
    "congestion",
    "delay",
)

DOMAINS: Dict[str, Tuple[str, ...]] = {
    "weather": ("clear", "rain"),
    "rush_hour": ("no", "yes"),
    "sensor_outage": ("no", "yes"),
    "vehicle_condition": ("good", "worn"),
    "congestion": ("low", "high"),
    "delay": ("no", "yes"),
}

EDGES: Tuple[Tuple[str, str], ...] = (
    ("weather", "congestion"),
    ("rush_hour", "congestion"),
    ("congestion", "delay"),
    ("sensor_outage", "delay"),
    ("vehicle_condition", "delay"),
)

PARENTS: Dict[str, Tuple[str, ...]] = {
    "weather": (),
    "rush_hour": (),
    "sensor_outage": (),
    "vehicle_condition": (),
    "congestion": ("weather", "rush_hour"),
    "delay": ("congestion", "sensor_outage", "vehicle_condition"),
}

# True data-generating probabilities used ONLY by the synthetic city simulator
_TRUE_PRIORS: Dict[str, Dict[str, float]] = {
    "weather": {"clear": 0.70, "rain": 0.30},
    "rush_hour": {"no": 0.65, "yes": 0.35},
    "sensor_outage": {"no": 0.85, "yes": 0.15},
    "vehicle_condition": {"good": 0.80, "worn": 0.20},
}

_TRUE_CONGESTION_P_HIGH: Dict[Tuple[str, str], float] = {
    ("clear", "no"): 0.10,
    ("clear", "yes"): 0.65,
    ("rain", "no"): 0.45,
    ("rain", "yes"): 0.92,
}

_TRUE_DELAY_P_YES: Dict[Tuple[str, str, str], float] = {
    ("low", "no", "good"): 0.05,
    ("low", "no", "worn"): 0.28,
    ("low", "yes", "good"): 0.32,
    ("low", "yes", "worn"): 0.58,
    ("high", "no", "good"): 0.48,
    ("high", "no", "worn"): 0.74,
    ("high", "yes", "good"): 0.78,
    ("high", "yes", "worn"): 0.94,
}


def simulate_observations(
    n_obs: int = 2000, seed: int = 501426
) -> List[Dict[str, str]]:
    """Generate reproducible simulated observations from the 6-node city process."""
    if n_obs < 1:
        raise ValueError("n_obs must be positive")
    rng = random.Random(seed)
    rows: List[Dict[str, str]] = []

    for _ in range(n_obs):
        w = "rain" if rng.random() < _TRUE_PRIORS["weather"]["rain"] else "clear"
        r = "yes" if rng.random() < _TRUE_PRIORS["rush_hour"]["yes"] else "no"
        so = (
            "yes"
            if rng.random() < _TRUE_PRIORS["sensor_outage"]["yes"]
            else "no"
        )
        vc = (
            "worn"
            if rng.random() < _TRUE_PRIORS["vehicle_condition"]["worn"]
            else "good"
        )

        p_cong_high = _TRUE_CONGESTION_P_HIGH[(w, r)]
        c = "high" if rng.random() < p_cong_high else "low"

        p_delay_yes = _TRUE_DELAY_P_YES[(c, so, vc)]
        d = "yes" if rng.random() < p_delay_yes else "no"

        rows.append(
            {
                "weather": w,
                "rush_hour": r,
                "sensor_outage": so,
                "vehicle_condition": vc,
                "congestion": c,
                "delay": d,
            }
        )
    return rows


def estimate_cpts(
    observations: Sequence[Mapping[str, str]], smoothing_alpha: float = 1.0
) -> Dict[str, Dict[Tuple[str, ...], Dict[str, float]]]:
    """Estimate all CPTs from observed counts with Laplace smoothing."""
    if not observations:
        raise ValueError("Cannot estimate CPTs from empty observations")
    if smoothing_alpha < 0:
        raise ValueError("smoothing_alpha must be non-negative")

    cpts: Dict[str, Dict[Tuple[str, ...], Dict[str, float]]] = {}

    for node in NODES:
        parents = PARENTS[node]
        domain = DOMAINS[node]
        node_cpt: Dict[Tuple[str, ...], Dict[str, float]] = {}

        if not parents:
            counts = Counter(row[node] for row in observations)
            total = len(observations) + smoothing_alpha * len(domain)
            node_cpt[()] = {
                state: (counts.get(state, 0) + smoothing_alpha) / total
                for state in domain
            }
        else:
            parent_domains = [DOMAINS[p] for p in parents]
            for parent_vals in product(*parent_domains):
                matching = [
                    row
                    for row in observations
                    if all(row[p] == pv for p, pv in zip(parents, parent_vals))
                ]
                counts = Counter(row[node] for row in matching)
                total = len(matching) + smoothing_alpha * len(domain)
                node_cpt[parent_vals] = {
                    state: (counts.get(state, 0) + smoothing_alpha) / total
                    for state in domain
                }

        cpts[node] = node_cpt

    return cpts


def risk_aware_cost(base_cost: float, p_delay: float, lam: float = RISK_LAMBDA) -> float:
    """Apply assigned risk-aware road cost formula: c * (1 + lambda * P(delay))."""
    if not isfinite(base_cost) or base_cost < 0:
        raise ValueError("base_cost must be non-negative")
    if not (0.0 <= p_delay <= 1.0):
        raise ValueError("p_delay must be in [0, 1]")
    if not isfinite(lam) or lam < 0:
        raise ValueError('lambda must be finite and nonnegative')
    return float(base_cost) * (1.0 + float(lam) * float(p_delay))


class DeliveryRiskModel:
    """Implements the control_tower.interfaces.RiskModel protocol."""

    def __init__(
        self,
        *,
        n_observations: int = 2000,
        sim_seed: int = 501426,
        smoothing_alpha: float = 1.0,
        model_revision: str = MODEL_REVISION,
        sampler_seed: int = 501426,
    ) -> None:
        self.model_revision = model_revision
        self.smoothing_alpha = smoothing_alpha
        self.sampler_seed = sampler_seed
        self.group_stamp = STAMP

        self.observations = simulate_observations(n_observations, seed=sim_seed)
        self.cpts = estimate_cpts(
            self.observations, smoothing_alpha=smoothing_alpha
        )
        self.bn = self._build_pgmpy_model()
        self._ve = VariableElimination(self.bn)

    def _build_pgmpy_model(self) -> DiscreteBayesianNetwork:
        model = DiscreteBayesianNetwork(list(EDGES))
        cpds: List[TabularCPD] = []

        for node in NODES:
            parents = PARENTS[node]
            domain = DOMAINS[node]
            state_names = {node: list(domain)}

            if not parents:
                probs = self.cpts[node][()]
                values = [[probs[s]] for s in domain]
                cpd = TabularCPD(
                    variable=node,
                    variable_card=len(domain),
                    values=values,
                    state_names=state_names,
                )
            else:
                for p in parents:
                    state_names[p] = list(DOMAINS[p])
                parent_combos = list(product(*(DOMAINS[p] for p in parents)))
                values = [
                    [self.cpts[node][combo][s] for combo in parent_combos]
                    for s in domain
                ]
                cpd = TabularCPD(
                    variable=node,
                    variable_card=len(domain),
                    values=values,
                    evidence=list(parents),
                    evidence_card=[len(DOMAINS[p]) for p in parents],
                    state_names=state_names,
                )
            cpds.append(cpd)

        model.add_cpds(*cpds)
        assert model.check_model(), "Bayesian Network validation failed"
        return model

    def _validate_evidence(
        self, evidence: Iterable[Tuple[str, str]]
    ) -> Dict[str, str]:
        ev_dict: Dict[str, str] = {}
        for node, value in evidence:
            if node not in DOMAINS:
                raise ValueError(f"Unknown BN node: {node!r}")
            if value not in DOMAINS[node]:
                raise ValueError(
                    f"Invalid value {value!r} for node {node!r}; expected one of {DOMAINS[node]}"
                )
            if node in ev_dict:
                raise ValueError(f"Duplicate evidence node: {node!r}")
            ev_dict[node] = value
        return ev_dict

    def _sample_once(self, rng: random.Random) -> Dict[str, str]:
        """Draw one full sample in topological order from estimated CPTs."""
        sample: Dict[str, str] = {}
        for node in NODES:
            parents = PARENTS[node]
            key = tuple(sample[p] for p in parents) if parents else ()
            probs = self.cpts[node][key]
            u = rng.random()
            cum = 0.0
            chosen = DOMAINS[node][-1]
            for state in DOMAINS[node]:
                cum += probs[state]
                if u <= cum:
                    chosen = state
                    break
            sample[node] = chosen
        return sample

    def exact_posterior(
        self, target: str, evidence: Mapping[str, str]
    ) -> Dict[str, float]:
        """Exact posterior P(target | evidence) using pgmpy VariableElimination."""
        evidence = self._validate_evidence(evidence.items())
        if target not in DOMAINS:
            raise ValueError(f"Unknown target node: {target!r}")
        if target in evidence:
            return {
                s: (1.0 if s == evidence[target] else 0.0)
                for s in DOMAINS[target]
            }
        factor = self._ve.query(variables=[target], evidence=dict(evidence))
        return {
            state: float(factor.values[idx])
            for idx, state in enumerate(DOMAINS[target])
        }

    def rejection_sample(
        self,
        target: str,
        evidence: Mapping[str, str],
        n_samples: int,
        *,
        seed: int | None = None,
    ) -> Tuple[Dict[str, float], int]:
        """Custom from-scratch rejection sampling over the estimated CPTs."""
        evidence = self._validate_evidence(evidence.items())
        if target not in DOMAINS:
            raise ValueError(f"Unknown target node: {target!r}")
        if n_samples < 1:
            raise ValueError("n_samples must be positive")

        rng = random.Random(self.sampler_seed if seed is None else seed)
        counts = {s: 0 for s in DOMAINS[target]}
        accepted = 0

        for _ in range(n_samples):
            s = self._sample_once(rng)
            if all(s[k] == v for k, v in evidence.items()):
                counts[s[target]] += 1
                accepted += 1

        if accepted == 0:
            raise ValueError(
                f"Zero accepted samples out of {n_samples} for evidence {dict(evidence)}"
            )

        return {k: v / accepted for k, v in counts.items()}, accepted

    def query(self, request: RiskQuery) -> RiskAnswer:
        """Fulfill the control_tower.interfaces.RiskModel protocol for P(delay='yes'|e)."""
        if request.model_revision != self.model_revision:
            raise ValueError(
                f"Model revision mismatch: expected {self.model_revision!r}, got {request.model_revision!r}"
            )
        ev_dict = self._validate_evidence(request.evidence)

        if request.method == "exact":
            dist = self.exact_posterior("delay", ev_dict)
            estimate = RiskEstimate(dist["yes"], request.evidence)
            return RiskAnswer(
                query=request, estimate=estimate, accepted_samples=None
            )

        if request.method == "rejection":
            assert request.samples is not None
            dist, accepted = self.rejection_sample(
                "delay", ev_dict, request.samples
            )
            estimate = RiskEstimate(dist["yes"], request.evidence)
            return RiskAnswer(
                query=request, estimate=estimate, accepted_samples=accepted
            )

        raise ValueError(f"Unsupported inference method: {request.method!r}")
