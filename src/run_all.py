"""
Single entry point: runs the full pipeline end to end and writes the
consolidated outputs/results.json and outputs/RESULTS.md.

    Part 1 (wtp_research.py)   -> outputs/part1_wtp_results.json
    Part 2 (access_model.py)   -> outputs/part2_access_results.json
    Part 3 (gtn_waterfall.py)  -> outputs/part3_gtn_results.json
    Part 4 (monte_carlo.py)    -> outputs/part4_montecarlo_results.json
    consolidation (this file)  -> outputs/results.json, outputs/RESULTS.md

Every number in outputs/RESULTS.md is read back from the four part-level
JSON files those scripts wrote — nothing here is hand-transcribed.

Run: `python src/run_all.py` from the project root. Takes several minutes,
dominated by Part 4's 2,500-iteration Monte Carlo.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import parameters as p  # noqa: E402

OUTPUTS = ROOT / "outputs"


def run_pipeline():
    print("=" * 70)
    print("PART 1 — WTP research")
    print("=" * 70)
    from src import wtp_research
    wtp_research.main()

    print("\n" + "=" * 70)
    print("PART 2 — Longitudinal access and uptake model")
    print("=" * 70)
    from src import access_model
    access_model.main()

    print("\n" + "=" * 70)
    print("PART 3 — Gross-to-net waterfall")
    print("=" * 70)
    from src import gtn_waterfall
    gtn_waterfall.main()

    print("\n" + "=" * 70)
    print("PART 4 — Monte Carlo and sensitivity analysis")
    print("=" * 70)
    from src import monte_carlo
    monte_carlo.main()


def load(name):
    with open(OUTPUTS / name) as f:
        return json.load(f)


def assemble_results_json():
    part1 = load("part1_wtp_results.json")
    part2 = load("part2_access_results.json")
    part3 = load("part3_gtn_results.json")
    part4 = load("part4_montecarlo_results.json")

    results = {
        "project": "Hypothetical next-generation GLP-1 obesity therapeutic — launch pricing case",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "master_random_seed": p.RANDOM_SEED,
        "note": (
            "Every field below is read back from outputs/part{1..4}_*.json, "
            "which are themselves written directly by src/wtp_research.py, "
            "src/access_model.py, src/gtn_waterfall.py, and src/monte_carlo.py. "
            "Nothing in this file or in RESULTS.md is hand-transcribed."
        ),
        "part1_wtp_research": {
            "source_file": "outputs/part1_wtp_results.json",
            "random_seed": part1["random_seed"],
            "panel_sizes": part1["panel_sizes"],
            "gabor_granger_revenue_max_price": part1["gabor_granger"]["revenue_max_price"],
            "van_westendorp": {
                "pmc": part1["van_westendorp"]["pmc"],
                "opp": part1["van_westendorp"]["opp"],
                "ipp": part1["van_westendorp"]["ipp"],
                "pme": part1["van_westendorp"]["pme"],
                "acceptable_range": part1["van_westendorp"]["acceptable_range"],
            },
            "conjoint": {
                "revenue_max_price": part1["conjoint"]["revenue_max_price"],
                "attribute_importance_pct": part1["conjoint"]["attribute_importance_pct"],
                "wtp_per_percentage_point_efficacy_usd": part1["conjoint"]["wtp_per_percentage_point_efficacy_usd"],
            },
            "selected_launch_price_monthly": p.LAUNCH_WAC_MONTHLY,
            "selected_launch_price_rationale": (
                "Conjoint revenue-max price selected over Gabor-Granger and "
                "Van Westendorp because it is the only Part 1 method that "
                "includes payer decision-makers and frames the choice "
                "competitively against real incumbent WAC, rather than "
                "testing the cash-pay channel in isolation."
            ),
        },
        "part2_access_model": {
            "source_file": "outputs/part2_access_results.json",
            "random_seed": part2["random_seed"],
            "n_eligible_cohort": part2["n_eligible_cohort"],
            "pa_funnel": part2["pa_funnel"],
            "cumulative_discontinuation_by_horizon": part2["cumulative_discontinuation_by_horizon"],
            "peak_discontinuation_tenure_month": part2["peak_discontinuation_tenure_month"],
            "titration_window_months": p.TITRATION_MONTHS_TO_MAINTENANCE,
        },
        "part3_gtn_waterfall": {
            "source_file": "outputs/part3_gtn_results.json",
            "launch_wac_monthly": part3["launch_wac_monthly"],
            "launch_cash_pay_monthly": part3["launch_cash_pay_monthly"],
            "ira_scenario_applied": part3["ira_scenario"],
            "overall_net_to_gross_ratio_36mo": part3["overall_net_to_gross_ratio"],
            "overall_gross_sales_36mo": part3["overall_gross_sales_36mo"],
            "overall_net_revenue_36mo": part3["overall_net_revenue_36mo"],
            "insurance_channel_only_net_price_per_patient_month": part3["insurance_channel_only_net_price_per_patient_month"],
            "ssr_health_commercial_net_price_benchmark_monthly": part3["ssr_health_commercial_net_price_benchmark_monthly"],
            "yearly_waterfall": part3["yearly_waterfall"],
            "ira_negotiation_eligible_year_post_approval": part3["ira_negotiation_eligible_year_post_approval"],
            "ira_negotiation_within_model_horizon": part3["ira_negotiation_within_model_horizon"],
        },
        "part4_monte_carlo": {
            "source_file": "outputs/part4_montecarlo_results.json",
            "n_iterations": part4["n_iterations"],
            "random_seed": part4["random_seed"],
            "net_revenue_distribution_36mo": part4["net_revenue_distribution"],
            "base_case_net_revenue_36mo": part4["base_case_net_revenue_36mo"],
            "probability_below_base_case": part4["probability_below_base_case"],
            "tornado_ranking": part4["tornado_ranking"],
            "tornado_r_squared": part4["tornado_r_squared"],
            "scenario_comparison": part4["scenario_comparison"],
        },
        "cross_part_synthesis": {
            "description": "The price-you-set-vs-price-you-realize chain, each figure traceable to its source part.",
            "wac_list_price_monthly": part3["launch_wac_monthly"],
            "insurance_channel_net_price_monthly": part3["insurance_channel_only_net_price_per_patient_month"],
            # The canonical "blended net price" figure: total 36-month net
            # revenue divided by total patient-months across the full
            # 36-month window (all channels, properly volume-weighted) — NOT
            # a single month's snapshot and NOT a single year's average, both
            # of which were reported ambiguously as "blended" in earlier,
            # less careful summaries of this project. Use THIS number.
            "blended_net_price_monthly_36mo_average": (
                part3["overall_net_revenue_36mo"] / sum(m["total_units"] for m in part3["monthly_waterfall"])
            ),
            # Kept separately, clearly labeled, because it's useful for
            # showing the upward trend over time (WAC step-ups, growing
            # covered-channel share) — but it is a MONTH-36 SNAPSHOT, not an
            # average, and should never be quoted as "the" blended price.
            "blended_net_price_monthly_month36_snapshot": part3["monthly_waterfall"][-1]["net_price_per_patient_month"],
            "net_revenue_36mo_point_estimate": part3["overall_net_revenue_36mo"],
            "net_revenue_36mo_monte_carlo_p10_p50_p90": [
                part4["net_revenue_distribution"]["p10"],
                part4["net_revenue_distribution"]["p50_median"],
                part4["net_revenue_distribution"]["p90"],
            ],
            "point_estimate_probability_of_being_beaten": part4["probability_below_base_case"],
            "top_variance_driver": part4["tornado_ranking"][0]["label"],
            "top_variance_driver_share_pct": part4["tornado_ranking"][0]["variance_share_pct"],
        },
    }
    with open(OUTPUTS / "results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)
    return results


def fmt_money(x, millions=False):
    if millions:
        return f"${x/1e6:,.1f}M"
    return f"${x:,.2f}"


def write_results_md(r):
    part1 = r["part1_wtp_research"]
    part2 = r["part2_access_model"]
    part3 = r["part3_gtn_waterfall"]
    part4 = r["part4_monte_carlo"]
    xp = r["cross_part_synthesis"]

    lines = []
    lines.append("# Results — hypothetical next-generation GLP-1 obesity therapeutic launch pricing case")
    lines.append("")
    lines.append(f"Generated {r['generated_at_utc']} | master random seed `{r['master_random_seed']}`")
    lines.append("")
    lines.append("Every figure below is machine-written from `outputs/part{1..4}_*.json` — see `outputs/results.json` for the full machine-readable version this file is rendered from.")
    lines.append("")

    lines.append("## Part 1 — Willingness-to-pay research")
    lines.append("")
    lines.append("| Method | Recommendation |")
    lines.append("|---|---|")
    lines.append(f"| Gabor-Granger | Revenue-max price {fmt_money(part1['gabor_granger_revenue_max_price'])}/mo (cash-pay panel; upper-bound caveat applies) |")
    lines.append(f"| Van Westendorp | Acceptable range {fmt_money(part1['van_westendorp']['pmc'])}-{fmt_money(part1['van_westendorp']['pme'])}, OPP {fmt_money(part1['van_westendorp']['opp'])} |")
    lines.append(f"| Conjoint / share-of-preference | Revenue-max price {fmt_money(part1['conjoint']['revenue_max_price'])}/mo |")
    lines.append("")
    lines.append(f"**Selected launch price: {fmt_money(part1['selected_launch_price_monthly'])}/month WAC.** {part1['selected_launch_price_rationale']}")
    lines.append("")
    lines.append("Conjoint attribute importance: " + ", ".join(f"{k} {v}%" for k, v in part1["conjoint"]["attribute_importance_pct"].items()))
    lines.append("")

    lines.append("## Part 2 — Longitudinal access and uptake model")
    lines.append("")
    lines.append(f"Simulated eligible cohort: {part2['n_eligible_cohort']:,}. PA submitted: {part2['pa_funnel']['pa_submitted']:,}. Ever reached therapy: {part2['pa_funnel']['ever_reached_therapy']:,}. Ever abandoned: {part2['pa_funnel']['ever_abandoned']:,}.")
    lines.append("")
    # A sample below this size is flagged rather than presented with the same
    # visual confidence as the 12/24-month rows — same principle as the
    # persistence curve's truncation, applied here as a caveat instead since
    # this is a table row, not a chart tail, that can't simply be cut off.
    MIN_SAMPLE_FOR_CONFIDENT_DISPLAY = 100
    lines.append("| Horizon | Cumulative discontinuation |")
    lines.append("|---|---|")
    for horizon_key, d in part2["cumulative_discontinuation_by_horizon"].items():
        rate = d["cumulative_discontinuation_rate"]
        n = d["n_eligible_for_this_horizon"]
        rate_str = f"{rate:.1%}" if rate is not None else "n/a"
        caveat = " **(low sample -- indicative only)**" if n < MIN_SAMPLE_FOR_CONFIDENT_DISPLAY else ""
        lines.append(f"| {horizon_key.replace('_', ' ')} | {rate_str} (n={n:,}){caveat} |")
    lines.append("")
    lines.append(
        "(The longest horizon shown is the model length minus 1 month -- the "
        "maximum tenure anyone can be observed for in a fixed-length simulation "
        "-- and its sample is necessarily small, since only the earliest "
        "starters survive that long inside the cohort's tracking window; treat "
        "it as directional, not a headline figure.)"
    )
    lines.append("")
    lines.append(f"**Titration-phase discontinuation peaks at month {part2['peak_discontinuation_tenure_month']}** of therapy (titration window: {part2['titration_window_months']} months) — this emerged from the hazard structure; no month was targeted in advance.")
    lines.append("")

    lines.append("## Part 3 — Gross-to-net waterfall")
    lines.append("")
    lines.append(f"Launch WAC: {fmt_money(part3['launch_wac_monthly'])}/mo. Launch cash-pay price: {fmt_money(part3['launch_cash_pay_monthly'])}/mo. IRA scenario applied: {part3['ira_scenario_applied']}.")
    lines.append("")
    lines.append("| Year | Gross sales | Net revenue | Net-to-gross | Net $/patient-month |")
    lines.append("|---|---|---|---|---|")
    for y in part3["yearly_waterfall"]:
        lines.append(f"| {int(y['year'])} | {fmt_money(y['gross_sales'])} | {fmt_money(y['net_revenue'])} | {y['net_to_gross_ratio']:.1%} | {fmt_money(y['net_price_per_patient_month'])} |")
    lines.append("")
    lines.append(f"36-month total: gross {fmt_money(part3['overall_gross_sales_36mo'])}, net {fmt_money(part3['overall_net_revenue_36mo'])}, overall net-to-gross {part3['overall_net_to_gross_ratio_36mo']:.1%}.")
    lines.append("")
    lines.append(f"**Insurance-channel-only net price: {fmt_money(part3['insurance_channel_only_net_price_per_patient_month'])}/patient-month**, vs. the Part 1 SSR Health commercial benchmark of {fmt_money(part3['ssr_health_commercial_net_price_benchmark_monthly'])}/month (a validation check, not a forced match).")
    lines.append("")
    lines.append(f"Medicare price-negotiation eligibility: year {part3['ira_negotiation_eligible_year_post_approval']} post-approval — outside this model's 3-year horizon, so no negotiated price is applied (informational only).")
    lines.append("")

    lines.append("## Part 4 — Monte Carlo and sensitivity analysis")
    lines.append("")
    dist = part4["net_revenue_distribution_36mo"]
    lines.append(f"{part4['n_iterations']:,} iterations. 36-month net revenue distribution: mean {fmt_money(dist['mean'], True)}, P10 {fmt_money(dist['p10'], True)}, P50 {fmt_money(dist['p50_median'], True)}, P90 {fmt_money(dist['p90'], True)}.")
    lines.append("")
    lines.append(f"**Base case ({fmt_money(part4['base_case_net_revenue_36mo'], True)}) is beaten (i.e., actual net revenue falls below it) in {part4['probability_below_base_case']:.1%} of Monte Carlo draws** — the deterministic Part 3 point estimate is more optimistic than the model's own median.")
    lines.append("")
    lines.append("### Tornado — contribution to variance in net revenue")
    lines.append("")
    lines.append("| Driver | Share of variance | Net revenue swing (P10-P90) |")
    lines.append("|---|---|---|")
    for row in part4["tornado_ranking"]:
        lines.append(f"| {row['driver']} | {row['variance_share_pct']:.1f}% | {fmt_money(row['net_revenue_swing_p10_p90'], True)} |")
    lines.append("")
    lines.append(f"(R² of the six-driver variance decomposition: {part4['tornado_r_squared']:.2f})")
    lines.append("")
    lines.append("### Scenario comparison")
    lines.append("")
    lines.append("| Scenario | Net revenue (36mo) | Patients ever on therapy |")
    lines.append("|---|---|---|")
    for row in part4["scenario_comparison"]:
        lines.append(f"| {row['scenario'].replace('_', ' ').title()} | {fmt_money(row['net_revenue_36mo'], True)} | {row['patients_ever_on_therapy']:,} |")
    lines.append("")

    lines.append("## Cross-part synthesis — the price you set vs. the price you realize")
    lines.append("")
    lines.append(f"- List price (WAC): {fmt_money(xp['wac_list_price_monthly'])}/month")
    lines.append(f"- Insurance-channel net price (rebate gap only): {fmt_money(xp['insurance_channel_net_price_monthly'])}/month")
    lines.append(f"- **Blended net price, all channels, 36-month average (rebate + channel-mix gap): {fmt_money(xp['blended_net_price_monthly_36mo_average'])}/month — use this figure**")
    lines.append(f"- Blended net price, month-36 snapshot only (shown for trend, not for quoting as \"the\" blended price): {fmt_money(xp['blended_net_price_monthly_month36_snapshot'])}/month")
    lines.append(f"- 36-month net revenue point estimate: {fmt_money(xp['net_revenue_36mo_point_estimate'], True)}")
    p10, p50, p90 = xp["net_revenue_36mo_monte_carlo_p10_p50_p90"]
    lines.append(f"- 36-month net revenue, Monte Carlo P10/P50/P90: {fmt_money(p10, True)} / {fmt_money(p50, True)} / {fmt_money(p90, True)}")
    lines.append(f"- Probability the point estimate is beaten: {xp['point_estimate_probability_of_being_beaten']:.1%}")
    lines.append(f"- Top variance driver: **{xp['top_variance_driver']}** ({xp['top_variance_driver_share_pct']:.1f}% of variance)")
    lines.append("")

    with open(OUTPUTS / "RESULTS.md", "w") as f:
        f.write("\n".join(lines))


def main():
    run_pipeline()
    print("\n" + "=" * 70)
    print("Consolidating results.json and RESULTS.md")
    print("=" * 70)
    results = assemble_results_json()
    write_results_md(results)
    print(f"Wrote: {OUTPUTS / 'results.json'}")
    print(f"Wrote: {OUTPUTS / 'RESULTS.md'}")
    print("\nPipeline complete.")


if __name__ == "__main__":
    main()
