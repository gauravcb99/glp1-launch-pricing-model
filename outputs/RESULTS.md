# Results — hypothetical next-generation GLP-1 obesity therapeutic launch pricing case

Generated 2026-07-30T18:48:25.097871+00:00 | master random seed `20260729`

Every figure below is machine-written from `outputs/part{1..5}_*.json` — see `outputs/results.json` for the full machine-readable version this file is rendered from.

## Part 1 — Willingness-to-pay research, by panel

Each method is run independently on the payer panel and the cash-pay panel — there is no pooled or reconciled cross-panel estimate. Within a panel, the three methods should broadly agree; across panels, they should not, and that divergence is the finding (see below).

| Method | Payer panel | Cash-pay panel |
|---|---|---|
| Gabor-Granger (revenue-max) | $599.00/mo | $299.00/mo |
| Van Westendorp (PMC / OPP / IPP / PME) | $481.03 / $481.03 / $660.96 / $773.80 | $246.98 / $299.44 / $328.88 / $392.58 |
| Conjoint (revenue-max) | $1,699.00/mo | $849.00/mo |

**Conjoint revenue-max price (payer panel): $1,699.00/month.** This is a CEILING on what a static demand curve supports at a single point in time, not a launch-price recommendation — see part5_price_optimization.net_revenue_max_price_constant_access_monthly for the price that maximizes net revenue once volume is allowed to respond to price across the full access+GTN pipeline (that figure is ALSO not a recommendation — see its own caveat field, since it holds payer PA/coverage behavior constant across the whole sweep).

Base pipeline price: $1,049.00/month. This is the price Parts 2-4's base case, Monte Carlo, and scenario comparison actually run on — a legacy figure from an earlier pooled-panel conjoint model (see Fix 1), NOT equal to conjoint_revenue_max_price_payer_panel above or to Part 5's constant-access net-revenue-max price. Left unchanged per Fix 2(a) ('keep $1,049 as the analytical anchor'); Part 5 is reported alongside as an additive finding, not fed back into the base pipeline.

Conjoint attribute importance, payer panel: price 28.5%, efficacy 18.9%, dosing_route 4.6%, tolerability 12.4%, coverage_tier 35.7%

Conjoint attribute importance, cash-pay panel: price 49.4%, efficacy 11.4%, dosing_route 3.0%, tolerability 9.9%, coverage_tier 26.3%

### Why the panels diverge, and why that is the point

A real willingness-to-pay study fields payer and cash-pay research separately and does not reconcile across them — they are different buyers answering different questions ("what net price justifies formulary placement" vs. "what will I personally pay out of pocket"). The methods diverging within expectation *inside* each panel (Gabor-Granger's no-refusal anchoring pushing its number toward the panel's upper bound; Van Westendorp measuring acceptability rather than demand; the conjoint capturing competitive substitution that the other two methods cannot) is a normal, explainable spread. The panels diverging from EACH OTHER is not a modeling artifact to average away — it is why WAC (a payer-facing list price) and the cash-pay price are set as two separate numbers in this project, exactly as they are in the real market this project is modeled on.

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

**Insurance-channel-only net price: $662.87/patient-month**, vs. the Part 1 SSR Health commercial benchmark of $708.33/month (a validation check, not a forced match).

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
