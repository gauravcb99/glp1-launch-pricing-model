"""
Fix 2 — price-optimization sweep.

The conjoint revenue-maximizing price (Part 1) is a ceiling on what a
STATIC demand curve supports, not a launch-price recommendation — Part 4's
scenario comparison already showed a lower-price, broader-access posture
beating the revenue-max price on total 36-month net revenue. This module
runs the full Part 2 (access) + Part 3 (gross-to-net) pipeline across a
range of launch prices to find where net revenue actually peaks once
volume, not just unit price, is allowed to respond to price.

WHY VOLUME RESPONDS TO PRICE HERE, WHEN IT DOESN'T ELSEWHERE IN THIS
PROJECT: Part 2's access model does not otherwise make monthly uptake a
function of price — sweeping price against that fixed-volume pipeline
would make net revenue rise with price forever, which is not a genuine
efficient frontier, just an artifact of a demand-blind model. Rather than
invent a new, unsourced elasticity, this sweep scales Part 2's uptake
ceiling by the ratio of the PAYER PANEL's own conjoint share-of-preference
(Part 1) at the test price vs. at the reference price
(parameters.PRICE_OPTIMIZATION_REFERENCE_PRICE) — real, already-computed,
already-sourced data this project built, not a fabricated number.

Cash price is held fixed throughout this sweep (via the gtn_waterfall.py
fix that decoupled it from LAUNCH_WAC_MONTHLY) — WAC and the cash-pay
price are two independently-set numbers (Fix 1), and sweeping one must not
silently move the other.

IMPORTANT LIMITATION, STATED HERE AND NOT SOFTENED ELSEWHERE: the only
price-response mechanism in this sweep is the payer PANEL's own conjoint
preference share — a demand-side effect (would a payer decision-maker
prefer this product over competitors at this price). It is NOT a
supply-side access effect: Part 2's PA approval rates and coverage/
formulary behavior are held exactly constant at every price tested in this
sweep. Real payer behavior plausibly gets more restrictive as list price
rises — that is the exact mechanism behind Part 4's finding that
aggressive-access (deeper rebates bought with broader coverage) beats the
revenue-max price — but no citable, quantifiable price-to-restrictiveness
relationship was found in the literature to model that directly (checked
specifically for this; only general demand-price-elasticity research and
qualitative rebate-economics discussion turned up, neither of which gives
a defensible slope), and one was not invented to fill the gap. This sweep's
net-revenue-maximizing price should be read as "constant-access net-revenue
max," not as a launch-price recommendation — it can and does exceed the
conjoint ceiling in a way real payer access response likely would not
allow unchecked.

Run standalone: `python src/price_optimization.py` from the project root.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import parameters as p  # noqa: E402
from src.style import apply_style, CATEGORICAL, INK_SECONDARY, INK_MUTED  # noqa: E402
from src.access_model import build_cohort, simulate as access_simulate  # noqa: E402
from src.gtn_waterfall import compute_monthly_waterfall  # noqa: E402

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)


def load_payer_share_curve() -> pd.DataFrame:
    path = OUTPUTS / "part1_wtp_results.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found — run src/wtp_research.py first.")
    with open(path) as f:
        part1 = json.load(f)
    return pd.DataFrame(part1["by_panel"]["payer"]["conjoint"]["price_share_response_curve"])


def compute_uptake_elasticity_multiplier(test_price: float, share_curve: pd.DataFrame) -> float:
    """
    Ratio of payer-panel conjoint share-of-preference at test_price vs. at
    the reference price, clipped to documented bounds. >1 means the test
    price is more attractive than the reference (lower price, more share),
    so uptake scales up; <1 means less attractive, uptake scales down.
    """
    curve_max_price = share_curve["price"].max()
    if test_price > curve_max_price:
        raise ValueError(
            f"test_price ${test_price:,.0f} exceeds the payer conjoint share curve's "
            f"defined range (max ${curve_max_price:,.0f}). np.interp would silently "
            f"flatten beyond this point, reintroducing a demand-blind, always-"
            f"increasing-in-price artifact (this exact bug was caught and fixed during "
            f"Fix 2 development — see price_optimization.py module docstring). Widen "
            f"Part 1's NEXTGEN_PRICE_SWEEP before widening PRICE_OPTIMIZATION_SWEEP "
            f"past this bound, don't just silently extrapolate."
        )
    share_at_test = np.interp(test_price, share_curve["price"], share_curve["share_of_preference"])
    share_at_ref = np.interp(
        p.PRICE_OPTIMIZATION_REFERENCE_PRICE, share_curve["price"], share_curve["share_of_preference"]
    )
    ratio = share_at_test / share_at_ref
    return float(np.clip(ratio, p.PRICE_ELASTICITY_UPTAKE_MULT_MIN, p.PRICE_ELASTICITY_UPTAKE_MULT_MAX))


def implied_formulary_tier(test_price: float) -> str:
    """
    A descriptive label only — this project does NOT model access/coverage
    rates as a function of price (Part 2's payer coverage rates are fixed,
    sourced statutory/contractual facts, not a function of THIS launch's
    WAC). This heuristic bucketing exists purely to make the sweep's output
    table readable; it is not a modeled mechanism and should not be read as
    one. Thresholds anchored to real incumbent WAC (Zepbound $1,059.87,
    Wegovy $1,349.02 — see parameters.py).
    """
    if test_price < 500:
        return "ASSUMPTION-LABEL ONLY: near self-pay parity, broad/minimal UM"
    elif test_price < 900:
        return "ASSUMPTION-LABEL ONLY: standard commercial tier, moderate UM"
    elif test_price <= p.WAC_ZEPBOUND_MONTHLY * 1.05:
        return "ASSUMPTION-LABEL ONLY: specialty tier, near incumbent WAC parity"
    else:
        return "ASSUMPTION-LABEL ONLY: premium tier, above incumbent WAC"


def run_price_optimization_sweep() -> pd.DataFrame:
    share_curve = load_payer_share_curve()
    orig_wac = p.LAUNCH_WAC_MONTHLY
    orig_uptake_ceiling = p.UPTAKE_RATE_CEILING_MONTHLY

    rows = []
    for test_price in p.PRICE_OPTIMIZATION_SWEEP:
        multiplier = compute_uptake_elasticity_multiplier(test_price, share_curve)
        p.LAUNCH_WAC_MONTHLY = test_price
        p.UPTAKE_RATE_CEILING_MONTHLY = orig_uptake_ceiling * multiplier

        # Same seed at every price point so only price (and the elasticity
        # it drives) varies — isolates the price effect from simulation
        # noise, rather than letting run-to-run randomness contaminate the
        # comparison across the sweep.
        rng = np.random.default_rng(p.RANDOM_SEED + 1)
        cohort = build_cohort(rng)
        sim = access_simulate(cohort, rng)
        joint_mix = pd.DataFrame(sim["monthly_on_therapy_joint_mix"])
        monthly = compute_monthly_waterfall(joint_mix)

        started = sim["therapy_start_month"] >= 0
        net_revenue = float(monthly["net_revenue"].sum())
        gross_sales = float(monthly["gross_sales"].sum())
        total_units = int(monthly["total_units"].sum())

        rows.append(
            {
                "price": test_price,
                "uptake_elasticity_multiplier": multiplier,
                "net_revenue_36mo": net_revenue,
                "gross_sales_36mo": gross_sales,
                "patients_ever_on_therapy": int(started.sum()),
                "net_to_gross_ratio": net_revenue / gross_sales if gross_sales > 0 else None,
                "blended_net_price_per_patient_month_36mo_avg": (net_revenue / total_units) if total_units > 0 else None,
                "implied_formulary_tier_label": implied_formulary_tier(test_price),
            }
        )

    p.LAUNCH_WAC_MONTHLY = orig_wac
    p.UPTAKE_RATE_CEILING_MONTHLY = orig_uptake_ceiling

    return pd.DataFrame(rows)


def plot_efficient_frontier(sweep_df: pd.DataFrame, constant_access_max_price: float, ceiling_price: float):
    apply_style()
    fig, ax = plt.subplots(figsize=(8, 6))
    sc = ax.scatter(
        sweep_df["patients_ever_on_therapy"],
        sweep_df["net_revenue_36mo"] / 1e6,
        c=sweep_df["price"],
        cmap="viridis",
        s=40,
    )
    cbar = fig.colorbar(sc, ax=ax)
    cbar.set_label("Launch WAC ($/month)")

    rec_row = sweep_df.loc[sweep_df["price"] == constant_access_max_price].iloc[0]
    ceil_row = sweep_df.iloc[(sweep_df["price"] - ceiling_price).abs().argsort()[:1]].iloc[0]
    ax.scatter(
        [rec_row["patients_ever_on_therapy"]], [rec_row["net_revenue_36mo"] / 1e6],
        color=CATEGORICAL[6], s=140, marker="*", zorder=5,
        label=f"Net-rev max, constant access (${constant_access_max_price:,.0f})",
    )
    ax.scatter(
        [ceil_row["patients_ever_on_therapy"]], [ceil_row["net_revenue_36mo"] / 1e6],
        color=CATEGORICAL[1], s=100, marker="D", zorder=5, label=f"Conjoint ceiling (${ceiling_price:,.0f})",
    )

    ax.set_xlabel("Simulated patients ever on therapy")
    ax.set_ylabel("36-month net revenue ($M)")
    ax.set_title("Efficient frontier: net revenue vs. patients treated, by launch price", loc="left", fontsize=12.5, color="#0b0b0b")
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "price_optimization_frontier.png")
    plt.close(fig)


def plot_price_vs_net_revenue(sweep_df: pd.DataFrame, constant_access_max_price: float, ceiling_price: float):
    apply_style()
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(sweep_df["price"], sweep_df["net_revenue_36mo"] / 1e6, color=CATEGORICAL[0], linewidth=2, marker="o", markersize=3)
    ax.axvline(constant_access_max_price, color=CATEGORICAL[6], linewidth=1.5, linestyle="--", label=f"Net-rev max, constant access (${constant_access_max_price:,.0f})")
    ax.axvline(ceiling_price, color=CATEGORICAL[1], linewidth=1.5, linestyle=":", label=f"Conjoint ceiling (${ceiling_price:,.0f})")
    ax.set_xlabel("Launch WAC ($/month)")
    ax.set_ylabel("36-month net revenue ($M)")
    ax.set_title("Net revenue vs. launch price — payer PA/coverage behavior held CONSTANT", loc="left", fontsize=11.5, color="#0b0b0b")
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "price_optimization_curve.png")
    plt.close(fig)


def main():
    print(f"Running price-optimization sweep across {len(p.PRICE_OPTIMIZATION_SWEEP)} price points...")
    sweep_df = run_price_optimization_sweep()

    best_idx = sweep_df["net_revenue_36mo"].idxmax()
    constant_access_max_price = float(sweep_df.loc[best_idx, "price"])
    ceiling_price = p.PRICE_OPTIMIZATION_REFERENCE_PRICE

    plot_efficient_frontier(sweep_df, constant_access_max_price, ceiling_price)
    plot_price_vs_net_revenue(sweep_df, constant_access_max_price, ceiling_price)

    results = {
        "conjoint_revenue_max_price_payer_panel": ceiling_price,
        "net_revenue_max_price_constant_access_monthly": constant_access_max_price,
        "net_revenue_max_price_constant_access_36mo": float(sweep_df.loc[best_idx, "net_revenue_36mo"]),
        "net_revenue_max_price_constant_access_patients_ever_on_therapy": int(sweep_df.loc[best_idx, "patients_ever_on_therapy"]),
        "constant_access_caveat": (
            "THIS IS NOT A LAUNCH-PRICE RECOMMENDATION. "
            "net_revenue_max_price_constant_access_monthly is the price that "
            "maximizes 36-month net revenue in this sweep ONLY under the "
            "assumption that payer PA approval rates and coverage/formulary "
            "behavior stay exactly as sourced/calibrated in Part 2 at every "
            "price tested -- this sweep does not model payers becoming more "
            "restrictive as price rises. The only price-response mechanism "
            "here is the payer PANEL's own conjoint preference share (a "
            "demand-side effect: would a payer decision-maker prefer this "
            "product over competitors at this price), not a supply-side "
            "access effect (would a payer's P&T committee actually approve "
            "PAs or place this drug on formulary at this price). Real payer "
            "behavior plausibly DOES get more restrictive at higher list "
            "prices -- that is the exact mechanism Part 4's scenario "
            "comparison shows mattering (aggressive_access trades deeper "
            "rebates for broader coverage) -- but no citable, quantifiable "
            "price-to-restrictiveness relationship was found to model it "
            "directly here, and one was not invented. This is why this "
            "sweep's net-revenue-maximizing price can exceed the conjoint "
            "ceiling in a way real payer access behavior likely would not "
            "allow unchecked. Treat this figure as 'net-revenue-maximizing "
            "price if access holds constant,' not as what to charge."
        ),
        "sweep": sweep_df.to_dict(orient="records"),
    }

    with open(OUTPUTS / "part5_price_optimization.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print(f"  Conjoint revenue-max ceiling (payer panel, static demand curve):        ${ceiling_price:,.0f}")
    print(f"  Net-revenue-max price, CONSTANT ACCESS assumption (not a recommendation): ${constant_access_max_price:,.0f}")
    print(f"  At that price: net revenue ${sweep_df.loc[best_idx, 'net_revenue_36mo']/1e6:,.1f}M, "
          f"{sweep_df.loc[best_idx, 'patients_ever_on_therapy']:,} patients ever on therapy")
    print(f"  Wrote: {OUTPUTS / 'part5_price_optimization.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
