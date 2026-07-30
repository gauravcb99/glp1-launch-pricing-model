"""
Hand-worked verification of the Medicaid Unit Rebate Amount (URA) and 340B
ceiling-price arithmetic in src/gtn_waterfall.py, against the statutory
formulas at 42 CFR 447.509 (URA) and 42 CFR 447.505 / 42 U.S.C. 256b /
42 CFR 10.10 (340B ceiling price).

Run: `python -m pytest tests/test_statutory.py -v` from the project root.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.gtn_waterfall import (  # noqa: E402
    compute_amp,
    compute_best_price,
    compute_basic_rebate,
    compute_cpi_penalty,
    compute_ura,
    compute_340b_ceiling_price,
)


def test_basic_rebate_best_price_driven():
    """
    Hand-worked: AMP=$100, Best Price=$60.
    AMP - Best Price = $40.00
    AMP x 23.1%       = $23.10
    URA = max($40.00, $23.10) = $40.00  (the Best-Price term dominates)
    """
    amp, best_price = 100.0, 60.0
    assert compute_basic_rebate(amp, best_price) == 40.0


def test_basic_rebate_statutory_minimum_driven():
    """
    Hand-worked: AMP=$100, Best Price=$85 (a shallow best price).
    AMP - Best Price = $15.00
    AMP x 23.1%       = $23.10
    URA = max($15.00, $23.10) = $23.10  (the 23.1% statutory floor dominates)
    """
    amp, best_price = 100.0, 85.0
    assert compute_basic_rebate(amp, best_price) == 23.10


def test_cpi_penalty_zero_at_launch():
    """At month 1 (years_elapsed=0), current AMP equals baseline AMP by
    construction, so the inflation penalty must be exactly zero."""
    amp_baseline = 100.0
    penalty = compute_cpi_penalty(amp_current=amp_baseline, amp_baseline=amp_baseline, years_elapsed=0.0, cpi_annual_growth=0.025)
    assert penalty == 0.0


def test_cpi_penalty_hand_worked():
    """
    Hand-worked: AMP grows from a $100 baseline to $115 over 2 years, while
    CPI-U grows at 2.5%/year.
    CPI-adjusted baseline = $100 x (1.025)^2 = $105.0625
    Penalty = max(0, $115 - $105.0625) = $9.9375
    """
    penalty = compute_cpi_penalty(amp_current=115.0, amp_baseline=100.0, years_elapsed=2.0, cpi_annual_growth=0.025)
    assert abs(penalty - 9.9375) < 1e-9


def test_cpi_penalty_negative_growth_floors_at_zero():
    """If AMP grows SLOWER than CPI-U, the penalty must floor at zero, not go negative."""
    penalty = compute_cpi_penalty(amp_current=101.0, amp_baseline=100.0, years_elapsed=2.0, cpi_annual_growth=0.025)
    assert penalty == 0.0


def test_ura_combines_basic_rebate_and_cpi_penalty():
    """
    Hand-worked: AMP=$115, Best Price=$70, baseline AMP=$100, 2 years
    elapsed, 2.5% CPI-U growth.
    Basic rebate = max($115-$70, $115x0.231) = max($45.00, $26.565) = $45.00
    CPI penalty  = max(0, $115 - $100x1.025^2) = max(0, $115-$105.0625) = $9.9375
    URA = $45.00 + $9.9375 = $54.9375
    """
    ura = compute_ura(amp=115.0, best_price=70.0, amp_baseline=100.0, years_elapsed=2.0, cpi_annual_growth=0.025)
    assert abs(ura - 54.9375) < 1e-9


def test_340b_ceiling_price_is_amp_minus_ura():
    """
    Hand-worked, using the URA from the prior test: AMP=$115, URA=$54.9375.
    340B ceiling price = AMP - URA = $115 - $54.9375 = $60.0625
    """
    amp = 115.0
    ura = 54.9375
    ceiling = compute_340b_ceiling_price(amp, ura)
    assert abs(ceiling - 60.0625) < 1e-9


def test_340b_ceiling_price_cannot_exceed_amp():
    """URA is non-negative by construction (max(...) with a floor and a
    non-negative penalty), so the 340B ceiling price can never exceed AMP."""
    amp, best_price = 100.0, 50.0
    ura = compute_ura(amp, best_price, amp_baseline=amp, years_elapsed=0.0, cpi_annual_growth=0.025)
    ceiling = compute_340b_ceiling_price(amp, ura)
    assert ceiling <= amp
    assert ura >= 0


def test_amp_and_best_price_scale_with_wac():
    """
    Sanity check on the WAC->AMP->Best Price scaffolding: with
    AMP_TO_WAC_RATIO=0.80 and BEST_PRICE_DISCOUNT_PCT_OF_WAC=0.46, a
    $1,000 WAC should produce AMP=$800.00 and Best Price=$540.00.
    """
    wac = 1000.0
    amp = compute_amp(wac)
    best_price = compute_best_price(wac)
    assert abs(amp - 800.0) < 1e-9
    assert abs(best_price - 540.0) < 1e-9
