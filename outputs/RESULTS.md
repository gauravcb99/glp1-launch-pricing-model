# Results — hypothetical next-generation GLP-1 obesity therapeutic launch pricing case

Generated 2026-07-30T21:17:45.507610+00:00 | master random seed `20260729`

Every figure below is machine-written from `outputs/part{1..5}_*.json` — see `outputs/results.json` for the full machine-readable version this file is rendered from.

## Part 1 — Willingness-to-pay research, by panel

Each method is run independently on the payer panel and the cash-pay panel — there is no pooled or reconciled cross-panel estimate. Within a panel, the three methods should broadly agree; across panels, they should not, and that divergence is the finding (see below).

| Method | Payer panel | Cash-pay panel |
|---|---|---|
| Gabor-Granger (revenue-max) | $599.00/mo | $299.00/mo |
| Van Westendorp (PMC / OPP / IPP / PME) | $483.06\* / $568.45\* / $660.96 / $773.80 | $246.98 / $299.44 / $328.88 / $392.58 |

\* **Not data-identified.** For the payer panel, the "too cheap" and "expensive"/"too expensive" respondent threshold distributions do not overlap at all — literally zero simulated respondents have a stated threshold in the gap between them (roughly $478-$487 for PMC, $478-$659 for OPP). There is no data-supported crossing price for these two statistics for the payer panel; a naive intersection-finder returned a falsely precise number here in an earlier version of this pipeline (PMC and OPP identical to 14 decimal places), which has since been fixed to detect this condition and report the gap midpoint with this explicit flag instead of a fabricated crossing. See `src/wtp_research.py _find_intersection` and README.md "What this model does not do."
| Conjoint (revenue-max) | $1,699.00/mo | $849.00/mo |

**Conjoint revenue-max price (payer panel): $1,699.00/month.** This is a CEILING on what a static demand curve supports at a single point in time, not a launch-price recommendation — see part5_price_optimization.net_revenue_max_price_constant_access_monthly for the price that maximizes net revenue once volume is allowed to respond to price across the full access+GTN pipeline (that figure is ALSO not a recommendation — see its own caveat field, since it holds payer PA/coverage behavior constant across the whole sweep).

Base pipeline price: $1,049.00/month. This is the price Parts 2-4's base case, Monte Carlo, and scenario comparison actually run on. It is set at competitive parity with Zepbound's real WAC (parameters.WAC_ZEPBOUND_MONTHLY = $1,059.87, ~1% above this price) — it is NOT derived from Part 1's WTP research and was never intended to equal conjoint_revenue_max_price_payer_panel above or Part 5's constant-access net-revenue-max price. Those two figures answer a different question ('what does the payer panel's own demand curve support') and are reported alongside as additive findings, not fed back into the base pipeline. See parameters.py LAUNCH_WAC_MONTHLY for the full rationale.

Conjoint attribute importance, payer panel: price 28.5%, efficacy 18.9%, dosing_route 4.6%, tolerability 12.4%, coverage_tier 35.7%

Conjoint attribute importance, cash-pay panel: price 49.4%, efficacy 11.4%, dosing_route 3.0%, tolerability 9.9%, coverage_tier 26.3%

### Why the panels diverge, and why that is the point

A real willingness-to-pay study fields payer and cash-pay research separately and does not reconcile across them — they are different buyers answering different questions ("what net price justifies formulary placement" vs. "what will I personally pay out of pocket"). The methods diverging within expectation *inside* each panel (Gabor-Granger's no-refusal anchoring pushing its number toward the panel's upper bound; the conjoint capturing competitive substitution that direct-elicitation methods cannot — a documented pattern in pricing research generally, not something specific to this simulation) is a normal, explainable spread.

The panels diverging from EACH OTHER, however, needs a more careful claim than earlier versions of this document made. Payer-panel numbers run higher than cash-pay-panel numbers at every method, and by a strikingly consistent margin — roughly 1.9-2.0x regardless of method (Gabor-Granger 2.00x; Van Westendorp IPP 2.01x, PME 1.97x; conjoint 2.00x; PMC/OPP excluded from this comparison, see the not-data-identified flag above). **That consistency is NOT evidence of independently-modeled payer psychology.** Checked directly against `parameters.py`: there is no single hardcoded "2x" scalar anywhere. What actually produces it is four separately-set assumptions compounding by coincidence, not by design — the payer reservation-price anchor ($708.33) vs. the cash-pay anchor ($382.33), a ratio of 1.85, not 2.0; the payer panel's tighter dispersion (sigma 0.22) vs. the cash-pay panel's wider one (sigma 0.35), an analyst judgment call about population homogeneity, not a sourced parameter; the conjoint's price-sensitivity multipliers (payer 0.6, cash-pay 1.4, ratio 2.33, not 2.0); and Gabor-Granger/Van Westendorp inheriting the same reservation-price draws that feed the anchor ratio, so they are not independent checks on it. No published study comparing payer-vs-cash-pay WTP for this drug class was found to source a specific ratio, so none of these four parameters was tuned to hit any target. The right reading is "this project's payer panel behaves like a scaled, tighter-dispersion version of its cash-pay panel," not "payers really do value this product ~2x more than cash-pay consumers" — this model was not built with the evidence to support the second, stronger claim. What the divergence still correctly motivates is unchanged: WAC (a payer-facing list price) and the cash-pay price are set as two separate numbers in this project, because they are answering two different questions, exactly as they would in a real fielded study — that structural choice does not depend on the magnitude of the gap being independently validated.

## Part 2 — Longitudinal access and uptake model

**Scale-invariant first**: of the simulated eligible cohort, 22.1% ever submit a PA, 33.5% ever reach therapy, 58.7% are ever abandoned. These percentages hold regardless of how large the simulated cohort is; the raw counts do not — see Absolute figures below.

| Horizon | Cumulative discontinuation |
|---|---|
| month 12 | 45.6% (n=5,543) |
| month 24 | 65.3% (n=2,020) |
| month 35 | 54.5% (n=11) **(low sample -- indicative only)** |

(The longest horizon shown is the model length minus 1 month -- the maximum tenure anyone can be observed for in a fixed-length simulation -- and its sample is necessarily small, since only the earliest starters survive that long inside the cohort's tracking window; treat it as directional, not a headline figure.)

**Titration-phase discontinuation peaks at month 2** of therapy (titration window: 5 months) — this emerged from the hazard structure; no month was targeted in advance.

### Absolute figures (cohort-scale, not a market forecast)

Simulated eligible cohort: 20,000. PA submitted: 4,413. Ever reached therapy: 6,709. Ever abandoned: 11,746.

## Part 3 — Gross-to-net waterfall

**Scale-invariant first**: overall net-to-gross ratio (36mo) 74.7%. WAC-to-blended-net compression: **55.3%** of list price is lost between WAC and the realized 36-month blended net price per patient-month, across rebates and channel mix combined.

| Year | Net-to-gross | Net $/patient-month |
|---|---|---|
| 1 | 77.5% | $424.26 |
| 2 | 75.4% | $456.83 |
| 3 | 73.6% | $487.10 |

**Insurance-channel-only net price: $662.87/patient-month**, vs. the Part 1 SSR Health commercial benchmark of $708.33/month. This is a disclosed calibration, not an independent validation: `parameters.py COMMERCIAL_REBATE_PCT_OF_WAC` was chosen specifically so this figure would land near the SSR Health benchmark, the same way Part 2's discontinuation hazard baseline was calibrated to its sourced 30-65% range. A parameter tuned to hit a target and the resulting proximity to that target is not evidence the model independently validates against real-world data — it is the calibration working as intended. This project has no independent out-of-sample validation anywhere; that is normal for a simulation built from assumptions, not a shortcoming specific to this figure.

### The IRA layer's three sub-mechanics — not one thing

- **Part D Manufacturer Discount — ACTIVE AND MATERIAL**: $739,628.80 over 36 months (1.92% of net revenue) — a real, working deduction already shaping every result in this project.
- **Medicare inflation rebate — active but immaterial at this horizon**: $90,135.32 over 36 months (0.23% of net revenue) — correctly computed and unit-tested, just small because WAC growth only modestly outpaces CPI-U within 3 years.
- **Medicare price negotiation — inert within this model's horizon, not decorative**: eligibility year 9 post-approval is correctly computed and unit-tested, but falls entirely outside this model's 3-year horizon, so no negotiated price is or could be simulated. Extending the horizon to make this material was considered and explicitly rejected for this build — it would require sourcing and implementing the actual IRA Maximum Fair Price statutory formula, which does not exist in this codebase, rather than fabricate a negotiated-price number to fill the gap.

### Absolute figures (cohort-scale, not a market forecast)

Launch WAC: $1,049.00/mo. Launch cash-pay price: $367.15/mo. IRA scenario applied: True.

| Year | Gross sales | Net revenue |
|---|---|---|
| 1 | $3,876,999.10 | $3,005,852.15 |
| 2 | $21,772,747.66 | $16,424,429.35 |
| 3 | $25,993,826.23 | $19,138,961.41 |

36-month total: gross $51,643,572.99, net $38,569,242.91.

## Part 4 — Monte Carlo and sensitivity analysis

**Scale-invariant first**: base case is beaten (actual net revenue falls below the deterministic Part 3 estimate) in **66.6%** of 2,500 Monte Carlo draws — the point estimate is more optimistic than the model's own median.

### Tornado — contribution to variance in net revenue

| Driver | Share of variance |
|---|---|
| discontinuation_hazard_scale | 64.7% |
| competitor_response_scale | 24.8% |
| pa_approval_rate | 6.7% |
| commercial_rebate_pct | 3.2% |
| medicaid_coverage_share | 0.6% |
| share_340b | 0.0% |

(R² of the six-driver variance decomposition: 0.97. Dollar swing per driver is in Absolute figures below.)

### Scenario comparison — percentage deltas vs. base

| Scenario | Net revenue vs. base | Patients treated vs. base |
|---|---|---|
| Base | +0.0% | +0.0% |
| Aggressive Access | +15.2% | +15.1% |
| Premium Narrow | -14.0% | -9.6% |
| Cash Pay Forward | +5.5% | +52.2% |

### Absolute figures (cohort-scale, not a market forecast)

36-month net revenue distribution: mean $36.9M, P10 $32.0M, P50 $36.8M, P90 $41.9M. Base case: $38.6M.

| Driver | Net revenue swing (P10-P90) |
|---|---|
| discontinuation_hazard_scale | $8.3M |
| competitor_response_scale | $5.1M |
| pa_approval_rate | $2.7M |
| commercial_rebate_pct | $1.8M |
| medicaid_coverage_share | $0.8M |
| share_340b | $0.1M |

| Scenario | Net revenue (36mo) | Patients ever on therapy |
|---|---|---|
| Base | $38.6M | 6,709 |
| Aggressive Access | $44.4M | 7,720 |
| Premium Narrow | $33.2M | 6,063 |
| Cash Pay Forward | $40.7M | 10,209 |

## Part 5 — Price optimization: ceiling vs. constant-access net-revenue max

The conjoint revenue-max price is a CEILING on what a static demand curve supports at a single point in time — it assumes a fixed pool of patients and asks only which price extracts the most value from them. This sweep runs the full access + GTN pipeline across a range of launch prices, letting volume respond to price via the payer panel's own conjoint share-of-preference curve (real, already-sourced data from Part 1 — not a fabricated elasticity), to find where 36-month NET revenue peaks under that mechanism alone.

**Neither number below is a launch-price recommendation.** The second one specifically holds payer PA approval rates and coverage/formulary behavior exactly constant at every price tested — it models a demand-side preference effect only, not the supply-side access response (payers getting more restrictive at higher asks) that Part 4's scenario comparison shows actually matters. No citable, quantifiable price-to-restrictiveness relationship was found to model that response directly (checked specifically — see the constant-access caveat in `outputs/results.json`), and none was invented to fill the gap. That is exactly why this figure can exceed the conjoint ceiling in a way real payer behavior likely would not allow unchecked.

- Conjoint revenue-max price (payer panel, static ceiling): $1,699.00/month
- **Net-revenue-max price, constant-access assumption (NOT a recommendation): $1,900.00/month**

| Launch price | Net-to-gross |
|---|---|
| $700.00 | 77.6% |
| $900.00 | 75.8% |
| $1,100.00 | 74.4% |
| $1,300.00 | 73.3% |
| $1,500.00 | 72.3% |
| $1,700.00 *(ceiling)* | 71.5% |
| $1,900.00 *(constant-access max)* | 70.9% |
| $2,100.00 | 70.4% |
| $2,300.00 | 69.9% |

### Absolute figures (cohort-scale, not a market forecast)

At the constant-access max price: $51.1M net revenue, 6,542 patients ever on therapy.

**The magnitude behind the "constant access" caveat above, stated as a number, not just a qualitative flag**: from the low end of the sweep ($700.00/month, 7,129 patients) to the constant-access max price ($1,900.00/month, 6,542 patients), price rises +171.4% while the simulated patient count falls only -8.2% — an implied price elasticity of demand of approximately **-0.05** over this range (percent change in patients ÷ percent change in price), computed directly from the sweep above, not a separately assumed parameter. That is a strikingly inelastic response for a 171% price increase, and it is a direct, mechanical consequence of this sweep's constant-access assumption: the only volume response modeled is the payer panel's own conjoint preference decay, which is gentle by construction, precisely because payer PA/coverage behavior — the channel a real payer would actually use to push back hard on a large price increase — is held fixed at every price tested. Read this elasticity as a property of this specific, incomplete demand model, not as a claim about how price-insensitive real GLP-1 demand is.

| Launch price | Net revenue (36mo) | Patients ever on therapy |
|---|---|---|
| $700.00 | $37.9M | 7,129 |
| $900.00 | $41.2M | 7,075 |
| $1,100.00 | $44.3M | 7,004 |
| $1,300.00 | $46.8M | 6,954 |
| $1,500.00 | $48.8M | 6,837 |
| $1,700.00 *(ceiling)* | $50.1M | 6,707 |
| $1,900.00 *(constant-access max)* | $51.1M | 6,542 |
| $2,100.00 | $51.0M | 6,292 |
| $2,300.00 | $50.8M | 6,011 |

(Full 33-point sweep in `outputs/part5_price_optimization.json`; figures `price_optimization_frontier.png` and `price_optimization_curve.png` show the complete curve — net revenue is a shallow, genuinely interior maximum near the constant-access max price, verified by extending the sweep well beyond it and confirming a real decline, not a truncated boundary artifact.)

## Cross-part synthesis — the price you set vs. the price you realize

- **WAC-to-blended-net compression: 55.3%** of list price is lost between WAC and the realized 36-month blended net price, across rebates and channel mix combined
- Probability the Part 3 point estimate is beaten by Monte Carlo draws: 66.6%
- Top variance driver: **Discontinuation hazard (overall scale)** (64.7% of variance)

### Absolute figures (cohort-scale, not a market forecast)

- List price (WAC): $1,049.00/month
- Insurance-channel net price (rebate gap only): $662.87/month
- **Blended net price, all channels, 36-month average (rebate + channel-mix gap): $468.47/month — use this figure**
- Blended net price, month-36 snapshot only (shown for trend, not for quoting as "the" blended price): $492.96/month
- 36-month net revenue point estimate: $38.6M
- 36-month net revenue, Monte Carlo P10/P50/P90: $32.0M / $36.8M / $41.9M

### Per-10,000-eligible normalized figures

The absolute figures above are cohort-scale (this simulation used a 20,000-person eligible cohort — a unit-normalized sample, not a market-size forecast). Rescaled to a fixed reference population of 10,000 eligible individuals so they stay meaningful independent of that arbitrary choice:

- PA submitted: 2,206 · ever reached therapy: 3,354 · ever abandoned: 5,873 (per 10,000 eligible)
- 36-month gross sales: $25.8M · net revenue: $19.3M (per 10,000 eligible)
- Monte Carlo net revenue (per 10,000 eligible): mean $18.5M, P10 $16.0M, P50 $18.4M, P90 $21.0M

| Scenario (per 10,000 eligible) | Net revenue (36mo) | Patients ever on therapy |
|---|---|---|
| Base | $19.3M | 3,354 |
| Aggressive Access | $22.2M | 3,860 |
| Premium Narrow | $16.6M | 3,032 |
| Cash Pay Forward | $20.4M | 5,104 |
