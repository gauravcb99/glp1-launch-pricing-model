"""
Reproducibility checks: every stochastic module in this project is seeded
(parameters.RANDOM_SEED), and the gross-to-net waterfall is a pure
deterministic calculation. Same inputs must produce identical outputs.

Run: `python -m pytest tests/test_reproducibility.py -v` from the project root.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import parameters as p  # noqa: E402
from src.wtp_research import simulate_cash_pay_panel  # noqa: E402
from src.access_model import build_cohort, simulate as access_simulate  # noqa: E402
from src.gtn_waterfall import compute_monthly_waterfall  # noqa: E402


def test_wtp_panel_reproducible_with_same_seed():
    rng1 = np.random.default_rng(p.RANDOM_SEED)
    rng2 = np.random.default_rng(p.RANDOM_SEED)
    panel1 = simulate_cash_pay_panel(rng1)
    panel2 = simulate_cash_pay_panel(rng2)
    assert np.array_equal(panel1["reservation_price"].values, panel2["reservation_price"].values)


def test_wtp_panel_has_heterogeneity():
    """Regression guard for the size= bug found during development: a
    same-seed run must produce a panel with real variance, not one
    broadcast scalar repeated N times."""
    rng = np.random.default_rng(p.RANDOM_SEED)
    panel = simulate_cash_pay_panel(rng)
    assert panel["reservation_price"].std() > 1.0


def test_access_model_reproducible_with_same_seed():
    seed = p.RANDOM_SEED + 1
    rng1 = np.random.default_rng(seed)
    cohort1 = build_cohort(rng1)
    sim1 = access_simulate(cohort1, rng1)

    rng2 = np.random.default_rng(seed)
    cohort2 = build_cohort(rng2)
    sim2 = access_simulate(cohort2, rng2)

    assert np.array_equal(sim1["final_state"], sim2["final_state"])
    assert np.array_equal(sim1["therapy_start_month"], sim2["therapy_start_month"])
    assert sim1["monthly_state_counts"] == sim2["monthly_state_counts"]


def test_gtn_waterfall_deterministic():
    """The waterfall has no randomness at all — running it twice on
    identical input must be bit-for-bit identical."""
    joint_mix = pd.DataFrame(
        [
            {"month": m, "n_on_therapy": 100, "commercial_covered": 40, "medicaid_covered": 15, "medicare_covered": 10, "cash_pay": 35}
            for m in range(1, 37)
        ]
    )
    result1 = compute_monthly_waterfall(joint_mix)
    result2 = compute_monthly_waterfall(joint_mix)
    pd.testing.assert_frame_equal(result1, result2)


def test_random_seed_is_logged_in_outputs():
    """Rule 3 requires the seed to be logged in results, not just set."""
    import json

    part1_path = ROOT / "outputs" / "part1_wtp_results.json"
    part2_path = ROOT / "outputs" / "part2_access_results.json"
    if part1_path.exists():
        with open(part1_path) as f:
            assert "random_seed" in json.load(f)
    if part2_path.exists():
        with open(part2_path) as f:
            assert "random_seed" in json.load(f)
