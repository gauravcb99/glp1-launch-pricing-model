# Defensible claims

Every claim below traces to an exact field in `outputs/results.json`. If a
number isn't listed here, don't state it — see "Claims I must NOT make" at
the end. Regenerate this file's underlying numbers by running
`python src/run_all.py`; nothing here is hand-transcribed independent of
that JSON.

---

## Part 1 — Willingness-to-pay research

**Claim**: "On the payer panel, Gabor-Granger's revenue-maximizing price is $599/month."
**Field**: `part1_wtp_research.by_panel.payer.gabor_granger.revenue_max_price`
**Applies to**: 400 simulated payer/formulary decision-makers, single point in time, no competitive frame.
**Caveat**: Gabor-Granger structurally inflates WTP (no-refusal, anchoring bias). Not jointly calibrated with the conjoint's data-generating model — some of the gap vs. the conjoint's payer-panel number is a construction artifact, not purely a method-vs-method finding.

**Claim**: "On the cash-pay panel, Gabor-Granger's revenue-maximizing price is $299/month."
**Field**: `part1_wtp_research.by_panel.cash_pay.gabor_granger.revenue_max_price`
**Applies to**: 600 simulated cash-pay consumers, single point in time, no competitive frame.
**Caveat**: Same as above.

**Claim**: "The payer panel's Van Westendorp IPP (indifference price point) is $661/month and PME (point of marginal expensiveness) is $774/month."
**Field**: `part1_wtp_research.by_panel.payer.van_westendorp` (`ipp`, `pme`)
**Applies to**: 400 simulated payer decision-makers.
**Caveat**: Measures acceptability, not demand; no competitive frame. PMC and OPP are deliberately NOT claimed here — for the payer panel, they are not data-identified (zero simulated respondents have a stated threshold in the relevant gap; see `part1_wtp_research.by_panel.payer.van_westendorp.identified` and README.md's limitations section). Do not state a payer-panel PMC, OPP, or "acceptable range" as if it were a measured value.

**Claim**: "The cash-pay panel's Van Westendorp acceptable price range is $247–$393/month (PMC–PME), with an optimal price point (OPP) of $299."
**Field**: `part1_wtp_research.by_panel.cash_pay.van_westendorp`
**Applies to**: 600 simulated cash-pay consumers.
**Caveat**: Measures acceptability, not demand; no competitive frame. Unlike the payer panel, all four cash-pay statistics are data-identified (`identified` all `true`) — this claim can be made in full for the cash-pay panel only.

**Claim**: "The payer-panel conjoint's revenue-maximizing price is $1,699/month — this is a ceiling, not a recommendation."
**Field**: `part1_wtp_research.by_panel.payer.conjoint.revenue_max_price` (also mirrored at `part1_wtp_research.conjoint_revenue_max_price_payer_panel`)
**Applies to**: 400 simulated payer decision-makers, static demand curve at one point in time, competitive frame against real incumbent WAC.
**Caveat**: Assumes a fixed patient pool; says nothing about volume response to price. See Part 5 for why this differs from the recommended price (there isn't one — see below).

**Claim**: "The cash-pay-panel conjoint's revenue-maximizing price is $849/month."
**Field**: `part1_wtp_research.by_panel.cash_pay.conjoint.revenue_max_price`
**Applies to**: 600 simulated cash-pay consumers.
**Caveat**: Same ceiling caveat as above.

**Claim**: "Coverage tier is the single most important conjoint attribute for the payer panel, at 35.7% relative importance, ahead of price at 28.5%."
**Field**: `part1_wtp_research.by_panel.payer.conjoint.attribute_importance_pct`
**Applies to**: 400 simulated payer decision-makers.
**Caveat**: None beyond the general synthetic-conjoint caveats below.

**Claim**: "Price is the single most important conjoint attribute for the cash-pay panel, at 49.4% relative importance."
**Field**: `part1_wtp_research.by_panel.cash_pay.conjoint.attribute_importance_pct`
**Applies to**: 600 simulated cash-pay consumers.
**Caveat**: None beyond the general synthetic-conjoint caveats below.

**Claim**: "The payer panel's willingness to pay for one additional percentage point of weight-loss efficacy is $61.18/month; the cash-pay panel's is $21.28/month."
**Field**: `part1_wtp_research.by_panel.payer.conjoint.wtp_per_percentage_point_efficacy_usd`, `...cash_pay...`
**Applies to**: Respective panels, derived from each panel's own fitted conjoint coefficients.
**Caveat**: Ratio of two estimated coefficients; inherits their estimation uncertainty.

**Claim**: "The payer-panel and cash-pay-panel prices run systematically higher for the payer panel at every data-identified method (Gabor-Granger, Van Westendorp IPP/PME, conjoint), by a consistent ~1.9-2.0x margin."
**Field**: `part1_wtp_research.by_panel` (compare `payer.*` vs. `cash_pay.*` throughout)
**Applies to**: Both panels; Van Westendorp comparison excludes PMC/OPP (not data-identified for the payer panel — see above).
**Caveat**: Do NOT claim this ~2x consistency reflects independently-modeled real payer-vs-cash-pay valuation differences — it does not. It is the product of four separately-set parameters (payer/cash reservation-price anchors, ratio 1.85; payer/cash sigma, 0.22 vs. 0.35; conjoint price-sensitivity multipliers, ratio 2.33) compounding by coincidence, not tuned to any target ratio or sourced from a real payer-vs-cash-pay WTP study (none was found). See README.md "Why the panels diverge, and why that is the point" for the full disclosure. This is the intended reading per this project's own methodology note (`part1_wtp_research.methodology_note`) — do not present this as a "reconciled" single WTP estimate; none exists by design.

---

## Part 2 — Longitudinal access and uptake model

**Claim**: "Of the simulated eligible cohort, 22.1% ever submit a prior authorization, 33.5% ever reach therapy, and 58.7% are ever abandoned."
**Field**: `part2_access_model.pa_funnel_pct_of_cohort`
**Applies to**: 20,000-person simulated eligible cohort (a unit-normalized sample — see scale note below).
**Caveat**: These percentages are scale-invariant; the underlying raw counts (4,413 / 6,709 / 11,746 — `part2_access_model.pa_funnel`) are cohort-scale and should not be read as national patient counts.

**Claim**: "Cumulative discontinuation is 45.6% at 12 months and 65.3% at 24 months, both inside the sourced real-world range of 30–65%."
**Field**: `part2_access_model.cumulative_discontinuation_by_horizon` (`month_12`, `month_24`)
**Applies to**: Simulated patients who reached therapy, observed for the stated tenure.
**Caveat**: The overall hazard MAGNITUDE was calibrated to this sourced range, not independently derived — disclosed in `parameters.py` and the README. Do not present as an independent validation of the hazard model.

**Claim**: "The titration-phase discontinuation hazard peaks at month 2 of therapy — this was not targeted in advance."
**Field**: `part2_access_model.peak_discontinuation_tenure_month`
**Applies to**: Simulated patients who reached therapy.
**Caveat**: The hazard's rising SHAPE across the titration window is grounded in real SURMOUNT-1 dose-response nausea data; the overall MAGNITUDE is calibrated (see above). The shape/timing finding is genuinely emergent; the level is not.

---

## Part 3 — Gross-to-net waterfall

**Claim**: "74.7% of gross sales convert to net revenue across all channels over 36 months."
**Field**: `part3_gtn_waterfall.overall_net_to_gross_ratio_36mo`
**Applies to**: Blended commercial, Medicaid, Medicare, 340B, and cash-pay volume, 36-month simulation.
**Caveat**: None — directly computed.

**Claim**: "55.3% of list price (WAC) is lost between WAC and the realized 36-month blended net price per patient-month, combining rebates and channel mix."
**Field**: `part3_gtn_waterfall.wac_to_blended_net_compression_pct`
**Applies to**: Same as above.
**Caveat**: Combines two different effects (statutory/negotiated rebates AND the cash-pay channel's structurally lower price) — see the insurance-channel-only figure below to isolate just the rebate effect.

**Claim**: "The insurance-channel-only net price is $662.87/patient-month, within 6.4% of the SSR Health commercial benchmark of $708.33/month."
**Field**: `part3_gtn_waterfall.insurance_channel_only_net_price_per_patient_month`, `part3_gtn_waterfall.ssr_health_commercial_net_price_benchmark_monthly`
**Applies to**: Commercial, Medicaid, Medicare, and 340B volume only (excludes cash-pay).
**Caveat**: This is NOT an independent validation — do not present it as one. `parameters.py COMMERCIAL_REBATE_PCT_OF_WAC` (0.38) was calibrated specifically so this figure would land near the SSR Health benchmark; that calibration is disclosed in the parameter's own comment in `parameters.py`. A parameter tuned to hit a target and the resulting proximity to that target is a calibration working as intended, not a validation, regardless of the residual gap. The same is true of Part 2's discontinuation hazard baseline (calibrated to the sourced 30-65% range — see the claim below). This project has no independent out-of-sample validation anywhere; that is expected for a simulation, not a shortcoming. The SSR Health figure is also a March-2025 snapshot (GLP-1 net pricing moves fast).

**Claim**: "The blended net price per patient-month, properly averaged across the full 36-month window and all channels, is $468.47 — this is the correct figure to cite, not the $492.96 month-36 snapshot or any single year's average."
**Field**: `cross_part_synthesis.blended_net_price_monthly_36mo_average` (snapshot at `...blended_net_price_monthly_month36_snapshot`)
**Applies to**: Full 36-month, all-channel blended average.
**Caveat**: Explicitly the canonical figure after two prior, less careful "blended price" statements in this project's own history turned out to reference different things (a month-36 snapshot and a single year's average, respectively).

**Claim**: "The Part D Manufacturer Discount is an active, material deduction: $739,629 over 36 months, 1.92% of net revenue."
**Field**: `part3_gtn_waterfall.ira_layer_breakdown.part_d_manufacturer_discount`
**Applies to**: Medicare-channel volume, cohort-scale.
**Caveat**: Uses full 2029/2031 phase-in discount rates throughout rather than the actual year-by-year statutory phase-in schedule (a documented simplification).

**Claim**: "The IRA-created Medicare inflation rebate is correctly computed but immaterial at this horizon: $90,135 over 36 months, 0.23% of net revenue."
**Field**: `part3_gtn_waterfall.ira_layer_breakdown.medicare_inflation_rebate`
**Applies to**: Medicare-channel volume, cohort-scale.
**Caveat**: Small because WAC growth only modestly outpaces the assumed CPI-U growth rate within 3 years — a function of the assumed growth-rate gap, not of anything else.

**Claim**: "Medicare price-negotiation eligibility falls in year 9 post-approval, entirely outside this model's 3-year horizon — the eligibility year is correctly computed and unit-tested, but no negotiated price is or could be simulated."
**Field**: `part3_gtn_waterfall.ira_layer_breakdown.medicare_negotiation`
**Applies to**: N/A (mechanism does not trigger within this model).
**Caveat**: This is a deliberate scope boundary, not a gap in the arithmetic — building a negotiated-price mechanism would require sourcing the actual IRA Maximum Fair Price statutory formula, which this project does not have and declined to fabricate.

---

## Part 4 — Monte Carlo and sensitivity analysis

**Claim**: "Across 2,500 Monte Carlo iterations, 36-month net revenue has P10/P50/P90 of $32.0M / $36.8M / $41.9M."
**Field**: `part4_monte_carlo.net_revenue_distribution_36mo`
**Applies to**: 20,000-person cohort-scale simulation, six named uncertain drivers varied per documented distributions.
**Caveat**: Cohort-scale — see `normalized_per_10k_eligible.monte_carlo_net_revenue_distribution_per_10k_eligible` for the scale-invariant version. Real total uncertainty is larger than this band, since only six drivers were varied; every other parameter was held at its point estimate.

**Claim**: "The deterministic base-case net revenue estimate ($38.6M) is beaten — actual net revenue falls below it — in 66.6% of Monte Carlo draws, meaning the point estimate is more optimistic than the model's own median."
**Field**: `part4_monte_carlo.probability_below_base_case`
**Applies to**: Same 2,500-iteration distribution.
**Caveat**: This is expected behavior for a nonlinear model (base case runs every parameter at its mode simultaneously, which does not generally equal the joint distribution's median) — not evidence the base case is "wrong."

**Claim**: "Discontinuation hazard is the dominant driver of net revenue variance, at 64.7% — more than double the next driver (competitor price response, 24.8%). PA approval rate, commercial rebate depth, Medicaid coverage share, and 340B share combine for under 10%."
**Field**: `part4_monte_carlo.tornado_ranking`, `part4_monte_carlo.tornado_r_squared` (R²=0.97)
**Applies to**: Same 2,500-iteration Monte Carlo.
**Caveat**: This ranking was not decided in advance — it is a standardized-regression variance decomposition, valid because the six drivers are drawn independently.

**Claim**: "Aggressive-access and cash-pay-forward both beat the base case on total 36-month net revenue (+15.2% and +5.5% respectively) despite lower per-patient net price than premium-narrow, which loses -14.0% vs. base."
**Field**: `part4_monte_carlo.scenario_comparison_pct_delta_vs_base` (absolute dollars at `part4_monte_carlo.scenario_comparison`)
**Applies to**: Four deterministic scenarios, same 20,000-person cohort, single seed each (not Monte Carlo draws).
**Caveat**: Volume effects dominate margin in this specific model construction; this is not a general claim about pricing strategy outside this model's structure.

---

## Part 5 — Price optimization

**Claim**: "Sweeping launch price with volume responding via the payer panel's own conjoint preference share, 36-month net revenue peaks at $1,900/month — a constant-access net-revenue-maximizing price, NOT a launch-price recommendation."
**Field**: `part5_price_optimization.net_revenue_max_price_constant_access_monthly`, full caveat at `part5_price_optimization.constant_access_caveat`
**Applies to**: 20,000-person cohort-scale simulation, 33-point price sweep, single seed per point.
**Caveat**: Holds payer PA approval and coverage/formulary behavior exactly constant at every price tested — models only a demand-side preference effect, not the supply-side access response (payers becoming more restrictive at higher asks) that Part 4's scenario comparison shows actually matters. No citable, quantifiable price-to-restrictiveness relationship was found to model that response, and none was invented. This is why the figure can exceed the $1,699 conjoint ceiling in a way real payer behavior likely would not allow unchecked.

**Claim**: "The constant-access net-revenue peak was verified as a genuine interior maximum, not a truncated sweep — net revenue was checked well past $1,900 (through $2,300) and confirmed to decline."
**Field**: `part5_price_optimization.sweep` (inspect the full 33-point series)
**Applies to**: Same sweep.
**Caveat**: None — this was an active verification step during development (an earlier, narrower sweep range did produce a truncation artifact, caught and fixed before being reported).

---

## Cross-part synthesis

**Claim**: "The top variance driver identified by Part 4 is discontinuation hazard, at 64.7% of variance — the single most consequential finding this project produced was not decided in advance."
**Field**: `cross_part_synthesis.top_variance_driver`, `cross_part_synthesis.top_variance_driver_share_pct`
**Applies to**: Full pipeline, 2,500-iteration Monte Carlo.
**Caveat**: See Part 4 caveats above.

---

## Per-10,000-eligible normalized figures (use these for scale-invariant comparisons)

**Claim**: "Per 10,000 eligible individuals: 2,207 submit a PA, 3,355 ever reach therapy, 5,873 are ever abandoned; 36-month gross sales are $25.8M and net revenue is $19.3M."
**Field**: `normalized_per_10k_eligible.pa_funnel_per_10k_eligible`, `normalized_per_10k_eligible.gtn_36mo_per_10k_eligible`
**Applies to**: Any cohort size, rescaled to a fixed reference population of 10,000 eligible individuals.
**Caveat**: This is a normalization for comparability, not a market-size estimate — see "Claims I must NOT make."

---

## Claims I must NOT make

- **Any absolute national market-revenue figure.** This project's 20,000-person cohort is a unit-normalized simulation sample for tracing state-transition mechanics, not a market-size forecast. "$X nationally" or "N patients nationally will use this drug" is not supported by anything in this project, at any scale — not the raw cohort figures, not the per-10,000 normalized figures either. The per-10k figures exist for comparability across different cohort-size choices, not as a market estimate.
- **That this is real fielded research.** Every respondent, patient, and choice in this pipeline is synthetic, generated from cited real-world anchors. There is no fielded survey and no real claims data anywhere in this project.
- **That the three WTP methods (Gabor-Granger, Van Westendorp, conjoint) "reconcile" to a single number.** They do not, by design — see Part 1 above. Do not average them or present one as "the" willingness-to-pay estimate.
- **That Medicare drug price negotiation has any modeled price impact.** It does not — see Part 3's IRA breakdown above. The eligibility year is real; no negotiated price exists anywhere in this codebase, and Fix 4 explicitly declined to build one rather than fabricate it.
- **That the $1,900 Part 5 figure is a launch-price recommendation.** It is a constant-access net-revenue-maximizing price under a specific, disclosed, limited price-response mechanism — see Part 5 above.
- **That $1,049 (the base pipeline price) equals either the payer-panel conjoint ceiling ($1,699) or the Part 5 constant-access price ($1,900), or was derived from Part 1's WTP research at all.** $1,049 is a competitive-parity price (~1% below Zepbound's real WAC); all three are different, precisely defined numbers — see `part1_wtp_research.base_pipeline_price_note`.
- **That the ~1.9-2.0x payer-vs-cash-pay ratio reflects independently-modeled or sourced real payer psychology.** It is the coincidental product of four separately-set construction parameters (anchors, sigmas, conjoint price-sensitivity multipliers) — see the Part 1 divergence claim above and README.md for the full disclosure.
- **A payer-panel Van Westendorp PMC, OPP, or "acceptable range."** Not data-identified for the payer panel — see `part1_wtp_research.by_panel.payer.van_westendorp.identified`.
- **That the Monte Carlo's P10–P90 band captures total uncertainty.** It captures uncertainty in six named drivers only; every other parameter in the model is held at its point estimate.
- **That the discontinuation hazard's 12-month/24-month magnitude is an independent finding.** It was calibrated to match a sourced real-world range, disclosed as such — only the titration-phase timing/shape is a genuinely emergent, untargeted result.
- **That the IRA Part D Manufacturer Discount uses the real year-by-year statutory phase-in schedule.** It uses flat, full 2029/2031-endpoint rates throughout — a documented simplification.
- **That the Medicaid state-coverage share (13/50) is population-weighted.** It's a simple state-count proxy, and — because California, a large Medicaid population, is among the states that dropped coverage in 2025 — probably an overestimate of population-weighted access.
