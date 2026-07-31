"""
Parameters for the GLP-1 launch pricing case study.

Every parameter below is either:
  (a) grounded in a cited public source, with URL and access date, or
  (b) explicitly marked ASSUMPTION when no public source exists.

This module is the single place every assumption lives. Nothing in src/
should hardcode a number that belongs here. Sections are added part by
part, in the order the model is built (Part 1 WTP research first).
"""

# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------
# Logged into outputs/results.json on every run so results can be checked
# for exact reproducibility.
RANDOM_SEED = 20260729

# ===========================================================================
# PART 1 — WTP RESEARCH
# ===========================================================================

# ---------------------------------------------------------------------------
# Real-market price anchors
# ---------------------------------------------------------------------------

# Zepbound (tirzepatide) launch list price (WAC), per 28-day pen supply.
# This is the manufacturer WAC Lilly set at FDA approval/launch and remains
# the standard list-price anchor for the branded pen. Lilly has since added
# a separate, lower-priced self-pay VIAL channel (see CASH_PAY_ZEPBOUND_*
# below) — that is a distinct SKU and price, not a change to this WAC.
# Source: Fierce Pharma, "With FDA approval, Eli Lilly's weight loss drug
# Zepbound arrives to challenge Novo Nordisk"
# https://www.fiercepharma.com/pharma/fda-approval-eli-lillys-weight-loss-drug-zepbound-has-arrived
# (accessed 2026-07-29) — reports a launch list price of $1,059.87/month,
# approximately 20% below Novo Nordisk's Wegovy list price at the time.
WAC_ZEPBOUND_MONTHLY = 1059.87

# Wegovy (semaglutide) WAC, flat across maintenance doses.
# Source: Novo Nordisk press release via PR Newswire, "Novo Nordisk
# announces significant reduction in US list price for Wegovy, Ozempic,
# and Rybelsus (semaglutide medicines)"
# https://www.prnewswire.com/news-releases/novo-nordisk-announces-significant-reduction-in-us-list-price-for-wegovy-ozempic-and-rybelsus-semaglutide-medicines-building-on-continued-efforts-to-expand-access-302695705.html
# (accessed 2026-07-29)
WAC_WEGOVY_MONTHLY = 1349.02

# Estimated commercial net price (post-rebate) for GLP-1 obesity therapies.
# SSR Health tracks realized net price from manufacturer financial
# disclosures (net sales / units sold), not a list-price estimate.
# Source: SSR Health data AS OF MARCH 2025, cited in Han et al., "Affordable
# access to GLP-1 obesity medications: strategies to guide market action
# and policy solutions in the US," Journal of Comparative Effectiveness
# Research (2025). https://pmc.ncbi.nlm.nih.gov/articles/PMC12403326/
# (accessed 2026-07-29). Reports an annual net price range of $8,000-$9,000.
# NOTE ON CURRENCY OF THIS FIGURE: GLP-1 net pricing has moved fast since
# March 2025 (see the Wegovy WAC cut and self-pay price cuts below, both
# later in 2025). Treat this as a March-2025 snapshot, not a live number.
NET_PRICE_GLP1_OBESITY_ANNUAL_SSR_MARCH2025 = 8500.00  # midpoint of $8,000-$9,000
NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025 = round(
    NET_PRICE_GLP1_OBESITY_ANNUAL_SSR_MARCH2025 / 12, 2
)

# Zepbound self-pay (cash) vial pricing via LillyDirect, by dose.
# Source: Eli Lilly, official "Zepbound Cost Information" pricing page
# https://pricinginfo.lilly.com/zepbound (accessed 2026-07-29)
CASH_PAY_ZEPBOUND_LOW_MONTHLY = 299.00   # 2.5 mg / 5 mg starter doses
CASH_PAY_ZEPBOUND_HIGH_MONTHLY = 499.00  # 12.5 mg / 15 mg maintenance doses

# Wegovy self-pay (cash) pricing via NovoCare Pharmacy.
# Source: Novo Nordisk press release via PR Newswire, "Novo Nordisk launches
# introductory self-pay offer for Wegovy and Ozempic for $199 per month"
# https://www.prnewswire.com/news-releases/novo-nordisk-launches-introductory-self-pay-offer-for-wegovy-and-ozempic-for-199-per-month-302617100.html
# (accessed 2026-07-29)
CASH_PAY_WEGOVY_INTRO_MONTHLY = 199.00     # new-patient intro rate through 2026-03-31
CASH_PAY_WEGOVY_STANDARD_MONTHLY = 349.00  # existing self-pay patients, effective 2025-11-17

# ASSUMPTION: cash-pay reservation-price anchor blends the real self-pay
# program prices above (mean of the Zepbound self-pay dose range and the
# Wegovy standard self-pay rate; the time-limited $199 intro rate is
# excluded as a promotional rather than steady-state price). Each input is
# sourced above; the choice of blend is analyst judgment.
CASH_PAY_RESERVATION_ANCHOR_MONTHLY = round(
    (CASH_PAY_ZEPBOUND_LOW_MONTHLY + CASH_PAY_ZEPBOUND_HIGH_MONTHLY + CASH_PAY_WEGOVY_STANDARD_MONTHLY) / 3,
    2,
)

# ---------------------------------------------------------------------------
# Clinical efficacy anchors (mean % body weight reduction)
# ---------------------------------------------------------------------------

# Tirzepatide (Zepbound/Mounjaro) mean percent body weight reduction at 72
# weeks, head-to-head vs semaglutide.
# Source: SURMOUNT-5 trial, reported via American College of Cardiology
# journal scan, "SURMOUNT-5: Greater Loss of Weight, Waist Circumference
# With Tirzepatide Than Semaglutide"
# https://www.acc.org/Latest-in-Cardiology/Journal-Scans/2025/07/10/09/09/SURMOUNT-5
# (accessed 2026-07-29)
EFFICACY_TIRZEPATIDE_PCT_WEIGHT_LOSS = 0.202  # -20.2% at 72 weeks, SURMOUNT-5

# Semaglutide (Wegovy) mean percent body weight reduction at 72 weeks,
# same head-to-head trial (comparator arm).
# Source: same as above, SURMOUNT-5 / ACC journal scan.
EFFICACY_SEMAGLUTIDE_PCT_WEIGHT_LOSS = 0.137  # -13.7% at 72 weeks, SURMOUNT-5

# ASSUMPTION — no public source exists because this is a hypothetical
# next-generation product. Modeled as a modest efficacy step-up over the
# best-in-class real incumbent (tirzepatide), consistent with how a
# differentiated launch would be pitched to payers. Tested in sensitivity.
EFFICACY_NEXTGEN_PCT_WEIGHT_LOSS = 0.24  # -24% mean weight loss, ASSUMPTION

# GI tolerability (nausea incidence), used to parameterize the conjoint
# "tolerability profile" attribute levels.
# Source: network meta-analysis of GI adverse events in GLP-1 receptor
# agonists for obesity/overweight, PMC12532569
# https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12532569/ (accessed
# 2026-07-29); SURMOUNT-1 nausea range as reported in that meta-analysis
# and companion trial coverage; STEP 1 nausea incidence as reported in
# NEJM STEP 1 trial coverage.
GI_NAUSEA_INCIDENCE_TIRZEPATIDE = 0.285  # midpoint of 24-33% range, SURMOUNT-1
GI_NAUSEA_INCIDENCE_SEMAGLUTIDE = 0.44   # STEP 1, vs 16% placebo
GI_NAUSEA_INCIDENCE_PLACEBO = 0.16       # STEP 1 placebo arm

# ASSUMPTION — hypothetical next-gen product tolerability. Modeled as
# modestly better than tirzepatide (a plausible differentiation claim for a
# next-gen entrant), not derived from any trial. Tested in sensitivity.
GI_NAUSEA_INCIDENCE_NEXTGEN = 0.22  # ASSUMPTION

# ---------------------------------------------------------------------------
# Payer coverage behavior (informs payer-panel reservation prices)
# ---------------------------------------------------------------------------

# Share of large commercial employers covering GLP-1s for a weight-loss
# indication, by employer size.
# Source: KFF 2025 Employer Health Benefits Survey, cited in Peterson-KFF
# Health System Tracker, "Perspectives from employers on the costs and
# issues associated with covering GLP-1 agonists for weight loss"
# https://www.healthsystemtracker.org/brief/perspectives-from-employers-on-the-costs-and-issues-associated-with-covering-glp-1-agonists-for-weight-loss/
# (accessed 2026-07-29)
EMPLOYER_COVERAGE_RATE_200PLUS = 0.19    # firms with 200+ workers
EMPLOYER_COVERAGE_RATE_5000PLUS = 0.43   # firms with 5,000+ workers

# ASSUMPTION: reservation-price multiplier for the 5,000+-worker payer
# segment, reflecting that employers who already cover GLP-1s at more than
# double the rate of smaller firms (43% vs 19%, sourced above) plausibly
# also tolerate a higher net price for formulary placement. The direction
# is grounded in the coverage-rate gap; the specific multiplier is analyst
# judgment, tested in sensitivity.
PAYER_LARGE_EMPLOYER_RESERVATION_MULT = 1.10

# ---------------------------------------------------------------------------
# Synthetic respondent panel design
# ASSUMPTION for all of the below: these are study-design choices (panel
# size, segment mix, reservation-price dispersion), not empirical facts.
# They govern simulation precision and heterogeneity; the underlying price
# and efficacy anchors they are centered on are sourced above.
# ---------------------------------------------------------------------------
N_RESPONDENTS_PAYER = 400          # simulated payer P&T / formulary decision-makers
N_RESPONDENTS_CASH_PAY = 600       # simulated cash-pay / self-pay consumers

# Reservation-price dispersion (lognormal sigma) around each segment's
# anchor price. Higher sigma = more heterogeneous willingness to pay.
RESERVATION_PRICE_SIGMA_PAYER = 0.22
RESERVATION_PRICE_SIGMA_CASH_PAY = 0.35

# Share of the simulated payer panel assigned to the 5,000+-worker segment
# vs the 200-4,999-worker segment. ASSUMPTION — a panel-composition choice,
# not an empirical population share.
PAYER_PANEL_SHARE_LARGE_EMPLOYER = 0.35

# ---------------------------------------------------------------------------
# Gabor-Granger price ladder
# ASSUMPTION for the specific ladder points (a study-design choice), but the
# range is anchored to the real observed price range for this drug class:
# from the lowest real cash-pay entry point to above WAC, so the ladder can
# capture both floor and ceiling rejection.
# ---------------------------------------------------------------------------
GABOR_GRANGER_PRICE_LADDER = [199, 299, 399, 499, 599, 699, 849, 999, 1149, 1349, 1499]

# Gabor-Granger asks respondents to accept/reject a sequence of prices for a
# single product with no competitive frame of reference. Real responses are
# noisy, not a deterministic cliff at the "true" reservation price, so
# acceptance is modeled as a logistic function of (price - reservation
# price). ASSUMPTION: this logistic scale (steepness) is analyst judgment.
GABOR_GRANGER_LOGISTIC_SCALE = 120.0

# ---------------------------------------------------------------------------
# Van Westendorp PSM threshold multipliers
# ASSUMPTION: these multipliers translate each respondent's single latent
# reservation price into the four PSM question responses (too cheap, cheap,
# expensive, too expensive). No published universal ratio exists, so these
# are calibrated to produce a plausible, ordered spread around the
# reservation price, then perturbed with respondent-level noise.
# ---------------------------------------------------------------------------
VW_TOO_CHEAP_MULT = 0.35
VW_CHEAP_MULT = 0.65
VW_EXPENSIVE_MULT = 1.25
VW_TOO_EXPENSIVE_MULT = 1.75
VW_MULT_NOISE_SIGMA = 0.08  # per-respondent multiplicative noise, ASSUMPTION

# ---------------------------------------------------------------------------
# Conjoint / discrete choice attributes, levels, and data-generating utilities
# ---------------------------------------------------------------------------
CONJOINT_PRICE_LEVELS = [399, 699, 999, 1349]  # monthly, spans cash-pay to WAC

# Mean weight-loss levels, anchored to real trial results for the two real
# incumbents plus the hypothetical next-gen product (all defined above).
CONJOINT_EFFICACY_LEVELS = [
    EFFICACY_SEMAGLUTIDE_PCT_WEIGHT_LOSS,   # 0.137, sourced
    EFFICACY_TIRZEPATIDE_PCT_WEIGHT_LOSS,   # 0.202, sourced
    EFFICACY_NEXTGEN_PCT_WEIGHT_LOSS,       # 0.24, ASSUMPTION
]

CONJOINT_DOSING_LEVELS = ["weekly_injection", "daily_oral"]
# ASSUMPTION: "daily_oral" as a route is directionally real (Lilly and Novo
# both have oral GLP-1 products/candidates in this class, e.g. oral
# semaglutide (Rybelsus), orforglipron), but no next-gen product exists to
# anchor a specific oral-route price/efficacy tradeoff to. Included so the
# conjoint can estimate a route part-worth.

CONJOINT_TOLERABILITY_LEVELS = ["standard_GI_tolerability", "improved_GI_tolerability"]
# Tied to the GI_NAUSEA_INCIDENCE_* anchors above.

CONJOINT_COVERAGE_LEVELS = ["preferred_formulary", "non_preferred_PA_required", "cash_pay_only"]
# ASSUMPTION: standard commercial formulary-tier taxonomy. No single public
# source ties a specific dollar copay to each tier for this drug class, so
# coverage tier is treated as a categorical attribute whose utility (not a
# dollar value) the conjoint estimates directly.

# True (data-generating) part-worth utilities used to simulate synthetic
# conjoint choices. ALL ASSUMPTION — this is the ground truth deliberately
# hidden from the MNL estimator, so fitting the model against simulated
# choices is a real (if synthetic) recovery exercise rather than a
# tautology. Signs and rough relative magnitudes follow health-outcomes
# research convention (price and worse tolerability are disutilities;
# efficacy, better tolerability, and better coverage are utilities); the
# exact numbers are analyst judgment, tested in sensitivity.
CONJOINT_TRUE_UTIL_PRICE_PER_100USD = -0.14        # disutility per $100 monthly price
CONJOINT_TRUE_UTIL_EFFICACY_PER_PCT = 4.2           # utility per 1.0 (100pp) weight loss
CONJOINT_TRUE_UTIL_DAILY_ORAL = -0.15               # vs weekly injection (route friction)
CONJOINT_TRUE_UTIL_IMPROVED_TOLERABILITY = 0.35
CONJOINT_TRUE_UTIL_NON_PREFERRED_PA = -0.55         # vs preferred formulary
CONJOINT_TRUE_UTIL_CASH_PAY_ONLY = -1.10            # vs preferred formulary

# ASSUMPTION: price sensitivity differs by respondent segment because
# payer decision-makers are not spending their own money and cash-pay
# consumers are, a standard finding in health-benefits research directionally,
# though these specific multipliers are analyst judgment applied to the
# base price part-worth above.
CONJOINT_PRICE_SENSITIVITY_MULT_PAYER = 0.6
CONJOINT_PRICE_SENSITIVITY_MULT_CASHPAY = 1.4

CONJOINT_CHOICE_NOISE_SCALE = 1.0  # Gumbel scale for simulated choices (McFadden logit), ASSUMPTION

N_CONJOINT_TASKS_PER_RESPONDENT = 8
N_CONJOINT_ALTERNATIVES_PER_TASK = 3

# ---------------------------------------------------------------------------
# Competitor profiles for share-of-preference simulation
# Real incumbents at their real (sourced) WAC and real (sourced) efficacy;
# the hypothetical next-gen product's own price is swept across a range to
# produce the price-share response curve.
# ---------------------------------------------------------------------------
COMPETITOR_PROFILES = {
    "tirzepatide_incumbent": {
        "price": WAC_ZEPBOUND_MONTHLY,
        "efficacy": EFFICACY_TIRZEPATIDE_PCT_WEIGHT_LOSS,
        "dosing": "weekly_injection",
        "tolerability": "standard_GI_tolerability",
        "coverage": "non_preferred_PA_required",
    },
    "semaglutide_incumbent": {
        "price": WAC_WEGOVY_MONTHLY,
        "efficacy": EFFICACY_SEMAGLUTIDE_PCT_WEIGHT_LOSS,
        "dosing": "weekly_injection",
        "tolerability": "standard_GI_tolerability",
        "coverage": "non_preferred_PA_required",
    },
    "cash_pay_generic_compounded": {
        # ASSUMPTION: no public WAC exists for compounded GLP-1 products;
        # this is a stylized cheap / lower-efficacy / cash-only competitor
        # representing the compounding-pharmacy channel in the choice set.
        "price": 199.0,
        "efficacy": 0.12,
        "dosing": "weekly_injection",
        "tolerability": "standard_GI_tolerability",
        "coverage": "cash_pay_only",
    },
}

# For the price-share response curve. Range widened from an earlier 399-1549
# version after the by-panel conjoint fit (Fix 1) showed the payer panel's
# true revenue-maximizing price falls near $1,720 — well outside that
# original ceiling, so the curve was reporting a truncated boundary value,
# not a genuine interior maximum. Verified this range is wide enough for
# BOTH panels by checking the revenue index actually turns over and starts
# declining before the sweep's upper end, for each panel, not just assumed.
NEXTGEN_PRICE_SWEEP = list(range(399, 2550, 50))

# ===========================================================================
# PART 2 — LONGITUDINAL ACCESS AND UPTAKE MODEL
# ===========================================================================

N_MONTHS = 36

# ---------------------------------------------------------------------------
# Synthetic eligible cohort
# ---------------------------------------------------------------------------
# ASSUMPTION: cohort size represents a synthetic sample of simulated
# individuals who become eligible AND treatment-seeking/aware of this
# specific next-gen product over the 36-month launch window — not the
# entire ~104M-adult US obesity population implied by OBESITY_PREVALENCE_
# US_ADULTS below. This is a study-design choice for computational
# tractability and to trace state-transition MECHANICS (PA abandonment,
# titration-phase discontinuation) cleanly; it is not a market-size
# forecast. Absolute national volume is out of scope for Part 2 — flagged
# in README "What this model does not do."
N_ELIGIBLE_COHORT = 20000

# US adult obesity prevalence (BMI >= 30), age-adjusted.
# Source: CDC/NCHS Data Brief No. 508, "Obesity and Severe Obesity
# Prevalence in Adults: United States, August 2021-August 2023"
# https://www.cdc.gov/nchs/products/databriefs/db508.htm (accessed 2026-07-29)
OBESITY_PREVALENCE_US_ADULTS = 0.403
SEVERE_OBESITY_PREVALENCE_US_ADULTS = 0.094  # BMI >= 40, class 3, all US adults

# BMI class mix within the simulated eligible cohort (class 1: 30-<35,
# class 2: 35-<40, class 3: 40+). ASSUMPTION for the specific three-way
# split — the NCHS brief above reports overall and severe-obesity
# prevalence but not the full three-class breakdown — calibrated so the
# class-3 share matches the sourced 9.4% of ALL adults once renormalized
# within the obese population (9.4% / 40.3% ~= 23%).
BMI_CLASS_MIX = {"class1_30_35": 0.53, "class2_35_40": 0.24, "class3_40plus": 0.23}

# Comorbidity prevalence among adults with obesity.
# NOTE ON SOURCE STRENGTH: T2D and cardiovascular prevalence below are
# drawn from a single tertiary-care hospital case series, not a nationally
# representative sample, which likely overstates prevalence in the general
# obese population through referral/selection bias. Shaded down from the
# reported figures and used as ASSUMPTION-informed-by-literature rather
# than a population-representative statistic. Tested in sensitivity.
# Source: "Burden of Obesity in Adults at a Tertiary Care Hospital,"
# PMC12186711 https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12186711/
# (accessed 2026-07-29) — reports T2D 32.3%, coronary artery disease 58.4%,
# hypertension 52.3% among obese patients at that hospital.
COMORBIDITY_PREVALENCE_T2D = 0.28              # shaded down from the 32.3% hospital figure
COMORBIDITY_PREVALENCE_CARDIOVASCULAR = 0.30   # shaded down from the 58.4% hospital figure

# Obstructive sleep apnea prevalence among adults with obesity (BMI>=30).
# Source: "Obesity, obstructive sleep apnea and type 2 diabetes mellitus:
# Epidemiology and pathophysiologic insights," PMC6112821
# https://pmc.ncbi.nlm.nih.gov/articles/PMC6112821/ (accessed 2026-07-29)
# — reports "more than 40%" of BMI>=30 patients have OSA. Shaded down
# slightly for a conservative population-level estimate.
COMORBIDITY_PREVALENCE_SLEEP_APNEA = 0.38

# ---------------------------------------------------------------------------
# Payer mix
# ---------------------------------------------------------------------------
# Payer-type distribution approximating the cohort's insurance mix.
# Source: KFF, "Employer-Sponsored Health Insurance 101" (ESI 60.0% of the
# under-65 population as of March 2025)
# https://www.kff.org/health-costs/health-policy-101-employer-sponsored-health-insurance/
# and KFF, "Key Facts about the Uninsured Population" (uninsured rate 9.5%
# among ages 0-64, 2023) https://www.kff.org/uninsured/key-facts-about-the-uninsured-population/
# (both accessed 2026-07-29); Medicaid (~1 in 5) and Medicare (~15% of the
# total population) shares per the same KFF coverage-distribution summary.
# ASSUMPTION: the four raw shares (60.0 / ~20 / ~15 / 9.5) sum to ~104.5%
# in the source data because the categories are not perfectly mutually
# exclusive (e.g. dual-eligibles); proportionally renormalized to sum to
# 100% for use as a clean categorical draw. The renormalization method is
# analyst judgment.
PAYER_MIX_COMMERCIAL = 0.57
PAYER_MIX_MEDICAID = 0.19
PAYER_MIX_MEDICARE = 0.14
PAYER_MIX_UNINSURED_CASH = 0.10

# Share of the simulated commercial-insured population at a 5,000+-worker
# employer vs a 200-4,999-worker employer, used with the Part 1
# EMPLOYER_COVERAGE_RATE_* rates to determine whether a given commercially
# insured simulated patient's plan covers this drug class for weight loss
# at all. ASSUMPTION — a population-composition choice, distinct from the
# Part 1 survey-PANEL composition (PAYER_PANEL_SHARE_LARGE_EMPLOYER), which
# governs a different simulated object (WTP respondents, not this cohort).
POPULATION_SHARE_LARGE_EMPLOYER_5000PLUS = 0.35

# Share of US states whose Medicaid program covers GLP-1s for the obesity
# indication under fee-for-service, as of the most recent count.
# Source: KFF, "Medicaid Coverage of and Spending on GLP-1s"
# https://www.kff.org/medicaid/medicaid-coverage-of-and-spending-on-glp-1s/
# (accessed 2026-07-29) — 13 of 50 states covered obesity-indication GLP-1s
# under Medicaid FFS as of January 2026, down from 16 states in 2025 (KFF
# describes this as a fast-moving, budget-driven policy area — treat as a
# January-2026 snapshot, not stable).
# ASSUMPTION: using the simple STATE-COUNT share (13/50) as a proxy for the
# POPULATION-weighted share of Medicaid enrollees with coverage is a
# simplification, and probably an OVERESTIMATE — California, one of the
# largest state Medicaid populations, is among the four states that
# dropped coverage in 2025 (per the same KFF source), so population-
# weighted access is likely lower than the state-count share used here.
# Flagged as a limitation in README.md; not corrected for here because no
# public population-weighted figure was found.
MEDICAID_STATE_COVERAGE_SHARE = 13 / 50

# Medicare Part D statutorily excludes drugs used for weight loss, with a
# coverage pathway only when the product carries a separate, non-weight-
# loss approved indication (the "carve-out"). Modeled here via the real
# precedent: semaglutide (Wegovy) was approved by the FDA on 2024-03-08 to
# reduce cardiovascular death/heart attack/stroke risk in adults with
# established cardiovascular disease and obesity/overweight, which is NOT
# a weight-loss indication and therefore is Part-D-payable. The
# hypothetical next-gen product is modeled as following the same
# regulatory path: Medicare beneficiaries in the cohort can only access it
# through Part D if they carry the COMORBIDITY_PREVALENCE_CARDIOVASCULAR
# flag (i.e., have the qualifying CV disease); Medicare beneficiaries
# without it have NO Part D pathway at all (not even a deniable PA) and can
# only reach therapy via cash-pay.
# Sources: HHS ASPE, "Medicare Coverage of Anti-Obesity Medications"
# https://aspe.hhs.gov/sites/default/files/documents/127bd5b3347b34be31ac5c6b5ed30e6a/medicare-coverage-anti-obesity-meds.pdf
# (statutory exclusion mechanism); Novo Nordisk press release via PR
# Newswire, "Wegovy receives FDA approval for cardiovascular risk reduction
# in adults with known heart disease and overweight or obesity"
# https://www.prnewswire.com/news-releases/wegovy-receives-fda-approval-for-cardiovascular-risk-reduction-in-adults-with-known-heart-disease-and-overweight-or-obesity-302084454.html
# (CV carve-out precedent) (both accessed 2026-07-29).
# No additional parameter needed here — the logic above is implemented
# directly in access_model.py using COMORBIDITY_PREVALENCE_CARDIOVASCULAR.

# ASSUMPTION: share of PRESCRIBED patients with no insurance pathway at all
# (Medicare-excluded, Medicaid-non-covering-state, commercial-non-covering
# employer, or uninsured) who proceed via self-pay rather than abandoning
# immediately. Directionally motivated by the real, growing cash-pay/DTC
# channel documented in Part 1 (CASH_PAY_ZEPBOUND_*, CASH_PAY_WEGOVY_*
# sources), but no public source gives this specific conversion rate.
CASH_PAY_UPTAKE_SHARE_AMONG_UNCOVERED = 0.30

# ---------------------------------------------------------------------------
# Prior authorization process
# ---------------------------------------------------------------------------
PA_SUBMISSION_RATE = 0.95
# ASSUMPTION, informed by direction (not the exact rate): JAMA, "Medicare
# Part D Coverage and Costs for Glucagon-Like Peptide-1 Receptor Agonists"
# (Sept 2025) reports PA requirement for diabetes-indication GLP-1s rose
# from <=5% of Part D beneficiaries pre-2024 to ~100% by 2025 (found via
# search summary; the original article was not independently fetched —
# accessed 2026-07-29). Applied here as a near-universal PA requirement for
# a heavily utilization-managed drug class.

PA_FIRST_SUBMISSION_APPROVAL_RATE = 0.40
# Midpoint of a sourced but imprecise range. Sources: (1) a commercial
# claims analysis of ~840 Wegovy PA requests reporting 32% first-submission
# approval, IntuitionLabs, "GLP-1 Market Access: PBM Prior Auth & First-
# Fill Metrics" https://intuitionlabs.ai/articles/glp-1-pbm-market-access-prior-authorization-benchmarks
# (accessed 2026-07-29); (2) a self-reported physician time-survey study
# cited in the same literature sweep, reporting 48% approval for
# weight-loss GLP-1s vs 90% for diabetes GLP-1s. Both are trade/industry-
# analysis or self-report sources rather than large peer-reviewed claims
# studies — flagged as the WEAKEST-TIER "sourced" parameter in this model.
# Range tested explicitly in Part 4 sensitivity analysis.

PA_DECISION_DELAY_WEEKS = 1.0  # ~7 calendar days
# Source: CMS Interoperability and Prior Authorization Final Rule
# (CMS-0057-F), which sets a 7-calendar-day standard PA decision deadline
# (72 hours expedited) for Medicare Advantage, Medicaid managed care, CHIP,
# and ACA marketplace-issuer plans; corroborated by trade reporting of
# 5-10 business day typical commercial turnaround (accessed via search
# 2026-07-29). Modeled here as a 1-month resolution latency given the
# model's monthly time step.

PA_APPEAL_RATE = 0.115             # share of denied PA requests appealed
PA_APPEAL_OVERTURN_RATE = 0.807    # share of appeals partially/fully overturned
# Source: KFF, "Medicare Advantage Insurers Made Nearly 53 Million Prior
# Authorization Determinations in 2024"
# https://www.kff.org/medicare/medicare-advantage-insurers-made-nearly-53-million-prior-authorization-determinations-in-2024/
# (accessed 2026-07-29). NOTE: this is a Medicare-Advantage-wide statistic
# across all drug/service categories, not GLP-1-specific — applied here by
# analogy as the best available real appeal-behavior benchmark. Flagged
# ASSUMPTION-by-analogy.

PA_APPEAL_DECISION_DELAY_WEEKS = 3.0  # ASSUMPTION, appeals take materially longer than initial review

PA_ABANDONMENT_RATE_ON_FINAL_DENIAL = 0.85
# ASSUMPTION: of patients reaching a FINAL denial (either did not appeal,
# or appealed and were not overturned), the share who abandon therapy
# entirely rather than switching to self-pay. Directionally grounded in
# systematic-review evidence that PA and high cost-sharing drive high
# specialty-drug abandonment (up to 75% abandonment above $100/month cost
# sharing), JMCP systematic review, "The association between cost sharing,
# prior authorization, and specialty drug utilization"
# https://www.jmcp.org/doi/10.18553/jmcp.2023.29.5.449 (accessed
# 2026-07-29); the specific rate applied here is analyst judgment.

FILL_DELAY_WEEKS_AFTER_APPROVAL = 0.5  # ASSUMPTION, minor pharmacy-logistics delay

# ---------------------------------------------------------------------------
# Titration schedule and GI-driven discontinuation hazard
# ---------------------------------------------------------------------------
# Zepbound (tirzepatide) FDA-approved titration: 2.5mg x4wk -> 5mg x4wk ->
# 7.5mg x4wk -> 10mg x4wk -> 12.5mg x4wk -> 15mg maintenance (max reached
# ~week 21).
# Source: FDA-approved prescribing information, ZEPBOUND (tirzepatide)
# injection, https://pi.lilly.com/us/zepbound-uspi.pdf (accessed 2026-07-29)
TITRATION_MONTHS_TO_MAINTENANCE = 5  # ~21 weeks / ~5 months, Zepbound label

# Relative discontinuation-hazard multiplier for EACH of the 5 titration
# months, rather than one flat multiplier for the whole window. Shape is
# grounded in the SURMOUNT-1 dose-response nausea data underlying Part 1's
# GI_NAUSEA_INCIDENCE_TIRZEPATIDE anchor (nausea ~24% at the lower titration
# doses rising to ~33% at the highest maintenance dose — a ~1.4x relative
# climb, PMC12532569, accessed 2026-07-29): each successive titration month
# corresponds to a higher dose step per the Zepbound label schedule above,
# so the hazard multiplier rises across the window in roughly that same
# proportion (1.3 -> 1.3*1.375 ~= 1.8 from month 1 to month 5) instead of
# being flat. The exact per-month values are analyst judgment (the source
# gives the END-TO-END ratio, not 5 discrete steps); a flat multiplier was
# tried first and rejected because it front-loads discontinuations to month
# 1 by pure survivorship arithmetic (a shrinking at-risk population under a
# constant hazard always peaks at the first at-risk month), which is a
# statistical artifact, not a clinically grounded finding. This shaped
# version still does not target a predetermined peak month — access_model.py
# discovers wherever the peak actually falls from the interaction of this
# rising hazard and the shrinking at-risk population.
GI_HAZARD_MULT_BY_TITRATION_MONTH = [1.3, 1.45, 1.6, 1.7, 1.8]  # months 1-5

# Monthly discontinuation hazard — baseline and modifiers. Calibrated so
# that, combined with the titration-phase and coverage-instability
# multipliers below, cumulative 12-month discontinuation for the overall
# simulated cohort falls within the published real-world range.
# Source for the 12-month range: Medscape coverage of a real-world claims
# study, "Real-World Study Finds Over 50% Stop GLP-1s Within 1 Year"
# https://www.medscape.com/viewarticle/real-world-study-finds-over-50-stop-glp-1s-within-1-year-2025a1000obm
# (accessed 2026-07-29) — reporting 50-65% discontinuation at 1 year for
# adults without diabetes overall, and 30-50% at 1 year specifically among
# commercially insured adults without diabetes, in the same literature
# sweep. The model targets the middle of this ~30-65% combined range (this
# product is obesity-indicated, not diabetes-indicated, where
# discontinuation is far lower, ~24% at 1 year in the same sweep).
DISCONTINUATION_HAZARD_BASELINE_MONTHLY = 0.030  # ASSUMPTION, calibrated to the range above

GI_HAZARD_MULT_POOR_TOLERATOR = 1.6
# ASSUMPTION: additional hazard multiplier for the subset of simulated
# patients drawn as "poor tolerators" (see GI_NAUSEA_INCIDENCE_NEXTGEN in
# Part 1, used as each simulated patient's probability of being flagged a
# poor tolerator), applied only during the titration window, on top of
# GI_HAZARD_MULT_TITRATION_PHASE. This is what makes the titration-phase
# spike a genuine emergent property of patient heterogeneity rather than a
# uniform population-wide multiplier.

DISCONTINUATION_HAZARD_MULT_UNSTABLE_COVERAGE = 1.3
# ASSUMPTION: relative hazard multiplier for patients on cash-pay or
# PA-driven unstable coverage (higher, more volatile out-of-pocket
# exposure), directionally grounded in the same JMCP cost-sharing/
# abandonment systematic review cited above; magnitude is analyst
# judgment.

# ---------------------------------------------------------------------------
# Monthly uptake ramp (share of the not-yet-prescribed eligible cohort that
# receives a new prescription each month) — a logistic (S-curve) adoption
# ramp.
# ---------------------------------------------------------------------------
# ASSUMPTION: specialty-launch uptake curves (slow start while awareness
# and formulary placement build, then acceleration, eventual plateau as the
# addressable pool is drawn down) are well documented qualitatively for
# this drug class — e.g., Zepbound reaching approximately 6.4 million
# prescriptions in its first full launch year (Fierce Pharma reporting,
# accessed 2026-07-29, found via search summary) — but no public source
# gives a clean monthly hazard rate for a hypothetical next-gen entrant.
# The logistic-ramp shape below is calibrated to a plausible specialty-
# launch trajectory, not fit to a specific source. Tested in sensitivity.
UPTAKE_RAMP_MONTHS_TO_HALF_MAX = 9    # month at which uptake rate reaches half its ceiling
UPTAKE_RAMP_STEEPNESS = 0.45          # logistic steepness
UPTAKE_RATE_CEILING_MONTHLY = 0.09    # asymptotic monthly conversion rate of the remaining eligible pool

# ===========================================================================
# PART 3 — GROSS-TO-NET WATERFALL
# ===========================================================================

# ---------------------------------------------------------------------------
# Launch price — set at competitive parity with the real incumbent, NOT
# derived from Part 1's WTP research
# ---------------------------------------------------------------------------
# $1,049 is a competitive-parity launch price: ~1% below Zepbound's real WAC
# (WAC_ZEPBOUND_MONTHLY = $1,059.87 above), the standard "undercut the
# incumbent slightly at launch" playbook for a fast-follower entrant. It is
# an analyst-judgment starting price for Parts 2-4's base case, not an
# output of Part 1's WTP research.
#
# It does NOT come from Part 1's conjoint revenue-max price. That number
# depends on which panel runs the conjoint: the payer-panel conjoint
# revenue-max is $1,699/mo (outputs/part1_wtp_results.json,
# "by_panel.payer.conjoint.revenue_max_price") — well above this $1,049
# base case. Part 5 uses that $1,699 payer-panel ceiling directly as the
# reference point for its price-optimization sweep; it is intentionally
# NOT reconciled with this $1,049 base case. See README.md, "Key findings"
# ("Three different prices, three different jobs") for how the numbers relate.
#
# Hardcoded here (rather than read from any JSON at import time) so
# parameters.py remains the single, self-contained source of truth for
# every number the pipeline uses.
LAUNCH_WAC_MONTHLY = 1049.00

# ASSUMPTION: the next-gen product's own self-pay/direct-to-consumer price,
# separate from its insurance-channel WAC above — mirroring how Lilly and
# Novo Nordisk both price their real self-pay vial/pill channel far below
# WAC (LillyDirect Zepbound $299-499 vs WAC $1,059.87, ~28-47%; NovoCare
# Wegovy $349 vs WAC $1,349.02, ~26% — both sourced in Part 1). Set here as
# 35%, the rough midpoint of that real observed ratio range, applied to
# this product's own WAC. No source exists for what THIS hypothetical
# product's self-pay price would be — the RATIO is grounded by analogy to
# the two real products; the specific 35% is analyst judgment.
CASH_PAY_TO_WAC_RATIO = 0.35
LAUNCH_CASH_PAY_MONTHLY = round(LAUNCH_WAC_MONTHLY * CASH_PAY_TO_WAC_RATIO, 2)

# ---------------------------------------------------------------------------
# Wholesaler / distribution fees
# ---------------------------------------------------------------------------
# Source: industry-standard "prompt pay discount" of approximately 2% off
# WAC, paid by manufacturers to wholesalers/distributors for prompt payment
# terms, corroborated by distributor gross-to-net margin reporting
# (average ~2.7% off WAC for brand distribution). Found via general
# drug-channel literature (Drug Channels, AmerisourceBergen, USC Schaeffer
# background pieces), accessed 2026-07-29 — not a single regulatory number,
# but a well-established industry convention.
DISTRIBUTION_FEE_PCT_OF_WAC = 0.02

# ---------------------------------------------------------------------------
# Commercial channel
# ---------------------------------------------------------------------------
# ASSUMPTION, CALIBRATED (not independently sourced): the commercial rebate
# percentage below was chosen so that this model's blended INSURANCE-
# CHANNEL (commercial + Medicaid + Medicare, excluding cash-pay) net price
# lands in the neighborhood of the real-world SSR Health commercial net
# price benchmark for GLP-1 obesity therapies (Part 1's
# NET_PRICE_GLP1_OBESITY_MONTHLY_SSR_MARCH2025, ~$708/month) — the
# INSURANCE channel, not the blended-with-cash-pay total, is the correct
# comparison since SSR Health's figure reflects net sales on insured
# volume. This calibration methodology is disclosed explicitly here and in
# README.md, consistent with how the Part 2 discontinuation-hazard
# parameters were calibrated against a sourced target range rather than
# independently derived. gtn_waterfall.py reports the resulting blended
# insurance-channel net price so this check is verifiable, not asserted.
COMMERCIAL_REBATE_PCT_OF_WAC = 0.38

# Specialty-tier patient coinsurance before manufacturer copay assistance.
# Source: general commercial formulary reporting, specialty-tier
# coinsurance averaging ~27% (range 25-50% depending on plan), found via
# search summary of formulary-tier explainer sources, accessed 2026-07-29
# — directionally well-established but not a single primary citation.
COMMERCIAL_PATIENT_COINSURANCE_PCT = 0.27

# Manufacturer copay assistance program, modeled on the real Zepbound
# savings card structure.
# Source: multiple aggregator/specialty-pharmacy resource sites reporting
# Lilly's Zepbound savings card terms (accessed 2026-07-29): target patient
# copay $25/month for commercially insured patients with coverage; 2026
# annual program cap $1,300/year (reduced from $1,950 in 2025).
COPAY_CARD_TARGET_PATIENT_COPAY_MONTHLY = 25.00
COPAY_CARD_MAX_ANNUAL_BENEFIT = 1300.00

# WHY THIS PROGRAM IS MODELED AS COMMERCIAL-ONLY (excluding Medicaid and
# Medicare patients from manufacturer copay assistance in gtn_waterfall.py):
# federal healthcare program beneficiaries using manufacturer copay
# coupons/cards implicates the federal Anti-Kickback Statute (42 U.S.C.
# Sec. 1320a-7b(b)) — the coupon's value can be viewed as unlawful
# remuneration to induce the purchase of a federally reimbursable drug.
# Source: HHS Office of Inspector General, Special Advisory Bulletin,
# "Pharmaceutical Manufacturer Copayment Coupons" (September 2014)
# https://oig.hhs.gov/documents/special-advisory-bulletins/878/SAB_Copayment_Coupons.pdf
# (accessed 2026-07-29), which states that provision of coupons to or use
# by Medicare Part D (and other federal program) beneficiaries "implicates
# the Federal anti-kickback statute," and the companion OIG evaluation
# report, "Manufacturer Safeguards May Not Prevent Copayment Coupon Use for
# Part D Drugs" (OEI-05-12-00540), documenting that manufacturers'
# point-of-sale claims edits intended to block this do not reliably catch
# all Part D claims. In practice, manufacturers instruct pharmacies not to
# accept these coupons for Medicare/Medicaid beneficiaries; the
# lower-friction charitable-foundation pathway (manufacturer donates to an
# independent 501(c)(3) that separately assists federal-program patients)
# is a real, different mechanism this model does NOT simulate — flagged as
# a limitation in README.md.

# Copay accumulator / maximizer prevalence among commercially insured
# patients. Source: Drug Channels (Adam J. Fein), "Copay Accumulators and
# Maximizers in 2025: Popular, Profitable, and Problematic"
# https://www.drugchannels.net/2026/02/copay-accumulators-and-maximizers-in.html
# (accessed 2026-07-29). NOTE ON WHICH FIGURE IS USED: the source reports
# two different statistics — (a) payers REPRESENTING 84% of commercial
# lives have implemented at least one accumulator program (81% for
# maximizers), which measures payer program AVAILABILITY, not necessarily
# applied to any given patient's specific drug; and (b) "about four in ten
# commercially insured LIVES were enrolled in plans using" an accumulator
# or maximizer as of late 2025, a patient-level applicability figure. This
# model uses the more conservative patient-level figure (b), since it
# better answers "what share of MY patients are actually subject to this
# dynamic" than the payer-capability figure (a).
ACCUMULATOR_MAXIMIZER_PATIENT_PREVALENCE = 0.40

# ASSUMPTION: under an accumulator/maximizer plan design, manufacturer
# copay assistance does not count toward the patient's deductible/OOP
# maximum, so patients draw down the FULL annual card benefit rather than
# the card becoming redundant once they would naturally have hit their
# deductible — this is the well-documented qualitative mechanism (Health
# Affairs Forefront and JMCP primer pieces on accumulators/maximizers,
# accessed 2026-07-29), but no source gives a clean "utilization rate"
# number, so the two rates below are analyst judgment calibrated to make
# that qualitative direction show up quantitatively: patients on
# accumulator/maximizer plans draw a larger share of the annual cap than
# patients on standard plans.
COPAY_CARD_ANNUAL_CAP_UTILIZATION_ACCUMULATOR_MAXIMIZER = 0.90
COPAY_CARD_ANNUAL_CAP_UTILIZATION_STANDARD_PLAN = 0.55

# ---------------------------------------------------------------------------
# Medicaid statutory rebate (Unit Rebate Amount)
# ---------------------------------------------------------------------------
# URA = max(AMP x 0.231, AMP - Best Price), the basic rebate formula for a
# single-source/innovator drug, plus a CPI-U inflation-penalty add-on.
# Sources: 42 CFR 447.509 (URA/offset-amount calculation)
# https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.509
# and 42 CFR 447.505 (determination of Best Price)
# https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.505
# (both accessed 2026-07-29); statutory basis 42 U.S.C. 1396r-8(c).
MEDICAID_BASIC_REBATE_PCT = 0.231

# AMP (Average Manufacturer Price) as defined at 42 CFR 447.504
# https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.504
# (accessed 2026-07-29) nets out certain wholesaler/retail-community-
# pharmacy distribution discounts that WAC does not, so AMP characteristically
# runs below WAC. ASSUMPTION: the specific ratio below (no drug-specific
# public AMP exists for a hypothetical product) is a commonly cited
# industry rule-of-thumb range; the exact figure is analyst judgment.
AMP_TO_WAC_RATIO = 0.80

# ASSUMPTION: Best Price (the lowest price available to ANY commercial
# purchaser class — PBMs, GPOs, certain large payers — per 42 CFR 447.505)
# is definitionally at or below the average commercial net price, so it is
# modeled as a deeper discount off WAC than the average commercial rebate
# (COMMERCIAL_REBATE_PCT_OF_WAC above). No public Best Price exists for a
# hypothetical product; the specific gap is analyst judgment.
BEST_PRICE_DISCOUNT_PCT_OF_WAC = 0.46

# CPI-U inflation-penalty mechanism: if a drug's AMP grows faster than the
# CPI-U since its market-entry baseline period, the manufacturer owes an
# additional per-unit rebate equal to that excess growth (42 CFR 447.509).
# For a NEWLY LAUNCHED drug the baseline period is the launch quarter
# itself, so this penalty cannot bite until list price growth compounds
# past CPI-U growth in later years — it is computed here, not asserted to
# be zero or nonzero.
# CPI-U assumption: Source: US Bureau of Labor Statistics, recent 12-month
# CPI-U readings of 2.3%-2.9% (https://www.bls.gov/cpi/, accessed
# 2026-07-29); 2.5%/year used as a round long-run planning assumption.
CPI_U_ANNUAL_GROWTH_ASSUMPTION = 0.025

# ASSUMPTION: annual WAC list-price increase for this hypothetical product
# post-launch. Directionally grounded in AARP Public Policy Institute Rx
# Price Watch reporting that brand-name drug list prices have risen faster
# than CPI-U in nearly every year since 2004 (e.g., +8.4% in 2017 vs 2.1%
# CPI-U) https://www.aarp.org/press/releases/2026-02-12-rx-price-watch-report.html
# (accessed 2026-07-29), but shaded well below that historical pattern
# given the intense, current political and public scrutiny specifically on
# GLP-1 pricing (White House pricing deals, self-pay cuts documented in
# Part 1). The specific figure is analyst judgment.
ANNUAL_WAC_INCREASE_ASSUMPTION = 0.05

# ---------------------------------------------------------------------------
# 340B
# ---------------------------------------------------------------------------
# 340B ceiling price = AMP - URA (statutory basis 42 U.S.C. 256b; federal
# implementing regulation 42 CFR Part 10, Subpart B, specifically 42 CFR
# 10.10) https://www.ecfr.gov/current/title-42/chapter-I/subchapter-A/part-10/subpart-B
# (accessed 2026-07-29).
# Share of volume flowing through 340B covered entities: Source: HRSA 2025
# 340B covered-entity purchase data and Avalere Health reporting, placing
# 340B purchases at roughly 7-9% of the total US outpatient drug market
# (~$81-100B of a ~$901B-$1.1T market), https://www.hrsa.gov/opa/updates/2025-340b-covered-entity-purchases
# (accessed 2026-07-29). This is a MARKET-WIDE average, not GLP-1-specific
# or specific to this hypothetical product — applied here as the best
# available proxy, flagged ASSUMPTION-by-analogy.
SHARE_OF_VOLUME_340B = 0.08

# ---------------------------------------------------------------------------
# Returns, chargebacks, and other deductions
# ---------------------------------------------------------------------------
# ASSUMPTION - no public source found for a GLP-1-specific or
# specialty-drug-specific rate. Applied as a small, generic catch-all
# deduction covering product returns, wholesaler chargebacks, and
# administrative fees not itemized elsewhere in this waterfall.
RETURNS_CHARGEBACKS_OTHER_PCT_OF_WAC = 0.02

# ---------------------------------------------------------------------------
# IRA scenario layer (toggle)
# ---------------------------------------------------------------------------
# Legacy PRE-2025 Medicare Part D Coverage Gap Discount Program: manufacturers
# paid a 70% discount on brand drugs in the coverage-gap ("donut hole")
# phase. Source: KFF, "Changes to Medicare Part D in 2024 and 2025 Under
# the Inflation Reduction Act and How Enrollees Will Benefit"
# https://www.kff.org/medicare/changes-to-medicare-part-d-in-2024-and-2025-under-the-inflation-reduction-act-and-how-enrollees-will-benefit/
# (accessed 2026-07-29).
LEGACY_PART_D_COVERAGE_GAP_DISCOUNT_PCT = 0.70

# CURRENT LAW (post-2025) IRA Manufacturer Discount Program, replacing the
# Coverage Gap Discount Program: manufacturers pay a 10% discount on brand
# drugs in the initial coverage phase and 20% in the catastrophic phase
# (phased in 2025-2029 and 2025-2031 respectively; full rates used here for
# simplicity since this model's 3-year horizon falls within the phase-in
# window but a specific year-by-year phase-in schedule was not modeled).
# Source: CMS, "Final CY 2025 Part D Redesign Program Instructions Fact
# Sheet" https://www.cms.gov/files/document/fact-sheet-final-cy-2025-part-d-redesign-program-instructions.pdf,
# corroborated by KFF (same URL as above), accessed 2026-07-29.
IRA_PART_D_INITIAL_PHASE_DISCOUNT_PCT = 0.10
IRA_PART_D_CATASTROPHIC_PHASE_DISCOUNT_PCT = 0.20
# ASSUMPTION: share of Part D drug spend occurring in the catastrophic
# phase vs initial coverage phase, for a chronic, high-list-price therapy
# likely to push patients through the $2,000 OOP cap relatively quickly.
# No public product-specific source; analyst judgment.
PART_D_SHARE_OF_SPEND_IN_CATASTROPHIC_PHASE = 0.55

# IRA-created Medicare inflation rebate (a NEW provision distinct from the
# pre-existing Medicaid CPI-U penalty above): if a drug's Medicare price
# grows faster than CPI-U since a 2021 base period, the manufacturer owes
# Medicare an additional rebate. Modeled here using the same
# CPI_U_ANNUAL_GROWTH_ASSUMPTION and ANNUAL_WAC_INCREASE_ASSUMPTION as the
# Medicaid mechanism, applied to Medicare-channel volume only, toggled by
# IRA_SCENARIO. Source: KFF (same URL as above); statutory basis Inflation
# Reduction Act of 2022, Sec. 11101 (Medicare Part B) / Sec. 11102 (Part D).

# Medicare Drug Price Negotiation eligibility timing: a small-molecule drug
# becomes eligible for CMS price negotiation 9 years after FDA approval (13
# years for biologics). Source: KFF (same URL as above), accessed
# 2026-07-29. INFORMATIONAL ONLY in this model — 9 years is far outside
# this model's 3-year (36-month) horizon, so no negotiated price is ever
# applied; gtn_waterfall.py computes and reports the eligibility year
# rather than simulating a negotiated price that could not yet be in
# effect.
IRA_NEGOTIATION_ELIGIBILITY_YEARS_POST_APPROVAL = 9

IRA_SCENARIO = True  # default: current law (post-2025). Toggled off in Part 4 scenario comparison to show the pre-IRA counterfactual.

# ===========================================================================
# PART 4 — MONTE CARLO AND SENSITIVITY ANALYSIS
# ===========================================================================

N_MONTE_CARLO_ITERATIONS = 2500  # brief requires >= 2,000; margin added for tornado stability

# ---------------------------------------------------------------------------
# Six genuinely uncertain drivers, each a Triangular(low, mode, high)
# distribution. Triangular is used throughout for consistency and because
# it is the natural shape when the available evidence is "a documented
# range with a defensible central estimate," which is what every source
# below actually provides — none of these ranges were picked for
# convenience; each low/mode/high triple traces to a specific finding.
# ---------------------------------------------------------------------------

# 1. PA first-submission approval rate. Same two sources as
# PA_FIRST_SUBMISSION_APPROVAL_RATE in Part 2 (32% commercial claims
# analysis, 48% physician self-report survey); mode set at the Part 2 point
# estimate.
MC_PA_APPROVAL_RATE = {"low": 0.32, "mode": 0.40, "high": 0.48}

# 2. Discontinuation hazard scale factor — a single multiplier applied to
# DISCONTINUATION_HAZARD_BASELINE_MONTHLY (titration/tolerability/coverage
# shape multipliers held fixed; only the overall level varies). Bounds were
# NOT asserted — they were found by direct simulation: scale=0.60 produces
# 12-month cumulative discontinuation of 30.6%, and scale=1.55 produces
# approximately 62-63%, bracketing the sourced 30-65% real-world range
# (Medscape/claims-study literature, see Part 2 DISCONTINUATION_HAZARD_
# BASELINE_MONTHLY comment) at the two ends. Mode=1.0 reproduces the Part 2
# base-case 45.6%.
MC_DISCONTINUATION_HAZARD_SCALE = {"low": 0.60, "mode": 1.00, "high": 1.55}

# 3. Commercial rebate depth. Same calibration-disclosed parameter as
# COMMERCIAL_REBATE_PCT_OF_WAC in Part 3; range widened around the base
# case to reflect that this was itself a calibrated, not directly sourced,
# figure.
MC_COMMERCIAL_REBATE_PCT = {"low": 0.28, "mode": 0.38, "high": 0.50}

# 4. Channel mix, instantiated as Medicaid state-coverage share — the one
# channel-mix driver with actual historical data points rather than a
# single snapshot. Source: KFF Medicaid GLP-1 coverage counts across 2025-
# 2026 (same URL as MEDICAID_STATE_COVERAGE_SHARE): 9 states (March 2025),
# 16 states (October 2025), 13 states (January 2026) — three real
# observations of the same policy variable within under a year, used
# directly as the low/mode/high triple (mode = the most recent count).
MC_MEDICAID_COVERAGE_SHARE = {"low": 9 / 50, "mode": 13 / 50, "high": 16 / 50}

# 5. 340B share of volume. Same HRSA/Avalere market-wide range underlying
# SHARE_OF_VOLUME_340B (~7-9% of the total US outpatient drug market).
MC_SHARE_OF_VOLUME_340B = {"low": 0.07, "mode": 0.08, "high": 0.09}

# 6. Competitor price response — a proxy, not a full competitive game-
# theoretic model (that is out of scope; see README "What this model does
# not do"). Modeled as a multiplicative scalar on UPTAKE_RATE_CEILING_
# MONTHLY: if incumbents respond aggressively (deeper self-pay cuts,
# stepped-up marketing — both real, observed 2025-2026 behaviors per Part 1
# CASH_PAY_* sources), this product's achievable uptake ceiling is lower;
# if incumbents do not respond, it is higher. ASSUMPTION: the +/-30% band
# is analyst judgment, not derived from a competitor-response model, which
# this project does not build.
MC_COMPETITOR_RESPONSE_UPTAKE_SCALE = {"low": 0.70, "mode": 1.00, "high": 1.30}

# ---------------------------------------------------------------------------
# Scenario comparison — deterministic, non-random parameter bundles (not
# Monte Carlo draws), each run once to compare net revenue and patients
# treated under different strategic postures.
# ---------------------------------------------------------------------------
SCENARIOS = {
    "base": {},  # no overrides — current parameters.py values
    "aggressive_access": {
        # Deeper rebates bought in exchange for broader coverage and less
        # PA friction — a real strategic posture (trade margin for reach).
        "COMMERCIAL_REBATE_PCT_OF_WAC": 0.50,
        "EMPLOYER_COVERAGE_RATE_200PLUS": 0.30,
        "EMPLOYER_COVERAGE_RATE_5000PLUS": 0.60,
        "MEDICAID_STATE_COVERAGE_SHARE": 16 / 50,
        "PA_FIRST_SUBMISSION_APPROVAL_RATE": 0.55,
    },
    "premium_narrow": {
        # Shallower rebate, tighter formulary access — the opposite bet:
        # fewer covered patients, more margin per patient.
        "COMMERCIAL_REBATE_PCT_OF_WAC": 0.25,
        "EMPLOYER_COVERAGE_RATE_200PLUS": 0.10,
        "EMPLOYER_COVERAGE_RATE_5000PLUS": 0.25,
        "PA_FIRST_SUBMISSION_APPROVAL_RATE": 0.28,
    },
    "cash_pay_forward": {
        # Lean into the self-pay/DTC channel with a much lower cash price
        # and higher conversion among the uncovered, rather than fighting
        # for PBM formulary placement.
        "CASH_PAY_TO_WAC_RATIO": 0.22,
        "CASH_PAY_UPTAKE_SHARE_AMONG_UNCOVERED": 0.55,
    },
}

# Net revenue threshold for the Monte Carlo "probability of falling below"
# statistic. ASSUMPTION: set to the deterministic Part 3 base-case 36-month
# net revenue itself (not an arbitrary round number), so the reported
# probability answers a concrete, non-cherry-picked question: "given
# everything we don't know, how likely is it we underperform the single
# base-case estimate we'd otherwise quote?" Computed and logged in
# monte_carlo.py's output alongside the underlying dollar figure.
NET_REVENUE_THRESHOLD_SOURCE = "part3_base_case"

# ===========================================================================
# FIX 2 — Price-optimization sweep
# ===========================================================================
# The conjoint revenue-max price is a ceiling on what the STATIC demand
# curve supports at a single point in time, not a launch-price
# recommendation — the model's own scenario comparison (Part 4) already
# shows a lower-price, broader-access posture beating the revenue-max
# price on total 36-month net revenue. This section runs the full
# access + GTN pipeline across a range of launch prices to find where
# net revenue actually peaks once volume, not just unit price, is
# allowed to respond.

# Reference/pivot price for the price-elasticity adjustment below: the
# PAYER-PANEL conjoint revenue-max price from Part 1, NOT
# LAUNCH_WAC_MONTHLY ($1,049, this model's competitive-parity base case —
# see that constant's definition above). This sweep is deliberately
# anchored on the payer panel's own WTP ceiling rather than the base
# case, since it is testing how far price could move within what the
# payer-panel demand curve actually supports, not perturbing the base case.
# See outputs/part1_wtp_results.json, by_panel.payer.conjoint.revenue_max_price.
PRICE_OPTIMIZATION_REFERENCE_PRICE = 1699.0

# Sweep range: wide enough to bracket the payer-panel conjoint ceiling
# (the conjoint share-of-preference curve turns over near $1,699-1,720,
# verified directly rather than assumed — see Fix 1 discussion) on both
# sides, so the efficient frontier can show whether the full-pipeline
# net-revenue optimum sits above, at, or below that static-demand ceiling.
# Upper bound held safely below $2,549 -- the top of Part 1's payer
# conjoint share-of-preference curve (NEXTGEN_PRICE_SWEEP). Diagnostic
# checks confirmed np.interp silently flattens beyond that curve's range
# (returning a constant elasticity multiplier), which would quietly
# reintroduce a demand-blind, monotonically-increasing-in-price artifact
# for any test price past it — this sweep must stay inside the range the
# elasticity data actually covers.
PRICE_OPTIMIZATION_SWEEP = list(range(700, 2350, 50))

# ASSUMPTION, WHY THIS EXISTS: Part 2's access model does not otherwise
# make uptake a function of price at all — the eligible cohort converts
# to "prescribed" at a fixed monthly rate regardless of WAC. Sweeping
# price against that would make net revenue rise monotonically with
# price forever (volume never responds), which is not a genuine
# efficient frontier, just an artifact of a demand-blind pipeline. Rather
# than invent a new, unsourced price-elasticity parameter, the monthly
# uptake ceiling is scaled by the ratio of the PAYER PANEL's own conjoint
# share-of-preference at the test price vs. at the reference price above
# — real, already-computed, already-sourced data from this project's own
# Part 1, not a fabricated elasticity. The clipping bounds themselves are
# analyst judgment, preventing implausible extremes at the sweep's ends.
PRICE_ELASTICITY_UPTAKE_MULT_MIN = 0.2
PRICE_ELASTICITY_UPTAKE_MULT_MAX = 3.0
