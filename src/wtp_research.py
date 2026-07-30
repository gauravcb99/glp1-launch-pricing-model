"""
Part 1 — simulated willingness-to-pay research for a hypothetical
next-generation GLP-1 obesity therapeutic.

Every respondent, choice, and demand curve in this module is SYNTHETIC.
There is no fielded survey behind any number here. Price and efficacy
ANCHORS are grounded in cited real-world sources (see parameters.py);
the respondent panels, their reservation prices, and the conjoint
data-generating utilities are simulated from those anchors using
documented distributional assumptions.

Three standard pricing-research methods are implemented:
  1. Gabor-Granger        (sequential price acceptance)
  2. Van Westendorp PSM   (price sensitivity meter, four questions)
  3. Discrete choice conjoint (multinomial logit, share-of-preference)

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
    bound, not a standalone recommendation — see the reconciliation
    discussion in README.md.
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

def _find_intersection(price_grid: np.ndarray, curve_a: np.ndarray, curve_b: np.ndarray) -> float:
    """Linear-interpolated crossing price of two curves over price_grid."""
    diff = curve_a - curve_b
    sign_changes = np.where(np.diff(np.sign(diff)) != 0)[0]
    if len(sign_changes) == 0:
        idx = int(np.argmin(np.abs(diff)))
        return float(price_grid[idx])
    i = sign_changes[0]
    x0, x1 = price_grid[i], price_grid[i + 1]
    d0, d1 = diff[i], diff[i + 1]
    return float(x0 + (0 - d0) * (x1 - x0) / (d1 - d0))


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

    pmc = _find_intersection(price_grid, too_cheap_curve, expensive_curve)
    ipp = _find_intersection(price_grid, cheap_curve, expensive_curve)
    pme = _find_intersection(price_grid, cheap_curve, too_expensive_curve)
    opp = _find_intersection(price_grid, too_cheap_curve, too_expensive_curve)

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
    }


# ===========================================================================
# Method 3 — Discrete choice conjoint (multinomial logit)
# ===========================================================================

FEATURE_NAMES = [
    "price_per_100",
    "price_per_100_x_cashpay",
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


def _encode_profile(profile: dict, is_cashpay: int) -> np.ndarray:
    return np.array(
        [
            profile["price"] / 100.0,
            (profile["price"] / 100.0) * is_cashpay,
            profile["efficacy"],
            1.0 if profile["dosing"] == "daily_oral" else 0.0,
            1.0 if profile["tolerability"] == "improved_GI_tolerability" else 0.0,
            1.0 if profile["coverage"] == "non_preferred_PA_required" else 0.0,
            1.0 if profile["coverage"] == "cash_pay_only" else 0.0,
        ]
    )


def _true_utility_vector(is_cashpay: int) -> np.ndarray:
    price_mult = (
        p.CONJOINT_PRICE_SENSITIVITY_MULT_CASHPAY if is_cashpay else p.CONJOINT_PRICE_SENSITIVITY_MULT_PAYER
    )
    # Matches FEATURE_NAMES order. The interaction term is only used at
    # simulation time via price_mult on the base price feature (see
    # simulate_conjoint_choices); the "true" vector here is for reporting
    # the payer-segment truth against which estimates are compared.
    return np.array(
        [
            p.CONJOINT_TRUE_UTIL_PRICE_PER_100USD * price_mult,
            0.0,
            p.CONJOINT_TRUE_UTIL_EFFICACY_PER_PCT,
            p.CONJOINT_TRUE_UTIL_DAILY_ORAL,
            p.CONJOINT_TRUE_UTIL_IMPROVED_TOLERABILITY,
            p.CONJOINT_TRUE_UTIL_NON_PREFERRED_PA,
            p.CONJOINT_TRUE_UTIL_CASH_PAY_ONLY,
        ]
    )


def simulate_conjoint_choices(panel: pd.DataFrame, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, int]:
    """
    Simulate choice-based conjoint tasks: for each simulated respondent and
    each of N_CONJOINT_TASKS_PER_RESPONDENT tasks, draw
    N_CONJOINT_ALTERNATIVES_PER_TASK distinct profiles from the full
    factorial design (random full-profile tasks, not a D-efficient
    designed experiment — see limitations in README.md), compute each
    alternative's true utility under a random-utility (McFadden) model with
    Gumbel-distributed noise, and record which alternative the simulated
    respondent picks (utility-maximizing choice).

    Returns (X, chosen_idx, n_alts) where X has shape
    (n_tasks * n_alts, n_features) and chosen_idx has shape (n_tasks,).
    """
    profiles = _full_factorial_profiles()
    n_alts = p.N_CONJOINT_ALTERNATIVES_PER_TASK
    n_tasks_per_resp = p.N_CONJOINT_TASKS_PER_RESPONDENT
    n_features = len(FEATURE_NAMES)

    X_rows = []
    chosen_idx = []

    for _, resp in panel.iterrows():
        is_cashpay = 1 if resp["segment"] == "cash_pay" else 0
        true_beta = _true_utility_vector(is_cashpay).copy()
        # apply the segment price-sensitivity multiplier directly to the
        # base price coefficient (the interaction slot stays 0 here since
        # it is an ESTIMATION device, not part of the true per-respondent DGP)
        for _ in range(n_tasks_per_resp):
            profile_idx = rng.choice(len(profiles), size=n_alts, replace=False)
            task_X = np.stack([_encode_profile(profiles[i], is_cashpay) for i in profile_idx])
            V = task_X @ true_beta
            noise = rng.gumbel(loc=0.0, scale=p.CONJOINT_CHOICE_NOISE_SCALE, size=n_alts)
            choice = int(np.argmax(V + noise))
            X_rows.append(task_X)
            chosen_idx.append(choice)

    X = np.vstack(X_rows)
    chosen_idx = np.array(chosen_idx)
    return X, chosen_idx, n_alts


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


def simulate_share_of_preference(beta: dict, panel: pd.DataFrame) -> pd.DataFrame:
    """
    Price-share response curve for the hypothetical next-gen product
    against real competitor profiles, using ESTIMATED (not true) part-worths
    — as an analyst would in a real engagement, where the true DGP is
    unknown. Segment-specific price sensitivity uses the estimated
    interaction term. Aggregate share blends the payer and cash-pay panels
    in the same proportion as the survey panel itself (parameters.
    N_RESPONDENTS_PAYER / N_RESPONDENTS_CASH_PAY) — a simplification flagged
    in README.md "What this model does not do", since Part 2 builds a more
    careful, sourced payer-mix model for the actual population.
    """
    competitors = p.COMPETITOR_PROFILES
    rows = []
    n_payer = (panel["segment"] == "payer").sum()
    n_cashpay = (panel["segment"] == "cash_pay").sum()
    n_total = n_payer + n_cashpay

    for nextgen_price in p.NEXTGEN_PRICE_SWEEP:
        nextgen_profile = {
            "price": nextgen_price,
            "efficacy": p.EFFICACY_NEXTGEN_PCT_WEIGHT_LOSS,
            "dosing": "weekly_injection",
            "tolerability": "improved_GI_tolerability",
            "coverage": "non_preferred_PA_required",
        }
        alt_profiles = [nextgen_profile] + list(competitors.values())

        seg_shares = {}
        for seg, is_cashpay in (("payer", 0), ("cash_pay", 1)):
            beta_vec = np.array(
                [
                    beta["price_per_100"] + beta["price_per_100_x_cashpay"] * is_cashpay,
                    0.0,
                    beta["efficacy"],
                    beta["is_daily_oral"],
                    beta["is_improved_tolerability"],
                    beta["is_non_preferred_pa"],
                    beta["is_cash_pay_only"],
                ]
            )
            X_alts = np.stack([_encode_profile(prof, is_cashpay) for prof in alt_profiles])
            V = X_alts @ beta_vec
            V -= V.max()
            share = np.exp(V) / np.exp(V).sum()
            seg_shares[seg] = share[0]  # nextgen is alt 0

        blended_share = (n_payer * seg_shares["payer"] + n_cashpay * seg_shares["cash_pay"]) / n_total
        rows.append(
            {
                "price": nextgen_price,
                "share_of_preference": blended_share,
                "expected_revenue_index": nextgen_price * blended_share,
            }
        )
    return pd.DataFrame(rows)


# ===========================================================================
# Figures
# ===========================================================================

def plot_gabor_granger(gg_df: pd.DataFrame, revenue_max_price: float):
    apply_style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.5, 6.4), sharex=True, height_ratios=[1, 1])

    ax1.plot(gg_df["price"], gg_df["acceptance_rate"] * 100, color=CATEGORICAL[0], marker="o", markersize=5, linewidth=2)
    ax1.set_ylabel("Simulated acceptance rate (%)")
    ax1.set_ylim(0, 100)
    ax1.set_title("Gabor-Granger: simulated demand and revenue curves", loc="left", fontsize=13, color="#0b0b0b")

    ax2.plot(gg_df["price"], gg_df["expected_revenue_per_respondent"], color=CATEGORICAL[1], marker="s", markersize=5, linewidth=2)
    ax2.set_ylabel("Expected revenue\nper respondent ($)")
    ax2.set_xlabel("Monthly price ($)")

    for ax in (ax1, ax2):
        ax.axvline(revenue_max_price, color=INK_MUTED, linewidth=1, linestyle=":")
    ax2.annotate(
        f"Revenue-max price ${revenue_max_price:,.0f}",
        xy=(revenue_max_price, gg_df["expected_revenue_per_respondent"].max()),
        xytext=(8, -4),
        textcoords="offset points",
        fontsize=9,
        color=INK_SECONDARY,
    )

    fig.tight_layout()
    fig.savefig(FIGURES / "gabor_granger.png")
    plt.close(fig)


def plot_van_westendorp(vw: dict):
    apply_style()
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    grid = vw["price_grid"]
    ax.plot(grid, vw["too_cheap_curve"] * 100, color=CATEGORICAL[0], linewidth=2, label="Too cheap")
    ax.plot(grid, vw["cheap_curve"] * 100, color=CATEGORICAL[2], linewidth=2, label="Cheap")
    ax.plot(grid, vw["expensive_curve"] * 100, color=CATEGORICAL[1], linewidth=2, label="Expensive")
    ax.plot(grid, vw["too_expensive_curve"] * 100, color=CATEGORICAL[6], linewidth=2, label="Too expensive")

    for key in ("pmc", "ipp", "pme", "opp"):
        ax.axvline(vw[key], color=INK_MUTED, linewidth=0.8, linestyle=":")

    summary = (
        f"PMC (marginal cheapness)   ${vw['pmc']:,.0f}\n"
        f"OPP (optimal price)        ${vw['opp']:,.0f}\n"
        f"IPP (indifference price)   ${vw['ipp']:,.0f}\n"
        f"PME (marginal expensiveness) ${vw['pme']:,.0f}"
    )
    ax.text(
        0.98,
        0.55,
        summary,
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        color=INK_SECONDARY,
        family="monospace",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#fcfcfb", edgecolor=GRIDLINE),
    )

    ax.set_xlabel("Monthly price ($)")
    ax.set_ylabel("Cumulative % of simulated respondents")
    ax.set_ylim(0, 100)
    ax.set_xlim(0, grid.max())
    ax.legend(loc="upper left", bbox_to_anchor=(0.62, 0.98), fontsize=9)
    ax.set_title("Van Westendorp Price Sensitivity Meter", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "van_westendorp.png")
    plt.close(fig)


def plot_share_of_preference(share_df: pd.DataFrame, revenue_max_price: float):
    apply_style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.5, 6.4), sharex=True, height_ratios=[1, 1])

    ax1.plot(share_df["price"], share_df["share_of_preference"] * 100, color=CATEGORICAL[0], marker="o", markersize=4, linewidth=2)
    ax1.set_ylabel("Share of preference (%)")
    ax1.set_title("Conjoint share-of-preference vs. price (next-gen product)", loc="left", fontsize=13, color="#0b0b0b")

    ax2.plot(share_df["price"], share_df["expected_revenue_index"], color=CATEGORICAL[1], marker="s", markersize=4, linewidth=2)
    ax2.set_ylabel("Revenue index\n(price × share)")
    ax2.set_xlabel("Next-gen product monthly price ($)")

    for ax in (ax1, ax2):
        ax.axvline(revenue_max_price, color=INK_MUTED, linewidth=1, linestyle=":")
    ax2.annotate(
        f"Revenue-max price ${revenue_max_price:,.0f}",
        xy=(revenue_max_price, share_df["expected_revenue_index"].max()),
        xytext=(8, -4),
        textcoords="offset points",
        fontsize=9,
        color=INK_SECONDARY,
    )

    fig.tight_layout()
    fig.savefig(FIGURES / "conjoint_price_share.png")
    plt.close(fig)


def plot_attribute_importance(importance: dict):
    apply_style()
    labels = list(importance.keys())
    values = [importance[k] for k in labels]
    order = np.argsort(values)
    labels = [labels[i] for i in order]
    values = [values[i] for i in order]

    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    ax.barh(labels, values, color=CATEGORICAL[0])
    for i, v in enumerate(values):
        ax.text(v + 1, i, f"{v:.1f}%", va="center", fontsize=9, color=INK_SECONDARY)
    ax.set_xlabel("Relative importance (%)")
    ax.set_xlim(0, max(values) * 1.25)
    ax.grid(axis="y", visible=False)
    ax.set_title("Conjoint attribute importance", loc="left", fontsize=13, color="#0b0b0b")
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
    full_panel = pd.concat([payer_panel, cashpay_panel], ignore_index=True)

    # ---- Method 1: Gabor-Granger (cash-pay panel — a consumer-facing method) ----
    gg_df, gg_revenue_max_price = run_gabor_granger(cashpay_panel)
    plot_gabor_granger(gg_df, gg_revenue_max_price)

    # ---- Method 2: Van Westendorp (cash-pay panel) ----
    vw = run_van_westendorp(cashpay_panel, rng)
    plot_van_westendorp(vw)

    # ---- Method 3: Conjoint / discrete choice (full panel, payer + cash-pay) ----
    X, chosen_idx, n_alts = simulate_conjoint_choices(full_panel, rng)
    beta_hat = fit_conditional_logit(X, chosen_idx, n_alts)
    beta_dict = dict(zip(FEATURE_NAMES, beta_hat.tolist()))

    true_payer_price = p.CONJOINT_TRUE_UTIL_PRICE_PER_100USD * p.CONJOINT_PRICE_SENSITIVITY_MULT_PAYER
    true_cashpay_price = p.CONJOINT_TRUE_UTIL_PRICE_PER_100USD * p.CONJOINT_PRICE_SENSITIVITY_MULT_CASHPAY
    recovery_check = {
        "price_per_100__payer": {"true": true_payer_price, "estimated": beta_dict["price_per_100"]},
        "price_per_100__cashpay": {
            "true": true_cashpay_price,
            "estimated": beta_dict["price_per_100"] + beta_dict["price_per_100_x_cashpay"],
        },
        "efficacy": {"true": p.CONJOINT_TRUE_UTIL_EFFICACY_PER_PCT, "estimated": beta_dict["efficacy"]},
        "is_daily_oral": {"true": p.CONJOINT_TRUE_UTIL_DAILY_ORAL, "estimated": beta_dict["is_daily_oral"]},
        "is_improved_tolerability": {
            "true": p.CONJOINT_TRUE_UTIL_IMPROVED_TOLERABILITY,
            "estimated": beta_dict["is_improved_tolerability"],
        },
        "is_non_preferred_pa": {
            "true": p.CONJOINT_TRUE_UTIL_NON_PREFERRED_PA,
            "estimated": beta_dict["is_non_preferred_pa"],
        },
        "is_cash_pay_only": {"true": p.CONJOINT_TRUE_UTIL_CASH_PAY_ONLY, "estimated": beta_dict["is_cash_pay_only"]},
    }

    importance = compute_attribute_importance(beta_dict)
    plot_attribute_importance(importance)

    wtp_per_pp_efficacy_payer = beta_dict["efficacy"] * 0.01 / abs(beta_dict["price_per_100"]) * 100
    cashpay_price_coef = beta_dict["price_per_100"] + beta_dict["price_per_100_x_cashpay"]
    wtp_per_pp_efficacy_cashpay = beta_dict["efficacy"] * 0.01 / abs(cashpay_price_coef) * 100

    share_df = simulate_share_of_preference(beta_dict, full_panel)
    conjoint_revenue_max_price = float(
        share_df.loc[share_df["expected_revenue_index"].idxmax(), "price"]
    )
    plot_share_of_preference(share_df, conjoint_revenue_max_price)

    # ---- Reconciliation across the three methods ----
    reconciliation = {
        "gabor_granger_revenue_max_price": gg_revenue_max_price,
        "van_westendorp_acceptable_range": vw["acceptable_range"],
        "van_westendorp_opp": vw["opp"],
        "van_westendorp_ipp": vw["ipp"],
        "conjoint_revenue_max_price": conjoint_revenue_max_price,
    }

    results = {
        "random_seed": p.RANDOM_SEED,
        "panel_sizes": {"payer": int(p.N_RESPONDENTS_PAYER), "cash_pay": int(p.N_RESPONDENTS_CASH_PAY)},
        "gabor_granger": {
            "price_ladder": p.GABOR_GRANGER_PRICE_LADDER,
            "demand_curve": gg_df.to_dict(orient="records"),
            "revenue_max_price": gg_revenue_max_price,
        },
        "van_westendorp": {
            "pmc": vw["pmc"],
            "ipp": vw["ipp"],
            "pme": vw["pme"],
            "opp": vw["opp"],
            "acceptable_range": vw["acceptable_range"],
        },
        "conjoint": {
            "estimated_part_worths": beta_dict,
            "true_vs_estimated_recovery_check": recovery_check,
            "attribute_importance_pct": importance,
            "wtp_per_percentage_point_efficacy_usd": {
                "payer": wtp_per_pp_efficacy_payer,
                "cash_pay": wtp_per_pp_efficacy_cashpay,
            },
            "price_share_response_curve": share_df.to_dict(orient="records"),
            "revenue_max_price": conjoint_revenue_max_price,
        },
        "reconciliation": reconciliation,
    }

    with open(OUTPUTS / "part1_wtp_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print("Part 1 — WTP research complete.")
    print(f"  Gabor-Granger revenue-max price:   ${gg_revenue_max_price:,.0f}")
    print(f"  Van Westendorp acceptable range:   ${vw['pmc']:,.0f} - ${vw['pme']:,.0f}  (OPP ${vw['opp']:,.0f})")
    print(f"  Conjoint revenue-max price:        ${conjoint_revenue_max_price:,.0f}")
    print(f"  Attribute importance:              {importance}")
    print(f"  WTP per 1pp weight loss (payer):   ${wtp_per_pp_efficacy_payer:,.2f}/mo")
    print(f"  WTP per 1pp weight loss (cashpay): ${wtp_per_pp_efficacy_cashpay:,.2f}/mo")
    print(f"  Wrote: {OUTPUTS / 'part1_wtp_results.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
