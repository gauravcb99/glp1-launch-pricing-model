"""
Part 3 — gross-to-net revenue waterfall for the hypothetical next-generation
GLP-1 obesity therapeutic.

Takes Part 2's monthly on-therapy patient counts, broken out by channel
(covered vs cash-pay) and payer type (commercial/Medicaid/Medicare), and
turns them into revenue: gross sales at WAC, then every deduction layer
down to net revenue, computed month by month across the 36-month horizon.

The Medicaid Unit Rebate Amount and the 340B ceiling price are computed
from the actual statutory formulas (42 CFR 447.509, 42 CFR 447.505, 42 CFR
Part 10 Subpart B) rather than asserted as a flat discount — see
tests/test_statutory.py for hand-worked verification of that arithmetic.

This is a deterministic financial calculation, not a simulation — running
it twice on the same Part 2 output produces identical output.

Run standalone: `python src/gtn_waterfall.py` from the project root
(requires outputs/part2_access_results.json to already exist).
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import parameters as p  # noqa: E402
from src.style import apply_style, CATEGORICAL, INK_SECONDARY, INK_MUTED  # noqa: E402

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)


# ===========================================================================
# Statutory Medicaid rebate arithmetic (also unit-tested independently)
# ===========================================================================

def compute_amp(wac: float) -> float:
    return wac * p.AMP_TO_WAC_RATIO


def compute_best_price(wac: float) -> float:
    return wac * (1 - p.BEST_PRICE_DISCOUNT_PCT_OF_WAC)


def compute_basic_rebate(amp: float, best_price: float) -> float:
    """URA basic-rebate component: max(AMP x 23.1%, AMP - Best Price). 42 CFR 447.509."""
    return max(amp * p.MEDICAID_BASIC_REBATE_PCT, amp - best_price)


def compute_cpi_penalty(amp_current: float, amp_baseline: float, years_elapsed: float, cpi_annual_growth: float) -> float:
    """
    Additional inflation-driven rebate: if current AMP exceeds the launch-
    quarter baseline AMP grown forward at CPI-U, the excess is owed as an
    additional per-unit rebate. 42 CFR 447.509.
    """
    cpi_adjusted_baseline = amp_baseline * (1 + cpi_annual_growth) ** years_elapsed
    return max(0.0, amp_current - cpi_adjusted_baseline)


def compute_ura(amp: float, best_price: float, amp_baseline: float, years_elapsed: float, cpi_annual_growth: float) -> float:
    basic = compute_basic_rebate(amp, best_price)
    cpi_penalty = compute_cpi_penalty(amp, amp_baseline, years_elapsed, cpi_annual_growth)
    return basic + cpi_penalty


def compute_340b_ceiling_price(amp: float, ura: float) -> float:
    """340B ceiling price = AMP - URA. 42 U.S.C. 256b; 42 CFR 10.10."""
    return amp - ura


# ===========================================================================
# Monthly waterfall
# ===========================================================================

def load_part2_joint_mix() -> pd.DataFrame:
    path = OUTPUTS / "part2_access_results.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found — run src/access_model.py first.")
    with open(path) as f:
        part2 = json.load(f)
    return pd.DataFrame(part2["monthly_on_therapy_joint_mix"])


def blended_monthly_copay_cost_per_commercial_patient() -> float:
    accum_share = p.ACCUMULATOR_MAXIMIZER_PATIENT_PREVALENCE
    util = (
        accum_share * p.COPAY_CARD_ANNUAL_CAP_UTILIZATION_ACCUMULATOR_MAXIMIZER
        + (1 - accum_share) * p.COPAY_CARD_ANNUAL_CAP_UTILIZATION_STANDARD_PLAN
    )
    return (p.COPAY_CARD_MAX_ANNUAL_BENEFIT * util) / 12.0


def compute_monthly_waterfall(joint_mix: pd.DataFrame) -> pd.DataFrame:
    rows = []
    amp_baseline = compute_amp(p.LAUNCH_WAC_MONTHLY)  # launch-quarter baseline, fixed
    monthly_copay_cost = blended_monthly_copay_cost_per_commercial_patient()

    for _, r in joint_mix.iterrows():
        month = int(r["month"])
        years_elapsed = (month - 1) // 12
        wac = p.LAUNCH_WAC_MONTHLY * (1 + p.ANNUAL_WAC_INCREASE_ASSUMPTION) ** years_elapsed
        # Cash price grows from its OWN anchor (LAUNCH_CASH_PAY_MONTHLY), not
        # from the WAC value above — WAC and the cash-pay price are two
        # independently-set numbers (Fix 1), so overriding LAUNCH_WAC_MONTHLY
        # for a price-optimization sweep must not silently drag the cash
        # price along with it. Same assumed annual growth trend applies to
        # both since no separately-sourced cash-price growth rate exists.
        cash_price = p.LAUNCH_CASH_PAY_MONTHLY * (1 + p.ANNUAL_WAC_INCREASE_ASSUMPTION) ** years_elapsed

        amp = compute_amp(wac)
        best_price = compute_best_price(wac)
        # years_elapsed used for CPI compounding uses fractional years for smoothness within a year
        years_elapsed_fractional = (month - 1) / 12.0
        ura = compute_ura(amp, best_price, amp_baseline, years_elapsed_fractional, p.CPI_U_ANNUAL_GROWTH_ASSUMPTION)
        ceiling_340b = compute_340b_ceiling_price(amp, ura)

        n_commercial = int(r["commercial_covered"])
        n_medicaid = int(r["medicaid_covered"])
        n_medicare = int(r["medicare_covered"])
        n_cash = int(r["cash_pay"])

        n_340b = min(n_commercial, round(p.SHARE_OF_VOLUME_340B * (n_commercial + n_medicaid + n_medicare)))
        n_commercial_non340b = n_commercial - n_340b

        gross_commercial_non340b = n_commercial_non340b * wac
        gross_340b = n_340b * wac
        gross_medicaid = n_medicaid * wac
        gross_medicare = n_medicare * wac
        gross_cash_pay = n_cash * cash_price
        gross_total = gross_commercial_non340b + gross_340b + gross_medicaid + gross_medicare + gross_cash_pay

        distribution_fee = p.DISTRIBUTION_FEE_PCT_OF_WAC * gross_total
        commercial_rebate = n_commercial_non340b * wac * p.COMMERCIAL_REBATE_PCT_OF_WAC
        copay_assistance = n_commercial_non340b * monthly_copay_cost
        medicaid_rebate = n_medicaid * ura
        discount_340b = n_340b * (wac - ceiling_340b)

        if p.IRA_SCENARIO:
            phase_blend = (
                p.PART_D_SHARE_OF_SPEND_IN_CATASTROPHIC_PHASE * p.IRA_PART_D_CATASTROPHIC_PHASE_DISCOUNT_PCT
                + (1 - p.PART_D_SHARE_OF_SPEND_IN_CATASTROPHIC_PHASE) * p.IRA_PART_D_INITIAL_PHASE_DISCOUNT_PCT
            )
            medicare_part_d_discount = n_medicare * wac * phase_blend
            medicare_inflation_rebate = n_medicare * compute_cpi_penalty(amp, amp_baseline, years_elapsed_fractional, p.CPI_U_ANNUAL_GROWTH_ASSUMPTION)
        else:
            medicare_part_d_discount = (
                n_medicare * wac * p.LEGACY_PART_D_COVERAGE_GAP_DISCOUNT_PCT * p.PART_D_SHARE_OF_SPEND_IN_CATASTROPHIC_PHASE
            )
            medicare_inflation_rebate = 0.0

        returns_chargebacks = p.RETURNS_CHARGEBACKS_OTHER_PCT_OF_WAC * gross_total

        net_revenue = gross_total - (
            distribution_fee
            + commercial_rebate
            + copay_assistance
            + medicaid_rebate
            + discount_340b
            + medicare_part_d_discount
            + medicare_inflation_rebate
            + returns_chargebacks
        )

        total_units = n_commercial + n_medicaid + n_medicare + n_cash

        # Insurance-channel-only figures (excludes cash-pay entirely) — the
        # apples-to-apples comparison against the Part 1 SSR Health
        # benchmark, and the basis for isolating the rebate gap from the
        # channel-mix gap in plot_net_price_per_patient_month.
        insured_units = n_commercial_non340b + n_340b + n_medicaid + n_medicare
        insured_gross = insured_units * wac
        shared_fee_share = (insured_gross / gross_total) if gross_total > 0 else 0.0
        insured_deductions = (
            distribution_fee * shared_fee_share
            + commercial_rebate
            + copay_assistance
            + medicaid_rebate
            + discount_340b
            + medicare_part_d_discount
            + medicare_inflation_rebate
            + returns_chargebacks * shared_fee_share
        )
        insured_net = insured_gross - insured_deductions

        rows.append(
            {
                "month": month,
                "wac": wac,
                "cash_price": cash_price,
                "amp": amp,
                "best_price": best_price,
                "ura": ura,
                "ceiling_price_340b": ceiling_340b,
                "n_commercial_non340b": n_commercial_non340b,
                "n_340b": n_340b,
                "n_medicaid": n_medicaid,
                "n_medicare": n_medicare,
                "n_cash_pay": n_cash,
                "total_units": total_units,
                "gross_sales": gross_total,
                "distribution_fee": distribution_fee,
                "commercial_rebate": commercial_rebate,
                "copay_assistance": copay_assistance,
                "medicaid_rebate": medicaid_rebate,
                "discount_340b": discount_340b,
                "medicare_part_d_discount": medicare_part_d_discount,
                "medicare_inflation_rebate": medicare_inflation_rebate,
                "returns_chargebacks_other": returns_chargebacks,
                "net_revenue": net_revenue,
                "net_price_per_patient_month": (net_revenue / total_units) if total_units > 0 else None,
                "insured_units": insured_units,
                "insured_net_revenue": insured_net,
                "insured_net_price_per_patient_month": (insured_net / insured_units) if insured_units > 0 else None,
            }
        )
    return pd.DataFrame(rows)


def aggregate_by_year(monthly: pd.DataFrame) -> pd.DataFrame:
    monthly = monthly.copy()
    monthly["year"] = ((monthly["month"] - 1) // 12) + 1
    money_cols = [
        "gross_sales", "distribution_fee", "commercial_rebate", "copay_assistance",
        "medicaid_rebate", "discount_340b", "medicare_part_d_discount",
        "medicare_inflation_rebate", "returns_chargebacks_other", "net_revenue",
    ]
    agg = monthly.groupby("year")[money_cols + ["total_units"]].sum()
    agg["net_to_gross_ratio"] = agg["net_revenue"] / agg["gross_sales"]
    agg["net_price_per_patient_month"] = agg["net_revenue"] / agg["total_units"]
    return agg.reset_index()


# ===========================================================================
# Figures
# ===========================================================================

def plot_waterfall_chart(yearly: pd.DataFrame):
    apply_style()
    totals = yearly[
        ["gross_sales", "distribution_fee", "commercial_rebate", "copay_assistance",
         "medicaid_rebate", "discount_340b", "medicare_part_d_discount",
         "medicare_inflation_rebate", "returns_chargebacks_other", "net_revenue"]
    ].sum()

    labels = [
        "Gross sales\n(WAC)", "Distribution\nfee", "Commercial\nrebate", "Copay\nassistance",
        "Medicaid\nrebate", "340B\ndiscount", "Medicare\nPart D", "Medicare\ninflation rebate",
        "Returns /\nchargebacks", "Net\nrevenue",
    ]
    gross = totals["gross_sales"]
    deductions = [
        totals["distribution_fee"], totals["commercial_rebate"], totals["copay_assistance"],
        totals["medicaid_rebate"], totals["discount_340b"], totals["medicare_part_d_discount"],
        totals["medicare_inflation_rebate"], totals["returns_chargebacks_other"],
    ]
    net = totals["net_revenue"]

    values = [gross] + [-d for d in deductions] + [net]
    running = np.concatenate([[0], np.cumsum(values[:-1])])
    bottoms = np.minimum(running, running + np.array(values))
    heights = np.abs(values)

    colors = [CATEGORICAL[2]] + [CATEGORICAL[6]] * len(deductions) + [CATEGORICAL[0]]

    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(labels))
    ax.bar(x, heights, bottom=[0] + list(bottoms[1:-1]) + [0], color=colors, width=0.65)
    for i, (xi, h, b) in enumerate(zip(x, heights, [0] + list(bottoms[1:-1]) + [0])):
        label_y = b + h + (gross * 0.015)
        ax.text(xi, label_y, f"${h/1e6:,.1f}M", ha="center", fontsize=8.5, color=INK_SECONDARY)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v/1e6:,.0f}M"))
    ax.set_ylabel("Cumulative 3-year revenue")
    ax.set_title("Gross-to-net waterfall, cumulative 3-year (36-month) total", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "gtn_waterfall.png")
    plt.close(fig)


def plot_net_price_per_patient_month(monthly: pd.DataFrame):
    """
    Three lines, deliberately separating two different gaps that are easy
    to conflate: WAC -> insurance-channel net price is the REBATE gap
    (statutory + negotiated discounts on insured volume); insurance-channel
    net -> blended net is the CHANNEL-MIX gap (dilution from cash-pay
    volume sold at a structurally different, much lower price, not a
    rebate at all). Collapsing these into one line would make it impossible
    to tell how much of the gap is a pricing/contracting decision (rebates)
    versus a structural consequence of the access model's channel mix.
    """
    apply_style()
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    ax.plot(monthly["month"], monthly["wac"], color=INK_MUTED, linewidth=1.5, linestyle="--", label="WAC (list price)")
    ax.plot(monthly["month"], monthly["insured_net_price_per_patient_month"], color=CATEGORICAL[3], linewidth=2, label="Insurance-channel net price (rebate gap only)")
    ax.plot(monthly["month"], monthly["net_price_per_patient_month"], color=CATEGORICAL[0], linewidth=2.2, label="Blended net price, all channels (rebate + channel-mix gap)")
    ax.set_xlabel("Month since launch")
    ax.set_ylabel("$ per patient-month")
    ax.legend(loc="upper right", fontsize=8.5)
    ax.set_title("The price you set vs. the price you realize", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "net_price_per_patient_month.png")
    plt.close(fig)


# ===========================================================================
# Main
# ===========================================================================

def main():
    joint_mix = load_part2_joint_mix()
    monthly = compute_monthly_waterfall(joint_mix)
    yearly = aggregate_by_year(monthly)

    plot_waterfall_chart(yearly)
    plot_net_price_per_patient_month(monthly)

    overall_gross = monthly["gross_sales"].sum()
    overall_net = monthly["net_revenue"].sum()
    overall_ntg = overall_net / overall_gross

    # Validation check: insurance-channel-only (excl. cash-pay) net price per
    # patient-month, to compare against the Part 1 SSR Health benchmark
    # (~$708/month) — see COMMERCIAL_REBATE_PCT_OF_WAC comment for why this
    # is the correct comparison, not the cash-pay-blended total.
    insured_net_per_patient_month = monthly["insured_net_revenue"].sum() / monthly["insured_units"].sum()

    negotiation_eligible_year = p.IRA_NEGOTIATION_ELIGIBILITY_YEARS_POST_APPROVAL

    results = {
        "launch_wac_monthly": p.LAUNCH_WAC_MONTHLY,
        "launch_cash_pay_monthly": p.LAUNCH_CASH_PAY_MONTHLY,
        "ira_scenario": p.IRA_SCENARIO,
        "monthly_waterfall": monthly.to_dict(orient="records"),
        "yearly_waterfall": yearly.to_dict(orient="records"),
        "overall_net_to_gross_ratio": overall_ntg,
        "overall_gross_sales_36mo": overall_gross,
        "overall_net_revenue_36mo": overall_net,
        "insurance_channel_only_net_price_per_patient_month": insured_net_per_patient_month,
        "ssr_health_commercial_net_price_benchmark_monthly": p.NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025,
        "ira_negotiation_eligible_year_post_approval": negotiation_eligible_year,
        "ira_negotiation_within_model_horizon": negotiation_eligible_year <= 3,
    }

    with open(OUTPUTS / "part3_gtn_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print("Part 3 — gross-to-net waterfall complete.")
    print(f"  Launch WAC: ${p.LAUNCH_WAC_MONTHLY:,.2f}/mo | Launch cash-pay: ${p.LAUNCH_CASH_PAY_MONTHLY:,.2f}/mo")
    print(f"  36-month gross sales: ${overall_gross:,.0f}")
    print(f"  36-month net revenue: ${overall_net:,.0f}")
    print(f"  Overall net-to-gross ratio (all channels incl. cash-pay): {overall_ntg:.1%}")
    print(f"  Insurance-channel-only net price/patient-month: ${insured_net_per_patient_month:,.2f}")
    print(f"  (SSR Health commercial benchmark for comparison: ${p.NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025:,.2f})")
    for _, row in yearly.iterrows():
        print(f"  Year {int(row['year'])}: gross ${row['gross_sales']:,.0f}, net ${row['net_revenue']:,.0f}, NTG {row['net_to_gross_ratio']:.1%}, net $/patient-mo ${row['net_price_per_patient_month']:,.2f}")
    print(f"  IRA negotiation eligibility: year {negotiation_eligible_year} post-approval (outside this model's 3-year horizon: {negotiation_eligible_year > 3})")
    print(f"  Wrote: {OUTPUTS / 'part3_gtn_results.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
