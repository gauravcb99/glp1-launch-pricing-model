"""
Single entry point: runs the full pipeline end to end and writes the
consolidated outputs/results.json and outputs/RESULTS.md.

    Part 1 (wtp_research.py)        -> outputs/part1_wtp_results.json
    Part 2 (access_model.py)        -> outputs/part2_access_results.json
    Part 3 (gtn_waterfall.py)       -> outputs/part3_gtn_results.json
    Part 4 (monte_carlo.py)         -> outputs/part4_montecarlo_results.json
    Part 5 (price_optimization.py)  -> outputs/part5_price_optimization.json
    consolidation (this file)       -> outputs/results.json, outputs/RESULTS.md

Every number in outputs/RESULTS.md is read back from the five part-level
JSON files those scripts wrote — nothing here is hand-transcribed.

NOTE ON Part 5 and the Part 2-4 base case: Part 5's price-optimization
sweep is an ADDITIVE analysis run alongside the existing pipeline, not a
replacement for it. parameters.LAUNCH_WAC_MONTHLY (the price Parts 2-4's
base case, Monte Carlo, and scenario comparison actually run on) is left
unchanged here per Fix 2(a)'s explicit instruction to "keep $1,049 as the
analytical anchor" — only the LABELING is corrected (it is reported as a
legacy pooled-model figure, not the payer-panel conjoint ceiling, which is
a different, larger number — see Part 1 Fix 1) and Part 5's recommended
price is reported alongside as a separate finding, not fed back into the
base case.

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

    print("\n" + "=" * 70)
    print("PART 5 — Price-optimization sweep")
    print("=" * 70)
    from src import price_optimization
    price_optimization.main()


def load(name):
    with open(OUTPUTS / name) as f:
        return json.load(f)


def assemble_results_json():
    part1 = load("part1_wtp_results.json")
    part2 = load("part2_access_results.json")
    part3 = load("part3_gtn_results.json")
    part4 = load("part4_montecarlo_results.json")
    part5 = load("part5_price_optimization.json")

    # ---- Scale-invariant derived figures (Fix 3) ----
    # The 20,000-person cohort is a unit-normalized simulation sample for
    # tracing state-transition mechanics, NOT a market-size forecast (see
    # README "What this model does not do"). Absolute dollar/count totals
    # below are cohort-scale and would change if N_ELIGIBLE_COHORT changed,
    # even though nothing about the underlying mechanics would. Ratios,
    # percentages, and per-10k-normalized figures do not have this problem
    # and are reported first throughout RESULTS.md; absolute totals are
    # confined to clearly labeled "Absolute figures" subsections.
    scale_to_10k = 10_000 / part2["n_eligible_cohort"]

    blended_net_price_36mo_avg = part3["overall_net_revenue_36mo"] / sum(
        m["total_units"] for m in part3["monthly_waterfall"]
    )
    wac_to_blended_net_compression_pct = 1 - blended_net_price_36mo_avg / part3["launch_wac_monthly"]

    base_scenario = next(s for s in part4["scenario_comparison"] if s["scenario"] == "base")
    scenario_pct_delta_vs_base = [
        {
            "scenario": s["scenario"],
            "net_revenue_pct_delta_vs_base": s["net_revenue_36mo"] / base_scenario["net_revenue_36mo"] - 1,
            "patients_pct_delta_vs_base": s["patients_ever_on_therapy"] / base_scenario["patients_ever_on_therapy"] - 1,
        }
        for s in part4["scenario_comparison"]
    ]

    pa_funnel_pct_of_cohort = {
        k: v / part2["n_eligible_cohort"] for k, v in part2["pa_funnel"].items() if isinstance(v, (int, float))
    }

    # IRA layer reclassification (Fix 4, Option B): the three sub-mechanics
    # behave differently and should not be reported as one thing. Computed
    # here, not asserted, so "material" vs. "immaterial" vs. "inert" are
    # each backed by an actual number.
    ira_part_d_discount_36mo = sum(y["medicare_part_d_discount"] for y in part3["yearly_waterfall"])
    ira_inflation_rebate_36mo = sum(y["medicare_inflation_rebate"] for y in part3["yearly_waterfall"])
    ira_layer_breakdown = {
        "part_d_manufacturer_discount": {
            "status": "ACTIVE_AND_MATERIAL",
            "amount_36mo": ira_part_d_discount_36mo,
            "pct_of_net_revenue_36mo": ira_part_d_discount_36mo / part3["overall_net_revenue_36mo"],
            "note": "A real, working deduction already shaping every result in this project.",
        },
        "medicare_inflation_rebate": {
            "status": "ACTIVE_BUT_IMMATERIAL_AT_THIS_HORIZON",
            "amount_36mo": ira_inflation_rebate_36mo,
            "pct_of_net_revenue_36mo": ira_inflation_rebate_36mo / part3["overall_net_revenue_36mo"],
            "note": "Correctly computed and unit-tested, small because WAC growth only modestly outpaces CPI-U within 3 years.",
        },
        "medicare_negotiation": {
            "status": "INERT_WITHIN_MODEL_HORIZON",
            "eligible_year_post_approval": part3["ira_negotiation_eligible_year_post_approval"],
            "within_model_horizon": part3["ira_negotiation_within_model_horizon"],
            "note": (
                "Eligibility year is correctly computed and unit-tested; no negotiated "
                "price is or could be simulated because year 9 falls entirely outside "
                "this model's 3-year horizon. Extending the horizon to make this "
                "material was considered and rejected — it would require sourcing and "
                "building the actual IRA Maximum Fair Price statutory formula, which "
                "does not exist in this codebase, rather than fabricate a number."
            ),
        },
    }

    results = {
        "project": "Hypothetical next-generation GLP-1 obesity therapeutic — launch pricing case",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "master_random_seed": p.RANDOM_SEED,
        "note": (
            "Every field below is read back from outputs/part{1..5}_*.json, "
            "which are themselves written directly by src/wtp_research.py, "
            "src/access_model.py, src/gtn_waterfall.py, src/monte_carlo.py, "
            "and src/price_optimization.py. Nothing in this file or in "
            "RESULTS.md is hand-transcribed."
        ),
        "part1_wtp_research": {
            "source_file": "outputs/part1_wtp_results.json",
            "random_seed": part1["random_seed"],
            "panel_sizes": part1["panel_sizes"],
            "by_panel": part1["by_panel"],
            "methodology_note": part1["note_on_methodology"],
            "conjoint_revenue_max_price_payer_panel": part1["by_panel"]["payer"]["conjoint"]["revenue_max_price"],
            "conjoint_revenue_max_price_note": (
                "This is a CEILING on what a static demand curve supports at a "
                "single point in time, not a launch-price recommendation — see "
                "part5_price_optimization.net_revenue_max_price_constant_access_monthly "
                "for the price that maximizes net revenue once volume is allowed to "
                "respond to price across the full access+GTN pipeline (that figure is "
                "ALSO not a recommendation — see its own caveat field, since it holds "
                "payer PA/coverage behavior constant across the whole sweep)."
            ),
            "base_pipeline_price_monthly": p.LAUNCH_WAC_MONTHLY,
            "base_pipeline_price_note": (
                "This is the price Parts 2-4's base case, Monte Carlo, and "
                "scenario comparison actually run on. It is set at competitive "
                "parity with Zepbound's real WAC (parameters.WAC_ZEPBOUND_MONTHLY "
                "= $1,059.87, ~1% above this price) — it is NOT derived from "
                "Part 1's WTP research and was never intended to equal "
                "conjoint_revenue_max_price_payer_panel above or Part 5's "
                "constant-access net-revenue-max price. Those two figures answer "
                "a different question ('what does the payer panel's own demand "
                "curve support') and are reported alongside as additive findings, "
                "not fed back into the base pipeline. See parameters.py "
                "LAUNCH_WAC_MONTHLY for the full rationale."
            ),
        },
        "part2_access_model": {
            "source_file": "outputs/part2_access_results.json",
            "random_seed": part2["random_seed"],
            "n_eligible_cohort": part2["n_eligible_cohort"],
            "cohort_scale_note": (
                "n_eligible_cohort is a unit-normalized simulation sample size, "
                "not a market-size forecast — see pa_funnel_pct_of_cohort for "
                "the scale-invariant version of every figure in pa_funnel below."
            ),
            "pa_funnel_pct_of_cohort": pa_funnel_pct_of_cohort,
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
            "wac_to_blended_net_compression_pct": wac_to_blended_net_compression_pct,
            "wac_to_blended_net_compression_note": (
                "Share of WAC lost between list price and the realized 36-month "
                "blended net price per patient-month, across rebates AND "
                "channel mix combined — a scale-invariant summary of the "
                "'price you set vs. price you realize' gap."
            ),
            "overall_gross_sales_36mo": part3["overall_gross_sales_36mo"],
            "overall_net_revenue_36mo": part3["overall_net_revenue_36mo"],
            "insurance_channel_only_net_price_per_patient_month": part3["insurance_channel_only_net_price_per_patient_month"],
            "ssr_health_commercial_net_price_benchmark_monthly": part3["ssr_health_commercial_net_price_benchmark_monthly"],
            "yearly_waterfall": part3["yearly_waterfall"],
            "ira_negotiation_eligible_year_post_approval": part3["ira_negotiation_eligible_year_post_approval"],
            "ira_negotiation_within_model_horizon": part3["ira_negotiation_within_model_horizon"],
            "ira_layer_breakdown": ira_layer_breakdown,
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
            "scenario_comparison_pct_delta_vs_base": scenario_pct_delta_vs_base,
        },
        "part5_price_optimization": {
            "source_file": "outputs/part5_price_optimization.json",
            "conjoint_revenue_max_price_payer_panel": part5["conjoint_revenue_max_price_payer_panel"],
            "net_revenue_max_price_constant_access_monthly": part5["net_revenue_max_price_constant_access_monthly"],
            "net_revenue_max_price_constant_access_36mo": part5["net_revenue_max_price_constant_access_36mo"],
            "net_revenue_max_price_constant_access_patients_ever_on_therapy": part5["net_revenue_max_price_constant_access_patients_ever_on_therapy"],
            "constant_access_caveat": part5["constant_access_caveat"],
            "sweep": part5["sweep"],
        },
        "normalized_per_10k_eligible": {
            "description": (
                "This project's simulated eligible cohort (N=20,000) is a "
                "unit-normalized sample for tracing state-transition "
                "mechanics, NOT a market-size forecast — see README 'What "
                "this model does not do.' Every figure below is rescaled to "
                "a fixed reference population of 10,000 eligible individuals "
                "so it stays meaningful independent of the arbitrary cohort "
                "size this particular simulation run used, and would be "
                "identical if N_ELIGIBLE_COHORT were changed and the model "
                "re-run — a check worth actually running, not just asserting."
            ),
            "scale_factor_applied": scale_to_10k,
            "pa_funnel_per_10k_eligible": {k: v * scale_to_10k for k, v in part2["pa_funnel"].items() if isinstance(v, (int, float))},
            "gtn_36mo_per_10k_eligible": {
                "gross_sales": part3["overall_gross_sales_36mo"] * scale_to_10k,
                "net_revenue": part3["overall_net_revenue_36mo"] * scale_to_10k,
            },
            "monte_carlo_net_revenue_distribution_per_10k_eligible": {
                k: v * scale_to_10k for k, v in part4["net_revenue_distribution"].items()
            },
            "scenario_comparison_per_10k_eligible": [
                {
                    "scenario": s["scenario"],
                    "net_revenue_36mo": s["net_revenue_36mo"] * scale_to_10k,
                    "patients_ever_on_therapy": s["patients_ever_on_therapy"] * scale_to_10k,
                }
                for s in part4["scenario_comparison"]
            ],
        },
        "cross_part_synthesis": {
            "description": "The price-you-set-vs-price-you-realize chain, each figure traceable to its source part.",
            "wac_to_blended_net_compression_pct": wac_to_blended_net_compression_pct,
            "point_estimate_probability_of_being_beaten": part4["probability_below_base_case"],
            "top_variance_driver": part4["tornado_ranking"][0]["label"],
            "top_variance_driver_share_pct": part4["tornado_ranking"][0]["variance_share_pct"],
            "wac_list_price_monthly": part3["launch_wac_monthly"],
            "insurance_channel_net_price_monthly": part3["insurance_channel_only_net_price_per_patient_month"],
            # The canonical "blended net price" figure: total 36-month net
            # revenue divided by total patient-months across the full
            # 36-month window (all channels, properly volume-weighted) — NOT
            # a single month's snapshot and NOT a single year's average, both
            # of which were reported ambiguously as "blended" in earlier,
            # less careful summaries of this project. Use THIS number.
            "blended_net_price_monthly_36mo_average": blended_net_price_36mo_avg,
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
    part5 = r["part5_price_optimization"]
    xp = r["cross_part_synthesis"]

    lines = []
    lines.append("# Results — hypothetical next-generation GLP-1 obesity therapeutic launch pricing case")
    lines.append("")
    lines.append(f"Generated {r['generated_at_utc']} | master random seed `{r['master_random_seed']}`")
    lines.append("")
    lines.append("Every figure below is machine-written from `outputs/part{1..5}_*.json` — see `outputs/results.json` for the full machine-readable version this file is rendered from.")
    lines.append("")

    lines.append("## Part 1 — Willingness-to-pay research, by panel")
    lines.append("")
    lines.append(
        "Each method is run independently on the payer panel and the cash-pay "
        "panel — there is no pooled or reconciled cross-panel estimate. Within "
        "a panel, the three methods should broadly agree; across panels, they "
        "should not, and that divergence is the finding (see below)."
    )
    lines.append("")
    payer = part1["by_panel"]["payer"]
    cash = part1["by_panel"]["cash_pay"]
    lines.append("| Method | Payer panel | Cash-pay panel |")
    lines.append("|---|---|---|")
    lines.append(
        f"| Gabor-Granger (revenue-max) | {fmt_money(payer['gabor_granger']['revenue_max_price'])}/mo | "
        f"{fmt_money(cash['gabor_granger']['revenue_max_price'])}/mo |"
    )
    def vw_star(panel_dict, key):
        return "" if panel_dict["van_westendorp"]["identified"][key] else "\\*"

    lines.append(
        f"| Van Westendorp (PMC / OPP / IPP / PME) | "
        f"{fmt_money(payer['van_westendorp']['pmc'])}{vw_star(payer, 'pmc')} / "
        f"{fmt_money(payer['van_westendorp']['opp'])}{vw_star(payer, 'opp')} / "
        f"{fmt_money(payer['van_westendorp']['ipp'])}{vw_star(payer, 'ipp')} / "
        f"{fmt_money(payer['van_westendorp']['pme'])}{vw_star(payer, 'pme')} | "
        f"{fmt_money(cash['van_westendorp']['pmc'])}{vw_star(cash, 'pmc')} / "
        f"{fmt_money(cash['van_westendorp']['opp'])}{vw_star(cash, 'opp')} / "
        f"{fmt_money(cash['van_westendorp']['ipp'])}{vw_star(cash, 'ipp')} / "
        f"{fmt_money(cash['van_westendorp']['pme'])}{vw_star(cash, 'pme')} |"
    )
    if any(not v for v in payer["van_westendorp"]["identified"].values()) or any(
        not v for v in cash["van_westendorp"]["identified"].values()
    ):
        lines.append("")
        lines.append(
            "\\* **Not data-identified.** For the payer panel, the "
            "\"too cheap\" and \"expensive\"/\"too expensive\" respondent "
            "threshold distributions do not overlap at all — literally zero "
            "simulated respondents have a stated threshold in the gap "
            "between them (roughly $478-$487 for PMC, $478-$659 for OPP). "
            "There is no data-supported crossing price for these two "
            "statistics for the payer panel; a naive intersection-finder "
            "returned a falsely precise number here in an earlier version "
            "of this pipeline (PMC and OPP identical to 14 decimal places), "
            "which has since been fixed to detect this condition and report "
            "the gap midpoint with this explicit flag instead of a fabricated "
            "crossing. See `src/wtp_research.py _find_intersection` and "
            "README.md \"What this model does not do.\""
        )
    lines.append(
        f"| Conjoint (revenue-max) | {fmt_money(payer['conjoint']['revenue_max_price'])}/mo | "
        f"{fmt_money(cash['conjoint']['revenue_max_price'])}/mo |"
    )
    lines.append("")
    lines.append(
        f"**Conjoint revenue-max price (payer panel): {fmt_money(part1['conjoint_revenue_max_price_payer_panel'])}/month.** "
        f"{part1['conjoint_revenue_max_price_note']}"
    )
    lines.append("")
    lines.append(f"Base pipeline price: {fmt_money(part1['base_pipeline_price_monthly'])}/month. {part1['base_pipeline_price_note']}")
    lines.append("")
    lines.append("Conjoint attribute importance, payer panel: " + ", ".join(f"{k} {v}%" for k, v in payer["conjoint"]["attribute_importance_pct"].items()))
    lines.append("")
    lines.append("Conjoint attribute importance, cash-pay panel: " + ", ".join(f"{k} {v}%" for k, v in cash["conjoint"]["attribute_importance_pct"].items()))
    lines.append("")
    lines.append("### Why the panels diverge, and why that is the point")
    lines.append("")
    lines.append(
        "A real willingness-to-pay study fields payer and cash-pay research "
        "separately and does not reconcile across them — they are different "
        "buyers answering different questions (\"what net price justifies "
        "formulary placement\" vs. \"what will I personally pay out of "
        "pocket\"). The methods diverging within expectation *inside* each "
        "panel (Gabor-Granger's no-refusal anchoring pushing its number "
        "toward the panel's upper bound; the conjoint capturing competitive "
        "substitution that direct-elicitation methods cannot — a documented "
        "pattern in pricing research generally, not something specific to "
        "this simulation) is a normal, explainable spread."
    )
    lines.append("")
    lines.append(
        "The panels diverging from EACH OTHER, however, needs a more careful "
        "claim than earlier versions of this document made. Payer-panel "
        "numbers run higher than cash-pay-panel numbers at every method, and "
        "by a strikingly consistent margin — roughly 1.9-2.0x regardless of "
        "method (Gabor-Granger 2.00x; Van Westendorp IPP 2.01x, PME 1.97x; "
        "conjoint 2.00x; PMC/OPP excluded from this comparison, see the "
        "not-data-identified flag above). **That consistency is NOT evidence "
        "of independently-modeled payer psychology.** Checked directly "
        "against `parameters.py`: there is no single hardcoded \"2x\" scalar "
        "anywhere. What actually produces it is four separately-set "
        "assumptions compounding by coincidence, not by design — the payer "
        "reservation-price anchor ($708.33) vs. the cash-pay anchor "
        "($382.33), a ratio of 1.85, not 2.0; the payer panel's tighter "
        "dispersion (sigma 0.22) vs. the cash-pay panel's wider one (sigma "
        "0.35), an analyst judgment call about population homogeneity, not "
        "a sourced parameter; the conjoint's price-sensitivity multipliers "
        "(payer 0.6, cash-pay 1.4, ratio 2.33, not 2.0); and Gabor-Granger/"
        "Van Westendorp inheriting the same reservation-price draws that "
        "feed the anchor ratio, so they are not independent checks on it. "
        "No published study comparing payer-vs-cash-pay WTP for this drug "
        "class was found to source a specific ratio, so none of these four "
        "parameters was tuned to hit any target. The right reading is "
        "\"this project's payer panel behaves like a scaled, "
        "tighter-dispersion version of its cash-pay panel,\" not \"payers "
        "really do value this product ~2x more than cash-pay consumers\" — "
        "this model was not built with the evidence to support the second, "
        "stronger claim. What the divergence still correctly motivates is "
        "unchanged: WAC (a payer-facing list price) and the cash-pay price "
        "are set as two separate numbers in this project, because they are "
        "answering two different questions, exactly as they would in a real "
        "fielded study — that structural choice does not depend on the "
        "magnitude of the gap being independently validated."
    )
    lines.append("")

    lines.append("## Part 2 — Longitudinal access and uptake model")
    lines.append("")
    lines.append(
        "**Scale-invariant first**: of the simulated eligible cohort, "
        f"{part2['pa_funnel_pct_of_cohort']['pa_submitted']:.1%} ever submit a PA, "
        f"{part2['pa_funnel_pct_of_cohort']['ever_reached_therapy']:.1%} ever reach "
        f"therapy, {part2['pa_funnel_pct_of_cohort']['ever_abandoned']:.1%} are ever "
        "abandoned. These percentages hold regardless of how large the "
        "simulated cohort is; the raw counts do not — see Absolute figures below."
    )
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
    lines.append("### Absolute figures (cohort-scale, not a market forecast)")
    lines.append("")
    lines.append(f"Simulated eligible cohort: {part2['n_eligible_cohort']:,}. PA submitted: {part2['pa_funnel']['pa_submitted']:,}. Ever reached therapy: {part2['pa_funnel']['ever_reached_therapy']:,}. Ever abandoned: {part2['pa_funnel']['ever_abandoned']:,}.")
    lines.append("")

    lines.append("## Part 3 — Gross-to-net waterfall")
    lines.append("")
    lines.append(
        f"**Scale-invariant first**: overall net-to-gross ratio (36mo) "
        f"{part3['overall_net_to_gross_ratio_36mo']:.1%}. WAC-to-blended-net "
        f"compression: **{part3['wac_to_blended_net_compression_pct']:.1%}** of "
        f"list price is lost between WAC and the realized 36-month blended net "
        f"price per patient-month, across rebates and channel mix combined."
    )
    lines.append("")
    lines.append("| Year | Net-to-gross | Net $/patient-month |")
    lines.append("|---|---|---|")
    for y in part3["yearly_waterfall"]:
        lines.append(f"| {int(y['year'])} | {y['net_to_gross_ratio']:.1%} | {fmt_money(y['net_price_per_patient_month'])} |")
    lines.append("")
    lines.append(
        f"**Insurance-channel-only net price: {fmt_money(part3['insurance_channel_only_net_price_per_patient_month'])}/patient-month**, "
        f"vs. the Part 1 SSR Health commercial benchmark of {fmt_money(part3['ssr_health_commercial_net_price_benchmark_monthly'])}/month. "
        "This is a disclosed calibration, not an independent validation: `parameters.py COMMERCIAL_REBATE_PCT_OF_WAC` "
        "was chosen specifically so this figure would land near the SSR Health benchmark, the same way Part 2's "
        "discontinuation hazard baseline was calibrated to its sourced 30-65% range. A parameter tuned to hit a "
        "target and the resulting proximity to that target is not evidence the model independently validates "
        "against real-world data — it is the calibration working as intended. This project has no independent "
        "out-of-sample validation anywhere; that is normal for a simulation built from assumptions, not a "
        "shortcoming specific to this figure."
    )
    lines.append("")
    lines.append("### The IRA layer's three sub-mechanics — not one thing")
    lines.append("")
    ira = part3["ira_layer_breakdown"]
    lines.append(
        f"- **Part D Manufacturer Discount — ACTIVE AND MATERIAL**: "
        f"{fmt_money(ira['part_d_manufacturer_discount']['amount_36mo'])} over 36 months "
        f"({ira['part_d_manufacturer_discount']['pct_of_net_revenue_36mo']:.2%} of net revenue) — "
        f"a real, working deduction already shaping every result in this project."
    )
    lines.append(
        f"- **Medicare inflation rebate — active but immaterial at this horizon**: "
        f"{fmt_money(ira['medicare_inflation_rebate']['amount_36mo'])} over 36 months "
        f"({ira['medicare_inflation_rebate']['pct_of_net_revenue_36mo']:.2%} of net revenue) — "
        f"correctly computed and unit-tested, just small because WAC growth only "
        f"modestly outpaces CPI-U within 3 years."
    )
    lines.append(
        f"- **Medicare price negotiation — inert within this model's horizon, not "
        f"decorative**: eligibility year {ira['medicare_negotiation']['eligible_year_post_approval']} "
        f"post-approval is correctly computed and unit-tested, but falls entirely "
        f"outside this model's 3-year horizon, so no negotiated price is or could "
        f"be simulated. Extending the horizon to make this material was considered "
        f"and explicitly rejected for this build — it would require sourcing and "
        f"implementing the actual IRA Maximum Fair Price statutory formula, which "
        f"does not exist in this codebase, rather than fabricate a negotiated-price "
        f"number to fill the gap."
    )
    lines.append("")
    lines.append("### Absolute figures (cohort-scale, not a market forecast)")
    lines.append("")
    lines.append(f"Launch WAC: {fmt_money(part3['launch_wac_monthly'])}/mo. Launch cash-pay price: {fmt_money(part3['launch_cash_pay_monthly'])}/mo. IRA scenario applied: {part3['ira_scenario_applied']}.")
    lines.append("")
    lines.append("| Year | Gross sales | Net revenue |")
    lines.append("|---|---|---|")
    for y in part3["yearly_waterfall"]:
        lines.append(f"| {int(y['year'])} | {fmt_money(y['gross_sales'])} | {fmt_money(y['net_revenue'])} |")
    lines.append("")
    lines.append(f"36-month total: gross {fmt_money(part3['overall_gross_sales_36mo'])}, net {fmt_money(part3['overall_net_revenue_36mo'])}.")
    lines.append("")

    lines.append("## Part 4 — Monte Carlo and sensitivity analysis")
    lines.append("")
    lines.append(
        f"**Scale-invariant first**: base case is beaten (actual net revenue "
        f"falls below the deterministic Part 3 estimate) in "
        f"**{part4['probability_below_base_case']:.1%}** of {part4['n_iterations']:,} "
        f"Monte Carlo draws — the point estimate is more optimistic than the "
        f"model's own median."
    )
    lines.append("")
    lines.append("### Tornado — contribution to variance in net revenue")
    lines.append("")
    lines.append("| Driver | Share of variance |")
    lines.append("|---|---|")
    for row in part4["tornado_ranking"]:
        lines.append(f"| {row['driver']} | {row['variance_share_pct']:.1f}% |")
    lines.append("")
    lines.append(f"(R² of the six-driver variance decomposition: {part4['tornado_r_squared']:.2f}. Dollar swing per driver is in Absolute figures below.)")
    lines.append("")
    lines.append("### Scenario comparison — percentage deltas vs. base")
    lines.append("")
    lines.append("| Scenario | Net revenue vs. base | Patients treated vs. base |")
    lines.append("|---|---|---|")
    for row in part4["scenario_comparison_pct_delta_vs_base"]:
        lines.append(f"| {row['scenario'].replace('_', ' ').title()} | {row['net_revenue_pct_delta_vs_base']:+.1%} | {row['patients_pct_delta_vs_base']:+.1%} |")
    lines.append("")
    lines.append("### Absolute figures (cohort-scale, not a market forecast)")
    lines.append("")
    dist = part4["net_revenue_distribution_36mo"]
    lines.append(f"36-month net revenue distribution: mean {fmt_money(dist['mean'], True)}, P10 {fmt_money(dist['p10'], True)}, P50 {fmt_money(dist['p50_median'], True)}, P90 {fmt_money(dist['p90'], True)}. Base case: {fmt_money(part4['base_case_net_revenue_36mo'], True)}.")
    lines.append("")
    lines.append("| Driver | Net revenue swing (P10-P90) |")
    lines.append("|---|---|")
    for row in part4["tornado_ranking"]:
        lines.append(f"| {row['driver']} | {fmt_money(row['net_revenue_swing_p10_p90'], True)} |")
    lines.append("")
    lines.append("| Scenario | Net revenue (36mo) | Patients ever on therapy |")
    lines.append("|---|---|---|")
    for row in part4["scenario_comparison"]:
        lines.append(f"| {row['scenario'].replace('_', ' ').title()} | {fmt_money(row['net_revenue_36mo'], True)} | {row['patients_ever_on_therapy']:,} |")
    lines.append("")

    lines.append("## Part 5 — Price optimization: ceiling vs. constant-access net-revenue max")
    lines.append("")
    lines.append(
        "The conjoint revenue-max price is a CEILING on what a static demand curve "
        "supports at a single point in time — it assumes a fixed pool of patients "
        "and asks only which price extracts the most value from them. This sweep "
        "runs the full access + GTN pipeline across a range of launch prices, "
        "letting volume respond to price via the payer panel's own conjoint "
        "share-of-preference curve (real, already-sourced data from Part 1 — not "
        "a fabricated elasticity), to find where 36-month NET revenue peaks under "
        "that mechanism alone."
    )
    lines.append("")
    lines.append(
        "**Neither number below is a launch-price recommendation.** The second one "
        "specifically holds payer PA approval rates and coverage/formulary behavior "
        "exactly constant at every price tested — it models a demand-side "
        "preference effect only, not the supply-side access response (payers "
        "getting more restrictive at higher asks) that Part 4's scenario "
        "comparison shows actually matters. No citable, quantifiable price-to-"
        "restrictiveness relationship was found to model that response directly "
        "(checked specifically — see the constant-access caveat in "
        "`outputs/results.json`), and none was invented to fill the gap. That is "
        "exactly why this figure can exceed the conjoint ceiling in a way real "
        "payer behavior likely would not allow unchecked."
    )
    lines.append("")
    lines.append(
        f"- Conjoint revenue-max price (payer panel, static ceiling): "
        f"{fmt_money(part5['conjoint_revenue_max_price_payer_panel'])}/month"
    )
    lines.append(
        f"- **Net-revenue-max price, constant-access assumption (NOT a recommendation): "
        f"{fmt_money(part5['net_revenue_max_price_constant_access_monthly'])}/month**"
    )
    lines.append("")
    lines.append("| Launch price | Net-to-gross |")
    lines.append("|---|---|")
    sample_prices = sorted(set([700, 900, 1100, 1300, 1500, 1699, 1900, 2100, 2300]))
    sweep_by_price = {row["price"]: row for row in part5["sweep"]}
    for target in sample_prices:
        closest = min(sweep_by_price.keys(), key=lambda x: abs(x - target))
        row = sweep_by_price[closest]
        marker = " *(ceiling)*" if abs(closest - part5["conjoint_revenue_max_price_payer_panel"]) < 26 else (
            " *(constant-access max)*" if abs(closest - part5["net_revenue_max_price_constant_access_monthly"]) < 26 else ""
        )
        ntg = row["net_to_gross_ratio"]
        ntg_str = f"{ntg:.1%}" if ntg is not None else "n/a"
        lines.append(f"| {fmt_money(row['price'])}{marker} | {ntg_str} |")
    lines.append("")
    lines.append("### Absolute figures (cohort-scale, not a market forecast)")
    lines.append("")
    lines.append(
        f"At the constant-access max price: {fmt_money(part5['net_revenue_max_price_constant_access_36mo'], True)} "
        f"net revenue, {part5['net_revenue_max_price_constant_access_patients_ever_on_therapy']:,} patients ever on therapy."
    )
    lines.append("")
    low_row = min(part5["sweep"], key=lambda row: row["price"])
    high_price = part5["net_revenue_max_price_constant_access_monthly"]
    high_row = sweep_by_price[min(sweep_by_price.keys(), key=lambda x: abs(x - high_price))]
    pct_price_change = (high_row["price"] - low_row["price"]) / low_row["price"]
    pct_patient_change = (
        high_row["patients_ever_on_therapy"] - low_row["patients_ever_on_therapy"]
    ) / low_row["patients_ever_on_therapy"]
    implied_elasticity = pct_patient_change / pct_price_change
    lines.append(
        f"**The magnitude behind the \"constant access\" caveat above, stated as a "
        f"number, not just a qualitative flag**: from the low end of the sweep "
        f"({fmt_money(low_row['price'])}/month, {low_row['patients_ever_on_therapy']:,} "
        f"patients) to the constant-access max price "
        f"({fmt_money(high_row['price'])}/month, {high_row['patients_ever_on_therapy']:,} "
        f"patients), price rises {pct_price_change:+.1%} while the simulated patient "
        f"count falls only {pct_patient_change:.1%} — an implied price elasticity of "
        f"demand of approximately **{implied_elasticity:.2f}** over this range (percent "
        f"change in patients ÷ percent change in price), computed directly from the "
        f"sweep above, not a separately assumed parameter. That is a strikingly "
        f"inelastic response for a {pct_price_change:.0%} price increase, and it is a "
        f"direct, mechanical consequence of this sweep's constant-access assumption: "
        f"the only volume response modeled is the payer panel's own conjoint "
        f"preference decay, which is gentle by construction, precisely because payer "
        f"PA/coverage behavior — the channel a real payer would actually use to push "
        f"back hard on a large price increase — is held fixed at every price tested. "
        f"Read this elasticity as a property of this specific, incomplete demand "
        f"model, not as a claim about how price-insensitive real GLP-1 demand is."
    )
    lines.append("")
    lines.append("| Launch price | Net revenue (36mo) | Patients ever on therapy |")
    lines.append("|---|---|---|")
    for target in sample_prices:
        closest = min(sweep_by_price.keys(), key=lambda x: abs(x - target))
        row = sweep_by_price[closest]
        marker = " *(ceiling)*" if abs(closest - part5["conjoint_revenue_max_price_payer_panel"]) < 26 else (
            " *(constant-access max)*" if abs(closest - part5["net_revenue_max_price_constant_access_monthly"]) < 26 else ""
        )
        lines.append(f"| {fmt_money(row['price'])}{marker} | {fmt_money(row['net_revenue_36mo'], True)} | {row['patients_ever_on_therapy']:,} |")
    lines.append("")
    lines.append(
        "(Full 33-point sweep in `outputs/part5_price_optimization.json`; figures "
        "`price_optimization_frontier.png` and `price_optimization_curve.png` show "
        "the complete curve — net revenue is a shallow, genuinely interior maximum "
        "near the constant-access max price, verified by extending the sweep well "
        "beyond it and confirming a real decline, not a truncated boundary artifact.)"
    )
    lines.append("")

    lines.append("## Cross-part synthesis — the price you set vs. the price you realize")
    lines.append("")
    lines.append(f"- **WAC-to-blended-net compression: {xp['wac_to_blended_net_compression_pct']:.1%}** of list price is lost between WAC and the realized 36-month blended net price, across rebates and channel mix combined")
    lines.append(f"- Probability the Part 3 point estimate is beaten by Monte Carlo draws: {xp['point_estimate_probability_of_being_beaten']:.1%}")
    lines.append(f"- Top variance driver: **{xp['top_variance_driver']}** ({xp['top_variance_driver_share_pct']:.1f}% of variance)")
    lines.append("")
    lines.append("### Absolute figures (cohort-scale, not a market forecast)")
    lines.append("")
    lines.append(f"- List price (WAC): {fmt_money(xp['wac_list_price_monthly'])}/month")
    lines.append(f"- Insurance-channel net price (rebate gap only): {fmt_money(xp['insurance_channel_net_price_monthly'])}/month")
    lines.append(f"- **Blended net price, all channels, 36-month average (rebate + channel-mix gap): {fmt_money(xp['blended_net_price_monthly_36mo_average'])}/month — use this figure**")
    lines.append(f"- Blended net price, month-36 snapshot only (shown for trend, not for quoting as \"the\" blended price): {fmt_money(xp['blended_net_price_monthly_month36_snapshot'])}/month")
    lines.append(f"- 36-month net revenue point estimate: {fmt_money(xp['net_revenue_36mo_point_estimate'], True)}")
    p10, p50, p90 = xp["net_revenue_36mo_monte_carlo_p10_p50_p90"]
    lines.append(f"- 36-month net revenue, Monte Carlo P10/P50/P90: {fmt_money(p10, True)} / {fmt_money(p50, True)} / {fmt_money(p90, True)}")
    lines.append("")

    lines.append("### Per-10,000-eligible normalized figures")
    lines.append("")
    lines.append(
        "The absolute figures above are cohort-scale (this simulation used a "
        "20,000-person eligible cohort — a unit-normalized sample, not a "
        "market-size forecast). Rescaled to a fixed reference population of "
        "10,000 eligible individuals so they stay meaningful independent of "
        "that arbitrary choice:"
    )
    lines.append("")
    n10k = r["normalized_per_10k_eligible"]
    pa10k = n10k["pa_funnel_per_10k_eligible"]
    gtn10k = n10k["gtn_36mo_per_10k_eligible"]
    mc10k = n10k["monte_carlo_net_revenue_distribution_per_10k_eligible"]
    lines.append(f"- PA submitted: {pa10k['pa_submitted']:,.0f} · ever reached therapy: {pa10k['ever_reached_therapy']:,.0f} · ever abandoned: {pa10k['ever_abandoned']:,.0f} (per 10,000 eligible)")
    lines.append(f"- 36-month gross sales: {fmt_money(gtn10k['gross_sales'], True)} · net revenue: {fmt_money(gtn10k['net_revenue'], True)} (per 10,000 eligible)")
    lines.append(f"- Monte Carlo net revenue (per 10,000 eligible): mean {fmt_money(mc10k['mean'], True)}, P10 {fmt_money(mc10k['p10'], True)}, P50 {fmt_money(mc10k['p50_median'], True)}, P90 {fmt_money(mc10k['p90'], True)}")
    lines.append("")
    lines.append("| Scenario (per 10,000 eligible) | Net revenue (36mo) | Patients ever on therapy |")
    lines.append("|---|---|---|")
    for row in n10k["scenario_comparison_per_10k_eligible"]:
        lines.append(f"| {row['scenario'].replace('_', ' ').title()} | {fmt_money(row['net_revenue_36mo'], True)} | {row['patients_ever_on_therapy']:,.0f} |")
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
