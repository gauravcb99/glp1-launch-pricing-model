"""
Part 1 — simulated willingness-to-pay research for a hypothetical
next-generation GLP-1 obesity therapeutic.

Every respondent, choice, and demand curve in this module is SYNTHETIC.
There is no fielded survey behind any number here. Price and efficacy
ANCHORS are grounded in cited real-world sources (see parameters.py);
the respondent panels, their reservation prices, and the conjoint
data-generating utilities are simulated from those anchors using
documented distributional assumptions.

Three standard pricing-research methods are implemented, and — as of the
segmentation fix below — each is run INDEPENDENTLY on two respondent
panels rather than pooled:
  1. Gabor-Granger        (sequential price acceptance)
  2. Van Westendorp PSM   (price sensitivity meter, four questions)
  3. Discrete choice conjoint (multinomial logit, share-of-preference)

WHY BY-PANEL, NOT POOLED: an earlier version of this module ran
Gabor-Granger and Van Westendorp on the cash-pay panel only, and the
conjoint on a pooled payer+cash-pay panel with a price-sensitivity
interaction term. That produced a $299 vs. $1,049 "3.5x method
disagreement" that was actually a population-mismatch artifact, not a
methodological finding — the three numbers were never measuring the same
population. Running all three methods on both panels independently makes
the real, defensible finding visible: WITHIN a panel, the methods should
broadly agree (and where they don't, the standard method-level caveats
explain why); ACROSS panels, they should NOT agree, because payer
decision-makers and cash-pay consumers are genuinely different buyers who
value this product differently. See README.md, "Why the panels diverge,
and why that is the point."

Run standalone: `python src/wtp_research.py` from the project root.
"""

import json
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import parameters as p  # noqa: E402
from src.style import apply_style, CATEGORICAL, INK_SECONDARY, INK_MUTED, GRIDLINE  # noqa: E402

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

PANEL_COLOR = {"payer": CATEGORICAL[0], "cash_pay": CATEGORICAL[1]}
PANEL_LABEL = {"payer": "Payer panel", "cash_pay": "Cash-pay panel"}


# ===========================================================================
# Synthetic respondent panels
# ===========================================================================

def simulate_payer_panel(rng: np.random.Generator) -> pd.DataFrame:
    """
    Simulated US commercial payer / formulary decision-makers (P&T
    committee proxies). Reservation price = the highest net price per
    patient per month this decision-maker would accept for formulary
    placement, anchored on the SSR Health commercial net-price estimate
    (parameters.NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025).
    """
    n = p.N_RESPONDENTS_PAYER
    anchor = p.NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025
    sigma = p.RESERVATION_PRICE_SIGMA_PAYER

    is_large_employer = rng.random(n) < p.PAYER_PANEL_SHARE_LARGE_EMPLOYER
    employer_mult = np.where(is_large_employer, p.PAYER_LARGE_EMPLOYER_RESERVATION_MULT, 1.0)

    # Lognormal centered on (anchor * employer_mult): mu chosen so the
    # distribution's mean, not median, lands on the anchor.
    mu = np.log(anchor * employer_mult) - 0.5 * sigma**2
    reservation_price = rng.lognormal(mean=mu, sigma=sigma, size=n)

    return pd.DataFrame(
        {
            "respondent_id": [f"payer_{i:04d}" for i in range(n)],
            "segment": "payer",
            "employer_size": np.where(is_large_employer, "5000+", "200-4999"),
            "reservation_price": reservation_price,
        }
    )


def simulate_cash_pay_panel(rng: np.random.Generator) -> pd.DataFrame:
    """
    Simulated US cash-pay / self-pay consumers considering this therapy
    without insurance coverage. Reservation price anchored on the blended
    real self-pay program prices (parameters.CASH_PAY_RESERVATION_ANCHOR_MONTHLY).
    """
    n = p.N_RESPONDENTS_CASH_PAY
    anchor = p.CASH_PAY_RESERVATION_ANCHOR_MONTHLY
    sigma = p.RESERVATION_PRICE_SIGMA_CASH_PAY

    mu = np.log(anchor) - 0.5 * sigma**2
    reservation_price = rng.lognormal(mean=mu, sigma=sigma, size=n)

    return pd.DataFrame(
        {
            "respondent_id": [f"cashpay_{i:04d}" for i in range(n)],
            "segment": "cash_pay",
            "employer_size": "n/a",
            "reservation_price": reservation_price,
        }
    )


# ===========================================================================
# Method 1 — Gabor-Granger
# ===========================================================================

def run_gabor_granger(panel: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """
    Sequential price acceptance. For each ladder price, the probability a
    respondent accepts is modeled as a logistic function centered on their
    latent reservation price (a soft threshold, not a deterministic
    accept/reject cliff — real Gabor-Granger responses are noisy).

    CAVEAT (standard critique of Gabor-Granger in isolation): respondents
    are anchored by the sequence of prices they are shown and evaluate the
    product with no competitive frame of reference, which structurally
    inflates stated willingness to pay relative to a market with visible
    alternatives. Its revenue-maximizing price should be read as an upper
    bound WITHIN this panel, not a standalone recommendation.
    """
    scale = p.GABOR_GRANGER_LOGISTIC_SCALE
    rows = []
    for price in p.GABOR_GRANGER_PRICE_LADDER:
        accept_prob = 1.0 / (1.0 + np.exp((price - panel["reservation_price"].values) / scale))
        acceptance_rate = accept_prob.mean()
        rows.append(
            {
                "price": price,
                "acceptance_rate": acceptance_rate,
                "expected_revenue_per_respondent": price * acceptance_rate,
            }
        )
    df = pd.DataFrame(rows)
    revenue_max_price = float(df.loc[df["expected_revenue_per_respondent"].idxmax(), "price"])
    return df, revenue_max_price


# ===========================================================================
# Method 2 — Van Westendorp Price Sensitivity Meter
# ===========================================================================

def _find_intersection(
    price_grid: np.ndarray, curve_a: np.ndarray, curve_b: np.ndarray, floor: float = 1e-12
) -> tuple[float, bool]:
    """
    Linear-interpolated crossing price of two curves over price_grid.

    Returns (price, identified). `identified` is False in a specific
    degenerate case: curve_a's nonzero (active) region and curve_b's
    nonzero (active) region do not overlap at all — i.e. curve_a has
    already decayed to its floor of 0 before curve_b rises off its own
    floor. When that happens there is a real gap in the underlying
    respondent thresholds (literally zero simulated respondents with a
    stated threshold in that price range), not a genuine crossing —
    the two curves are simply both sitting at 0 across the gap, and a
    naive sign-change test locks onto an arbitrary point at the near
    edge of that gap, reporting false precision. In that case this
    function returns the midpoint of the gap as a disclosed placeholder
    and flags identified=False so callers can report it honestly instead
    of presenting it as a data-derived crossing.
    """
    active_a = np.where(curve_a > floor)[0]
    active_b = np.where(curve_b > floor)[0]
    if len(active_a) and len(active_b):
        a_lo, a_hi = price_grid[active_a[0]], price_grid[active_a[-1]]
        b_lo, b_hi = price_grid[active_b[0]], price_grid[active_b[-1]]
        if a_hi < b_lo or b_hi < a_lo:
            gap_lo, gap_hi = (a_hi, b_lo) if a_hi < b_lo else (b_hi, a_lo)
            return float((gap_lo + gap_hi) / 2.0), False

    diff = curve_a - curve_b
    sign_changes = np.where(np.diff(np.sign(diff)) != 0)[0]
    if len(sign_changes) == 0:
        idx = int(np.argmin(np.abs(diff)))
        return float(price_grid[idx]), False
    i = sign_changes[0]
    x0, x1 = price_grid[i], price_grid[i + 1]
    d0, d1 = diff[i], diff[i + 1]
    return float(x0 + (0 - d0) * (x1 - x0) / (d1 - d0)), True


def run_van_westendorp(panel: pd.DataFrame, rng: np.random.Generator) -> dict:
    """
    Derive the four Van Westendorp PSM curves and their four intersections:
      PMC (point of marginal cheapness)   = "too cheap" ∩ "expensive"
      IPP (indifference price point)      = "cheap" ∩ "expensive"
      PME (point of marginal expensiveness) = "cheap" ∩ "too expensive"
      OPP (optimal price point)           = "too cheap" ∩ "too expensive"
    Acceptable price range = [PMC, PME].

    Each respondent's four stated thresholds (too cheap < cheap < expensive
    < too expensive) are generated by applying documented multipliers to
    their single latent reservation price, then adding per-respondent
    multiplicative noise and sorting to enforce the required ordering.
    """
    n = len(panel)
    res = panel["reservation_price"].values

    def threshold(mult):
        noise = rng.lognormal(mean=0.0, sigma=p.VW_MULT_NOISE_SIGMA, size=n)
        return res * mult * noise

    raw = np.vstack(
        [
            threshold(p.VW_TOO_CHEAP_MULT),
            threshold(p.VW_CHEAP_MULT),
            threshold(p.VW_EXPENSIVE_MULT),
            threshold(p.VW_TOO_EXPENSIVE_MULT),
        ]
    )
    too_cheap, cheap, expensive, too_expensive = np.sort(raw, axis=0)

    price_grid = np.linspace(50, max(too_expensive.max(), 2000), 600)
    too_cheap_curve = np.array([(too_cheap >= x).mean() for x in price_grid])
    cheap_curve = np.array([(cheap >= x).mean() for x in price_grid])
    expensive_curve = np.array([(expensive <= x).mean() for x in price_grid])
    too_expensive_curve = np.array([(too_expensive <= x).mean() for x in price_grid])

    pmc, pmc_identified = _find_intersection(price_grid, too_cheap_curve, expensive_curve)
    ipp, ipp_identified = _find_intersection(price_grid, cheap_curve, expensive_curve)
    pme, pme_identified = _find_intersection(price_grid, cheap_curve, too_expensive_curve)
    opp, opp_identified = _find_intersection(price_grid, too_cheap_curve, too_expensive_curve)

    return {
        "price_grid": price_grid,
        "too_cheap_curve": too_cheap_curve,
        "cheap_curve": cheap_curve,
        "expensive_curve": expensive_curve,
        "too_expensive_curve": too_expensive_curve,
        "pmc": pmc,
        "ipp": ipp,
        "pme": pme,
        "opp": opp,
        "acceptable_range": [pmc, pme],
        "identified": {"pmc": pmc_identified, "ipp": ipp_identified, "pme": pme_identified, "opp": opp_identified},
    }


# ===========================================================================
# Method 3 — Discrete choice conjoint (multinomial logit), fit PER PANEL
# ===========================================================================

FEATURE_NAMES = [
    "price_per_100",
    "efficacy",
    "is_daily_oral",
    "is_improved_tolerability",
    "is_non_preferred_pa",
    "is_cash_pay_only",
]


def _full_factorial_profiles() -> list[dict]:
    profiles = []
    for price, efficacy, dosing, tolerability, coverage in product(
        p.CONJOINT_PRICE_LEVELS,
        p.CONJOINT_EFFICACY_LEVELS,
        p.CONJOINT_DOSING_LEVELS,
        p.CONJOINT_TOLERABILITY_LEVELS,
        p.CONJOINT_COVERAGE_LEVELS,
    ):
        profiles.append(
            {"price": price, "efficacy": efficacy, "dosing": dosing, "tolerability": tolerability, "coverage": coverage}
        )
    return profiles


def _encode_profile(profile: dict) -> np.ndarray:
    """
    Profile attributes alone determine this encoding — a product profile
    (price, efficacy, dosing, tolerability, coverage) means the same thing
    regardless of which panel is looking at it. Segment only enters through
    which panel's DATA (and therefore which panel's fitted price
    sensitivity) is used, not through the encoding itself — so, unlike the
    earlier pooled model, there is no cash-pay interaction column here.
    """
    return np.array(
        [
            profile["price"] / 100.0,
            profile["efficacy"],
            1.0 if profile["dosing"] == "daily_oral" else 0.0,
            1.0 if profile["tolerability"] == "improved_GI_tolerability" else 0.0,
            1.0 if profile["coverage"] == "non_preferred_PA_required" else 0.0,
            1.0 if profile["coverage"] == "cash_pay_only" else 0.0,
        ]
    )


def _true_utility_vector(is_cashpay: int) -> np.ndarray:
    """The hidden data-generating utility for whichever panel is being
    simulated — segment enters ONLY through the price-sensitivity
    multiplier, matching FEATURE_NAMES order."""
    price_mult = (
        p.CONJOINT_PRICE_SENSITIVITY_MULT_CASHPAY if is_cashpay else p.CONJOINT_PRICE_SENSITIVITY_MULT_PAYER
    )
    return np.array(
        [
            p.CONJOINT_TRUE_UTIL_PRICE_PER_100USD * price_mult,
            p.CONJOINT_TRUE_UTIL_EFFICACY_PER_PCT,
            p.CONJOINT_TRUE_UTIL_DAILY_ORAL,
            p.CONJOINT_TRUE_UTIL_IMPROVED_TOLERABILITY,
            p.CONJOINT_TRUE_UTIL_NON_PREFERRED_PA,
            p.CONJOINT_TRUE_UTIL_CASH_PAY_ONLY,
        ]
    )


def simulate_conjoint_choices_for_panel(panel: pd.DataFrame, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, int, int]:
    """
    Simulate choice-based conjoint tasks for a SINGLE panel (payer-only or
    cash-pay-only — segment is uniform within the panel passed in). Random
    full-profile tasks, not a D-efficient designed experiment (see
    limitations in README.md); true utility uses a Gumbel-noise random-
    utility (McFadden) model.

    Returns (X, chosen_idx, n_alts, is_cashpay).
    """
    is_cashpay = 1 if panel["segment"].iloc[0] == "cash_pay" else 0
    true_beta = _true_utility_vector(is_cashpay)

    profiles = _full_factorial_profiles()
    n_alts = p.N_CONJOINT_ALTERNATIVES_PER_TASK
    n_tasks_per_resp = p.N_CONJOINT_TASKS_PER_RESPONDENT

    X_rows = []
    chosen_idx = []
    for _ in range(len(panel)):
        for _ in range(n_tasks_per_resp):
            profile_idx = rng.choice(len(profiles), size=n_alts, replace=False)
            task_X = np.stack([_encode_profile(profiles[i]) for i in profile_idx])
            V = task_X @ true_beta
            noise = rng.gumbel(loc=0.0, scale=p.CONJOINT_CHOICE_NOISE_SCALE, size=n_alts)
            choice = int(np.argmax(V + noise))
            X_rows.append(task_X)
            chosen_idx.append(choice)

    X = np.vstack(X_rows)
    chosen_idx = np.array(chosen_idx)
    return X, chosen_idx, n_alts, is_cashpay


def fit_conditional_logit(X: np.ndarray, chosen_idx: np.ndarray, n_alts: int) -> np.ndarray:
    """
    Maximum-likelihood estimation of a conditional (multinomial) logit —
    the standard discrete-choice model for choice-based conjoint data. This
    is a statistical estimator, not a machine-learning black box: the
    log-likelihood and its analytic gradient are the textbook McFadden
    conditional logit, optimized here with BFGS.
    """
    n_features = X.shape[1]
    n_tasks = len(chosen_idx)
    X3 = X.reshape(n_tasks, n_alts, n_features)

    def nll_and_grad(beta):
        V = X3 @ beta  # (n_tasks, n_alts)
        V = V - V.max(axis=1, keepdims=True)
        expV = np.exp(V)
        P = expV / expV.sum(axis=1, keepdims=True)
        ll = np.sum(V[np.arange(n_tasks), chosen_idx] - np.log(expV.sum(axis=1)))
        X_chosen = X3[np.arange(n_tasks), chosen_idx]
        X_expected = np.einsum("tak,ta->tk", X3, P)
        grad = np.sum(X_chosen - X_expected, axis=0)
        return -ll, -grad

    result = minimize(nll_and_grad, x0=np.zeros(n_features), jac=True, method="BFGS")
    return result.x


def compute_attribute_importance(beta: dict) -> dict:
    """
    Standard conjoint attribute importance: the utility range spanned by
    each attribute's levels, normalized to sum to 100% across attributes.
    """
    price_range = abs(beta["price_per_100"]) * (
        max(p.CONJOINT_PRICE_LEVELS) / 100 - min(p.CONJOINT_PRICE_LEVELS) / 100
    )
    efficacy_range = abs(beta["efficacy"]) * (max(p.CONJOINT_EFFICACY_LEVELS) - min(p.CONJOINT_EFFICACY_LEVELS))
    dosing_range = abs(beta["is_daily_oral"])
    tolerability_range = abs(beta["is_improved_tolerability"])
    coverage_levels = [0.0, beta["is_non_preferred_pa"], beta["is_cash_pay_only"]]
    coverage_range = max(coverage_levels) - min(coverage_levels)

    ranges = {
        "price": price_range,
        "efficacy": efficacy_range,
        "dosing_route": dosing_range,
        "tolerability": tolerability_range,
        "coverage_tier": coverage_range,
    }
    total = sum(ranges.values())
    return {k: round(100 * v / total, 1) for k, v in ranges.items()}


def simulate_share_of_preference_for_panel(beta: dict) -> pd.DataFrame:
    """
    Price-share response curve for the hypothetical next-gen product
    against real competitor profiles, using THIS PANEL's own estimated
    (not true) part-worths — no blending with the other panel. Represents
    "what fraction of THIS panel's decision-makers would prefer the
    next-gen product over the named competitors at price X."
    """
    competitors = p.COMPETITOR_PROFILES
    beta_vec = np.array([beta[k] for k in FEATURE_NAMES])
    rows = []
    for nextgen_price in p.NEXTGEN_PRICE_SWEEP:
        nextgen_profile = {
            "price": nextgen_price,
            "efficacy": p.EFFICACY_NEXTGEN_PCT_WEIGHT_LOSS,
            "dosing": "weekly_injection",
            "tolerability": "improved_GI_tolerability",
            "coverage": "non_preferred_PA_required",
        }
        alt_profiles = [nextgen_profile] + list(competitors.values())
        X_alts = np.stack([_encode_profile(prof) for prof in alt_profiles])
        V = X_alts @ beta_vec
        V -= V.max()
        share = np.exp(V) / np.exp(V).sum()
        rows.append(
            {
                "price": nextgen_price,
                "share_of_preference": share[0],
                "expected_revenue_index": nextgen_price * share[0],
            }
        )
    return pd.DataFrame(rows)


# ===========================================================================
# Per-panel orchestration
# ===========================================================================

def run_full_analysis_for_panel(panel_name: str, panel: pd.DataFrame, rng: np.random.Generator) -> dict:
    gg_df, gg_revenue_max_price = run_gabor_granger(panel)
    vw = run_van_westendorp(panel, rng)

    X, chosen_idx, n_alts, is_cashpay = simulate_conjoint_choices_for_panel(panel, rng)
    beta_hat = fit_conditional_logit(X, chosen_idx, n_alts)
    beta_dict = dict(zip(FEATURE_NAMES, beta_hat.tolist()))

    true_beta = _true_utility_vector(is_cashpay)
    recovery_check = {
        name: {"true": float(true_beta[i]), "estimated": beta_dict[name]} for i, name in enumerate(FEATURE_NAMES)
    }

    importance = compute_attribute_importance(beta_dict)
    wtp_per_pp_efficacy = beta_dict["efficacy"] * 0.01 / abs(beta_dict["price_per_100"]) * 100

    share_df = simulate_share_of_preference_for_panel(beta_dict)
    conjoint_revenue_max_price = float(share_df.loc[share_df["expected_revenue_index"].idxmax(), "price"])

    return {
        "panel_name": panel_name,
        "n_respondents": len(panel),
        "gabor_granger": {
            "demand_curve": gg_df,
            "revenue_max_price": gg_revenue_max_price,
        },
        "van_westendorp": vw,
        "conjoint": {
            "estimated_part_worths": beta_dict,
            "true_vs_estimated_recovery_check": recovery_check,
            "attribute_importance_pct": importance,
            "wtp_per_percentage_point_efficacy_usd": wtp_per_pp_efficacy,
            "price_share_response_curve": share_df,
            "revenue_max_price": conjoint_revenue_max_price,
        },
    }


# ===========================================================================
# Figures — each shows both panels together, since the divergence between
# panels is the point, not something to hide by faceting separately.
# ===========================================================================

def plot_gabor_granger(results_by_panel: dict):
    apply_style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 6.8), sharex=True, height_ratios=[1, 1])

    for panel_name, r in results_by_panel.items():
        gg_df = r["gabor_granger"]["demand_curve"]
        color = PANEL_COLOR[panel_name]
        ax1.plot(gg_df["price"], gg_df["acceptance_rate"] * 100, color=color, marker="o", markersize=4, linewidth=2, label=PANEL_LABEL[panel_name])
        ax2.plot(gg_df["price"], gg_df["expected_revenue_per_respondent"], color=color, marker="s", markersize=4, linewidth=2, label=PANEL_LABEL[panel_name])
        for ax in (ax1, ax2):
            ax.axvline(r["gabor_granger"]["revenue_max_price"], color=color, linewidth=1, linestyle=":")

    ax1.set_ylabel("Simulated acceptance rate (%)")
    ax1.set_ylim(0, 100)
    ax1.set_title("Gabor-Granger by panel — populations, not methods, disagree", loc="left", fontsize=12.5, color="#0b0b0b")
    ax1.legend(loc="upper right", fontsize=9)
    ax2.set_ylabel("Expected revenue\nper respondent ($)")
    ax2.set_xlabel("Monthly price ($)")

    fig.tight_layout()
    fig.savefig(FIGURES / "gabor_granger.png")
    plt.close(fig)


def plot_van_westendorp(results_by_panel: dict):
    apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), sharey=True)

    for ax, (panel_name, r) in zip(axes, results_by_panel.items()):
        vw = r["van_westendorp"]
        grid = vw["price_grid"]
        ax.plot(grid, vw["too_cheap_curve"] * 100, color=CATEGORICAL[0], linewidth=2, label="Too cheap")
        ax.plot(grid, vw["cheap_curve"] * 100, color=CATEGORICAL[2], linewidth=2, label="Cheap")
        ax.plot(grid, vw["expensive_curve"] * 100, color=CATEGORICAL[1], linewidth=2, label="Expensive")
        ax.plot(grid, vw["too_expensive_curve"] * 100, color=CATEGORICAL[6], linewidth=2, label="Too expensive")
        for key in ("pmc", "ipp", "pme", "opp"):
            ax.axvline(vw[key], color=INK_MUTED, linewidth=0.8, linestyle=":")
        star = {k: ("*" if not ok else "") for k, ok in vw["identified"].items()}
        summary = (
            f"PMC ${vw['pmc']:,.0f}{star['pmc']}\nOPP ${vw['opp']:,.0f}{star['opp']}\n"
            f"IPP ${vw['ipp']:,.0f}{star['ipp']}\nPME ${vw['pme']:,.0f}{star['pme']}"
        )
        if any(not ok for ok in vw["identified"].values()):
            summary += "\n*not data-identified\n (see limitations)"
        ax.text(
            0.97, 0.60, summary, transform=ax.transAxes, ha="right", va="top", fontsize=8.5,
            color=INK_SECONDARY, family="monospace",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#fcfcfb", edgecolor=GRIDLINE),
        )
        ax.set_xlabel("Monthly price ($)")
        ax.set_xlim(0, grid.max())
        ax.set_title(PANEL_LABEL[panel_name], loc="left", fontsize=12, color="#0b0b0b")

    axes[0].set_ylabel("Cumulative % of simulated respondents")
    axes[0].set_ylim(0, 100)
    axes[1].legend(loc="upper left", bbox_to_anchor=(0.42, 0.98), fontsize=8.5)
    fig.suptitle("Van Westendorp by panel", fontsize=13, color="#0b0b0b", x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(FIGURES / "van_westendorp.png")
    plt.close(fig)


def plot_share_of_preference(results_by_panel: dict):
    apply_style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 6.8), sharex=True, height_ratios=[1, 1])

    for panel_name, r in results_by_panel.items():
        share_df = r["conjoint"]["price_share_response_curve"]
        color = PANEL_COLOR[panel_name]
        ax1.plot(share_df["price"], share_df["share_of_preference"] * 100, color=color, marker="o", markersize=4, linewidth=2, label=PANEL_LABEL[panel_name])
        ax2.plot(share_df["price"], share_df["expected_revenue_index"], color=color, marker="s", markersize=4, linewidth=2, label=PANEL_LABEL[panel_name])
        for ax in (ax1, ax2):
            ax.axvline(r["conjoint"]["revenue_max_price"], color=color, linewidth=1, linestyle=":")

    ax1.set_ylabel("Share of preference (%)")
    ax1.set_title("Conjoint share-of-preference by panel", loc="left", fontsize=12.5, color="#0b0b0b")
    ax1.legend(loc="upper right", fontsize=9)
    ax2.set_ylabel("Revenue index\n(price × share)")
    ax2.set_xlabel("Next-gen product monthly price ($)")

    fig.tight_layout()
    fig.savefig(FIGURES / "conjoint_price_share.png")
    plt.close(fig)


def plot_attribute_importance(results_by_panel: dict):
    apply_style()
    attrs = list(next(iter(results_by_panel.values()))["conjoint"]["attribute_importance_pct"].keys())
    y = np.arange(len(attrs))
    height = 0.35

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i, (panel_name, r) in enumerate(results_by_panel.items()):
        importance = r["conjoint"]["attribute_importance_pct"]
        values = [importance[a] for a in attrs]
        offset = (i - 0.5) * height
        ax.barh(y + offset, values, height=height, color=PANEL_COLOR[panel_name], label=PANEL_LABEL[panel_name])
        for yi, v in zip(y + offset, values):
            ax.text(v + 1, yi, f"{v:.1f}%", va="center", fontsize=8, color=INK_SECONDARY)

    ax.set_yticks(y)
    ax.set_yticklabels(attrs)
    ax.set_xlabel("Relative importance (%)")
    ax.set_xlim(0, 50)
    ax.legend(loc="lower right", fontsize=9)
    ax.set_title("Conjoint attribute importance by panel", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "conjoint_attribute_importance.png")
    plt.close(fig)


# ===========================================================================
# Main
# ===========================================================================

def main():
    rng = np.random.default_rng(p.RANDOM_SEED)

    payer_panel = simulate_payer_panel(rng)
    cashpay_panel = simulate_cash_pay_panel(rng)

    results_by_panel = {
        "payer": run_full_analysis_for_panel("payer", payer_panel, rng),
        "cash_pay": run_full_analysis_for_panel("cash_pay", cashpay_panel, rng),
    }

    plot_gabor_granger(results_by_panel)
    plot_van_westendorp(results_by_panel)
    plot_share_of_preference(results_by_panel)
    plot_attribute_importance(results_by_panel)

    def serialize_panel(r):
        return {
            "n_respondents": r["n_respondents"],
            "gabor_granger": {
                "demand_curve": r["gabor_granger"]["demand_curve"].to_dict(orient="records"),
                "revenue_max_price": r["gabor_granger"]["revenue_max_price"],
            },
            "van_westendorp": {
                "pmc": r["van_westendorp"]["pmc"],
                "ipp": r["van_westendorp"]["ipp"],
                "pme": r["van_westendorp"]["pme"],
                "opp": r["van_westendorp"]["opp"],
                "acceptable_range": r["van_westendorp"]["acceptable_range"],
                "identified": r["van_westendorp"]["identified"],
            },
            "conjoint": {
                "estimated_part_worths": r["conjoint"]["estimated_part_worths"],
                "true_vs_estimated_recovery_check": r["conjoint"]["true_vs_estimated_recovery_check"],
                "attribute_importance_pct": r["conjoint"]["attribute_importance_pct"],
                "wtp_per_percentage_point_efficacy_usd": r["conjoint"]["wtp_per_percentage_point_efficacy_usd"],
                "price_share_response_curve": r["conjoint"]["price_share_response_curve"].to_dict(orient="records"),
                "revenue_max_price": r["conjoint"]["revenue_max_price"],
            },
        }

    by_panel = {name: serialize_panel(r) for name, r in results_by_panel.items()}

    results = {
        "random_seed": p.RANDOM_SEED,
        "panel_sizes": {"payer": int(p.N_RESPONDENTS_PAYER), "cash_pay": int(p.N_RESPONDENTS_CASH_PAY)},
        "by_panel": by_panel,
        "note_on_methodology": (
            "Each of the three methods (Gabor-Granger, Van Westendorp, conjoint) is run "
            "INDEPENDENTLY on each panel. There is no pooled/reconciled cross-panel estimate "
            "in this file by design — see README.md 'Why the panels diverge, and why that is "
            "the point.' Within a panel, compare the three methods. Across panels, expect "
            "divergence; that divergence is the finding, not noise to average away."
        ),
    }

    with open(OUTPUTS / "part1_wtp_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print("Part 1 — WTP research complete (segmented by panel).")
    for panel_name, r in results_by_panel.items():
        print(f"\n  --- {PANEL_LABEL[panel_name]} (n={r['n_respondents']}) ---")
        print(f"  Gabor-Granger revenue-max price:  ${r['gabor_granger']['revenue_max_price']:,.0f}")
        vw = r["van_westendorp"]
        flags = "".join(f" [{k.upper()} NOT DATA-IDENTIFIED]" for k, ok in vw["identified"].items() if not ok)
        print(f"  Van Westendorp: PMC ${vw['pmc']:,.0f}  OPP ${vw['opp']:,.0f}  IPP ${vw['ipp']:,.0f}  PME ${vw['pme']:,.0f}{flags}")
        print(f"  Conjoint revenue-max price:       ${r['conjoint']['revenue_max_price']:,.0f}")
        print(f"  Conjoint attribute importance:    {r['conjoint']['attribute_importance_pct']}")
        print(f"  WTP per 1pp efficacy:             ${r['conjoint']['wtp_per_percentage_point_efficacy_usd']:,.2f}/mo")
    print(f"\n  Wrote: {OUTPUTS / 'part1_wtp_results.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
