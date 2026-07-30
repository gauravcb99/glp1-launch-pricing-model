"""
Part 4 — Monte Carlo simulation and sensitivity analysis.

Runs the full Part 2 (access) + Part 3 (gross-to-net) pipeline end to end,
2,500 times, redrawing six genuinely uncertain parameters each iteration
from documented distributions (see parameters.py PART 4 section for the
rationale behind every low/mode/high triple) plus a fresh random seed for
the underlying agent-level simulation each time. This produces the full
distribution of 36-month net revenue the earlier parts only gave a single
point estimate for.

The tornado diagram ranks parameters by their actual contribution to
variance in net revenue — computed via standardized OLS regression
coefficients across the Monte Carlo sample, not asserted. Because the six
drivers are drawn independently, each squared standardized coefficient IS
that driver's share of explained variance (a standard variance-
decomposition identity for independent regressors), so ranking by
|coefficient| x (driver's empirical spread) is a statistically grounded
ranking, not a guess.

This module is itself a rules-engine Monte Carlo (random parameter draws
run through the same deterministic simulation/calculation code as Parts
2-3), not a machine-learning model.

Run standalone: `python src/monte_carlo.py` from the project root. Takes a
few minutes (2,500 full 20,000-agent x 36-month simulations).
"""

import json
import sys
import time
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

MC_DRIVERS = [
    "pa_approval_rate",
    "discontinuation_hazard_scale",
    "commercial_rebate_pct",
    "medicaid_coverage_share",
    "share_340b",
    "competitor_response_scale",
]

DRIVER_LABELS = {
    "pa_approval_rate": "PA first-submission approval rate",
    "discontinuation_hazard_scale": "Discontinuation hazard (overall scale)",
    "commercial_rebate_pct": "Commercial rebate depth",
    "medicaid_coverage_share": "Medicaid coverage share (channel mix)",
    "share_340b": "340B share of volume",
    "competitor_response_scale": "Competitor price response (uptake scale)",
}


def sample_drivers(rng: np.random.Generator) -> dict:
    specs = {
        "pa_approval_rate": p.MC_PA_APPROVAL_RATE,
        "discontinuation_hazard_scale": p.MC_DISCONTINUATION_HAZARD_SCALE,
        "commercial_rebate_pct": p.MC_COMMERCIAL_REBATE_PCT,
        "medicaid_coverage_share": p.MC_MEDICAID_COVERAGE_SHARE,
        "share_340b": p.MC_SHARE_OF_VOLUME_340B,
        "competitor_response_scale": p.MC_COMPETITOR_RESPONSE_UPTAKE_SCALE,
    }
    return {k: rng.triangular(v["low"], v["mode"], v["high"]) for k, v in specs.items()}


def apply_driver_overrides(draw: dict, orig_hazard_baseline: float, orig_uptake_ceiling: float):
    p.PA_FIRST_SUBMISSION_APPROVAL_RATE = draw["pa_approval_rate"]
    p.DISCONTINUATION_HAZARD_BASELINE_MONTHLY = orig_hazard_baseline * draw["discontinuation_hazard_scale"]
    p.COMMERCIAL_REBATE_PCT_OF_WAC = draw["commercial_rebate_pct"]
    p.MEDICAID_STATE_COVERAGE_SHARE = draw["medicaid_coverage_share"]
    p.SHARE_OF_VOLUME_340B = draw["share_340b"]
    p.UPTAKE_RATE_CEILING_MONTHLY = orig_uptake_ceiling * draw["competitor_response_scale"]


def apply_named_overrides(overrides: dict):
    """
    For deterministic scenario runs (Part 4 SCENARIOS), not random draws.

    BUG FIXED HERE: gtn_waterfall.py's cash price is computed from
    LAUNCH_CASH_PAY_MONTHLY (a value precomputed once from CASH_PAY_TO_WAC_
    RATIO at parameters.py import time), NOT recomputed from CASH_PAY_TO_WAC_
    RATIO at call time — that decoupling was deliberate (Fix 2, so sweeping
    LAUNCH_WAC_MONTHLY in price_optimization.py wouldn't silently drag cash
    price along with it). But it meant the cash_pay_forward scenario's
    "CASH_PAY_TO_WAC_RATIO": 0.22 override did nothing to the actual price
    used anywhere — setattr updated an attribute nothing reads directly
    anymore. Caught by the fresh-clone reproducibility check in the final
    step (cash_pay_forward's net revenue silently differed from every
    previously-reported number: $54.4M vs. the stale $40.7M cited
    throughout Fix 3/4 and both deliverable files, all of which were
    computed before this decoupling and never re-verified after it).
    Recomputing the derived constant here, at override-application time,
    is the fix — this is the ONLY overridden attribute in SCENARIOS that
    feeds a cached derived value rather than being read live at point of
    use (verified directly, not assumed, for all other override keys).
    """
    for name, value in overrides.items():
        setattr(p, name, value)
    if "CASH_PAY_TO_WAC_RATIO" in overrides:
        p.LAUNCH_CASH_PAY_MONTHLY = round(p.LAUNCH_WAC_MONTHLY * p.CASH_PAY_TO_WAC_RATIO, 2)


def run_pipeline_once(seed: int) -> dict:
    rng = np.random.default_rng(seed)
    cohort = build_cohort(rng)
    sim = access_simulate(cohort, rng)
    joint_mix = pd.DataFrame(sim["monthly_on_therapy_joint_mix"])
    monthly = compute_monthly_waterfall(joint_mix)

    started = sim["therapy_start_month"] >= 0
    return {
        "net_revenue_36mo": float(monthly["net_revenue"].sum()),
        "gross_sales_36mo": float(monthly["gross_sales"].sum()),
        "patients_ever_on_therapy": int(started.sum()),
        "patients_on_therapy_month36": int(monthly.iloc[-1]["total_units"]),
        "insured_net_price_per_patient_month": float(
            monthly["insured_net_revenue"].sum() / monthly["insured_units"].sum()
        ),
    }


# ===========================================================================
# Monte Carlo loop
# ===========================================================================

def run_monte_carlo() -> pd.DataFrame:
    orig_hazard_baseline = p.DISCONTINUATION_HAZARD_BASELINE_MONTHLY
    orig_uptake_ceiling = p.UPTAKE_RATE_CEILING_MONTHLY
    orig_values = {
        "PA_FIRST_SUBMISSION_APPROVAL_RATE": p.PA_FIRST_SUBMISSION_APPROVAL_RATE,
        "DISCONTINUATION_HAZARD_BASELINE_MONTHLY": orig_hazard_baseline,
        "COMMERCIAL_REBATE_PCT_OF_WAC": p.COMMERCIAL_REBATE_PCT_OF_WAC,
        "MEDICAID_STATE_COVERAGE_SHARE": p.MEDICAID_STATE_COVERAGE_SHARE,
        "SHARE_OF_VOLUME_340B": p.SHARE_OF_VOLUME_340B,
        "UPTAKE_RATE_CEILING_MONTHLY": orig_uptake_ceiling,
    }

    rng = np.random.default_rng(p.RANDOM_SEED + 2)  # distinct stream from Parts 1-2
    rows = []
    t0 = time.time()
    n = p.N_MONTE_CARLO_ITERATIONS
    for i in range(n):
        draw = sample_drivers(rng)
        apply_driver_overrides(draw, orig_hazard_baseline, orig_uptake_ceiling)
        sim_seed = int(rng.integers(0, 2**31 - 1))
        outcome = run_pipeline_once(sim_seed)
        rows.append({**draw, **outcome, "iteration": i})
        if (i + 1) % 250 == 0:
            elapsed = time.time() - t0
            rate = (i + 1) / elapsed
            eta = (n - i - 1) / rate
            print(f"  {i + 1}/{n} iterations ({elapsed:.0f}s elapsed, ~{eta:.0f}s remaining)")

    for k, v in orig_values.items():
        setattr(p, k, v)

    return pd.DataFrame(rows)


# ===========================================================================
# Sensitivity (tornado) via standardized regression
# ===========================================================================

def compute_tornado(mc_df: pd.DataFrame) -> pd.DataFrame:
    X = mc_df[MC_DRIVERS].values
    y = mc_df["net_revenue_36mo"].values

    X_mean = X.mean(axis=0)
    X_std = X.std(axis=0)
    X_z = (X - X_mean) / X_std
    y_z = (y - y.mean()) / y.std()

    X_design = np.column_stack([np.ones(len(X_z)), X_z])
    beta, _, _, _ = np.linalg.lstsq(X_design, y_z, rcond=None)
    standardized_coefs = beta[1:]  # drop intercept

    y_pred_z = X_design @ beta
    r_squared = 1 - np.sum((y_z - y_pred_z) ** 2) / np.sum(y_z**2)

    rows = []
    for j, driver in enumerate(MC_DRIVERS):
        raw_coef = standardized_coefs[j] * y.std() / X_std[j]  # back out $ per unit of raw driver
        p10, p90 = np.percentile(X[:, j], [10, 90])
        swing = abs(raw_coef) * (p90 - p10)
        rows.append(
            {
                "driver": driver,
                "label": DRIVER_LABELS[driver],
                "standardized_coef": standardized_coefs[j],
                "variance_share_pct": 100 * standardized_coefs[j] ** 2 / sum(standardized_coefs**2),
                "p10": p10,
                "p90": p90,
                "net_revenue_swing_p10_p90": swing,
            }
        )
    df = pd.DataFrame(rows).sort_values("net_revenue_swing_p10_p90", ascending=False).reset_index(drop=True)
    df.attrs["r_squared"] = r_squared
    return df


# ===========================================================================
# Scenario comparison (deterministic)
# ===========================================================================

def run_scenarios() -> pd.DataFrame:
    # Snapshot the TRUE default value of every attribute any scenario
    # might override, before any scenario runs, so each scenario starts
    # from the same clean baseline and "base" (empty overrides) reflects
    # parameters.py's actual documented values.
    all_overridden_keys = {k for overrides in p.SCENARIOS.values() for k in overrides}
    # LAUNCH_CASH_PAY_MONTHLY is a DERIVED attribute apply_named_overrides
    # also mutates whenever CASH_PAY_TO_WAC_RATIO is overridden — it must be
    # snapshotted and restored too, even though no SCENARIOS dict names it
    # directly, or cash_pay_forward's fix would leak into later scenarios.
    if any("CASH_PAY_TO_WAC_RATIO" in overrides for overrides in p.SCENARIOS.values()):
        all_overridden_keys.add("LAUNCH_CASH_PAY_MONTHLY")
    true_defaults = {k: getattr(p, k) for k in all_overridden_keys}

    rows = []
    for name, overrides in p.SCENARIOS.items():
        for k, v in true_defaults.items():
            setattr(p, k, v)  # reset to true defaults before applying this scenario's overrides
        apply_named_overrides(overrides)
        outcome = run_pipeline_once(p.RANDOM_SEED + 1)  # same seed as Part 2/3 base case, for comparability
        rows.append({"scenario": name, **outcome})

    for k, v in true_defaults.items():
        setattr(p, k, v)  # leave the module in its documented default state

    return pd.DataFrame(rows)


# ===========================================================================
# Figures
# ===========================================================================

def plot_net_revenue_distribution(mc_df: pd.DataFrame, threshold: float):
    apply_style()
    values = mc_df["net_revenue_36mo"] / 1e6
    p10, p50, p90 = np.percentile(values, [10, 50, 90])

    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    counts, _, _ = ax.hist(values, bins=50, color=CATEGORICAL[0], alpha=0.85)
    bar_max = counts.max()
    # Generous headroom above the tallest bar so label rows never overlap
    # the histogram itself, and two clearly separated label rows so the
    # P10/P50/P90 row and the base-case row never collide with each other
    # even when their x-positions are close (as P50 and the base case are
    # here, only ~$1.8M apart).
    ax.set_ylim(0, bar_max * 1.55)
    row1_y = bar_max * 1.12
    row2_y = bar_max * 1.38
    for val, label in [(p10, "P10"), (p50, "P50 (median)"), (p90, "P90")]:
        ax.axvline(val, color=INK_MUTED, linewidth=1, linestyle=":", ymax=1 / 1.55)
        ax.annotate(f"{label}\n${val:,.1f}M", xy=(val, row1_y), fontsize=8, color=INK_SECONDARY, ha="center", va="bottom")
    ax.axvline(threshold / 1e6, color=CATEGORICAL[6], linewidth=1.5, linestyle="--", ymax=1 / 1.55)
    ax.annotate(f"Base case ${threshold/1e6:,.1f}M", xy=(threshold / 1e6, row2_y), fontsize=8.5, color=CATEGORICAL[6], ha="center", va="bottom", weight="bold")
    ax.set_xlabel("36-month net revenue ($M)")
    ax.set_ylabel(f"Monte Carlo iterations (of {len(mc_df):,})")
    ax.set_title("Distribution of 36-month net revenue across 2,500 Monte Carlo draws", loc="left", fontsize=12.5, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "monte_carlo_distribution.png")
    plt.close(fig)


def plot_tornado(tornado_df: pd.DataFrame):
    apply_style()
    df = tornado_df.sort_values("net_revenue_swing_p10_p90", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    colors = [CATEGORICAL[0] if c >= 0 else CATEGORICAL[6] for c in df["standardized_coef"]]
    ax.barh(df["label"], df["net_revenue_swing_p10_p90"] / 1e6, color=colors)
    for i, (v, pct) in enumerate(zip(df["net_revenue_swing_p10_p90"] / 1e6, df["variance_share_pct"])):
        ax.text(v + 0.1, i, f"{pct:.0f}% of variance", va="center", fontsize=8.5, color=INK_SECONDARY)
    ax.set_xlabel("Net revenue swing, driver's P10 -> P90 ($M)")
    ax.set_title("Tornado: which driver moves net revenue the most", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "tornado_diagram.png")
    plt.close(fig)


def plot_scenario_comparison(scenarios_df: pd.DataFrame):
    apply_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8))
    labels = scenarios_df["scenario"].str.replace("_", " ").str.title()
    ax1.bar(labels, scenarios_df["net_revenue_36mo"] / 1e6, color=CATEGORICAL[0])
    ax1.set_ylabel("36-month net revenue ($M)")
    ax1.set_title("Net revenue by scenario", loc="left", fontsize=12, color="#0b0b0b")
    ax1.tick_params(axis="x", rotation=20)

    ax2.bar(labels, scenarios_df["patients_ever_on_therapy"], color=CATEGORICAL[2])
    ax2.set_ylabel("Simulated patients ever on therapy")
    ax2.set_title("Patients treated by scenario", loc="left", fontsize=12, color="#0b0b0b")
    ax2.tick_params(axis="x", rotation=20)

    fig.suptitle("Access vs. margin: the scenario trade-off", fontsize=13, color="#0b0b0b", x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(FIGURES / "scenario_comparison.png")
    plt.close(fig)


# ===========================================================================
# Main
# ===========================================================================

def main():
    print(f"Part 4 — running {p.N_MONTE_CARLO_ITERATIONS:,} Monte Carlo iterations...")
    mc_df = run_monte_carlo()

    values = mc_df["net_revenue_36mo"]
    p10, p50, p90 = np.percentile(values, [10, 50, 90])
    mean, std = values.mean(), values.std()

    # Threshold = deterministic Part 3 base case (see parameters.NET_REVENUE_THRESHOLD_SOURCE)
    base_case = run_pipeline_once(p.RANDOM_SEED + 1)
    threshold = base_case["net_revenue_36mo"]
    prob_below = float((values < threshold).mean())

    tornado_df = compute_tornado(mc_df)

    print("Running scenario comparison...")
    scenarios_df = run_scenarios()

    plot_net_revenue_distribution(mc_df, threshold)
    plot_tornado(tornado_df)
    plot_scenario_comparison(scenarios_df)

    results = {
        "n_iterations": p.N_MONTE_CARLO_ITERATIONS,
        "random_seed": p.RANDOM_SEED + 2,
        "net_revenue_distribution": {
            "mean": float(mean),
            "std": float(std),
            "p10": float(p10),
            "p50_median": float(p50),
            "p90": float(p90),
        },
        "base_case_net_revenue_36mo": threshold,
        "probability_below_base_case": prob_below,
        "tornado_ranking": tornado_df.to_dict(orient="records"),
        "tornado_r_squared": float(tornado_df.attrs["r_squared"]),
        "scenario_comparison": scenarios_df.to_dict(orient="records"),
        "driver_distributions": {
            "pa_approval_rate": p.MC_PA_APPROVAL_RATE,
            "discontinuation_hazard_scale": p.MC_DISCONTINUATION_HAZARD_SCALE,
            "commercial_rebate_pct": p.MC_COMMERCIAL_REBATE_PCT,
            "medicaid_coverage_share": p.MC_MEDICAID_COVERAGE_SHARE,
            "share_340b": p.MC_SHARE_OF_VOLUME_340B,
            "competitor_response_scale": p.MC_COMPETITOR_RESPONSE_UPTAKE_SCALE,
        },
    }

    with open(OUTPUTS / "part4_montecarlo_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print("\nPart 4 — Monte Carlo and sensitivity analysis complete.")
    print(f"  Net revenue distribution (36mo, n={p.N_MONTE_CARLO_ITERATIONS:,}):")
    print(f"    Mean: ${mean/1e6:,.1f}M   Std: ${std/1e6:,.1f}M")
    print(f"    P10:  ${p10/1e6:,.1f}M   P50: ${p50/1e6:,.1f}M   P90: ${p90/1e6:,.1f}M")
    print(f"  Base case: ${threshold/1e6:,.1f}M | P(net revenue < base case) = {prob_below:.1%}")
    print(f"  Tornado ranking (top driver first), R^2={tornado_df.attrs['r_squared']:.2f}:")
    for _, row in tornado_df.iterrows():
        print(f"    {row['label']:45s} {row['variance_share_pct']:5.1f}% of variance, swing ${row['net_revenue_swing_p10_p90']/1e6:,.1f}M")
    print("  Scenario comparison:")
    for _, row in scenarios_df.iterrows():
        print(f"    {row['scenario']:20s} net ${row['net_revenue_36mo']/1e6:,.1f}M, patients {row['patients_ever_on_therapy']:,}")
    print(f"  Wrote: {OUTPUTS / 'part4_montecarlo_results.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
