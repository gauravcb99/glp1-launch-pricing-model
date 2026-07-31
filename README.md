# GLP-1 launch pricing case: what you set vs. what you realize

This project simulates the launch-pricing decision for a hypothetical
next-generation GLP-1 obesity drug end to end — willingness-to-pay research,
a 36-month access and persistence model, a statutory gross-to-net waterfall,
a 2,500-run Monte Carlo, and a price-optimization sweep, all machine-computed
and cross-checked against each other. **What it found**: payers and cash-pay
patients value the product roughly 2x differently ($1,699 vs. $849/month),
over half of list price (55.3%) compresses away before it becomes realized
net revenue, and patient discontinuation — not pricing strategy or access
negotiation — is by far the largest driver of 3-year revenue uncertainty
(64.7% of variance, more than double every other modeled driver combined).

A portfolio project modeling the launch pricing decision for a **hypothetical
next-generation GLP-1 obesity therapeutic** in the US market. Every number
quoted anywhere in this README is machine-written to `outputs/results.json`
and `outputs/RESULTS.md` by the pipeline in `src/` — nothing here is
hand-transcribed, and nothing is asserted that the code does not compute.

## The question this project answers

Launch pricing is usually presented as one number: "what should the price
be?" That's the wrong question for a specialty drug with heavy utilization
management and statutory rebate exposure. The real question is **what price
do you set, and what price do you actually realize** after payer mix,
prior authorization, patient persistence, and rebates — and **is that gap a
number you can move, or just something that happens to you?**

This project answers both halves:

1. **Price research (Part 1).** Three standard pricing-research methods —
   Gabor-Granger, Van Westendorp, and a discrete-choice conjoint — applied to
   a synthetic respondent panel whose reservation prices are anchored to real
   GLP-1 market data. Output: a launch WAC recommendation.
2. **Realization (Parts 2-4).** A 36-month agent-level simulation of who
   actually gets on therapy (access, prior authorization, persistence), a
   statutory gross-to-net waterfall (Medicaid URA, 340B, commercial rebates,
   copay assistance, IRA effects), and a 2,500-iteration Monte Carlo showing
   which uncertainty actually drives the outcome.

**IMPORTANT — what is real and what is synthetic.** The drug itself, its
price, its efficacy, and every "patient" in this project are entirely
synthetic. Nothing here is a fielded survey or real claims data. What is
real: every price anchor, clinical trial result, statutory formula, and
regulatory citation this synthetic world is built from — each one is cited
with a URL and access date in `parameters.py` and in the source list below.
Variable names, output labels, and this README all say "simulated" where
that's what's meant, and never use "AI" or "ML" for what is, throughout,
statistical estimation and rules-engine simulation.

## How to run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python src/run_all.py          # full pipeline, ~7-8 minutes (Part 4's Monte Carlo dominates)
python -m pytest tests/ -v     # 14 tests: statutory arithmetic + reproducibility
```

Or run any part standalone (each writes its own `outputs/partN_*.json` and
figures, and Part 3 needs Part 2's output file to already exist):

```bash
python src/wtp_research.py     # Part 1
python src/access_model.py     # Part 2
python src/gtn_waterfall.py    # Part 3 (reads outputs/part2_access_results.json)
python src/monte_carlo.py      # Part 4 (re-runs Parts 2+3 in-memory, 2,500x)
```

Every script sets `parameters.RANDOM_SEED` (or a documented offset of it) at
the top and logs the seed used into its output JSON — same inputs produce
identical outputs, verified in `tests/test_reproducibility.py`.

## Repository layout

```
parameters.py           every assumption, every one sourced or flagged ASSUMPTION
src/
  wtp_research.py         Part 1: Gabor-Granger, Van Westendorp, conjoint, by panel
  access_model.py         Part 2: longitudinal cohort, PA, persistence
  gtn_waterfall.py        Part 3: gross-to-net bridge incl. statutory layers
  monte_carlo.py          Part 4: simulation and sensitivity
  price_optimization.py   Part 5: launch-price sweep, ceiling vs. recommendation
  run_all.py              single entry point, end to end
  style.py                shared chart styling (validated colorblind-safe palette)
tests/
  test_statutory.py       URA and 340B arithmetic against hand-worked cases
  test_reproducibility.py
outputs/
  results.json             every headline figure, machine-written
  RESULTS.md               human-readable summary
  DEFENSIBLE_CLAIMS.md     every claim this project supports, with its exact source
  HARD_QUESTIONS.md        the ten hardest questions a reviewer would ask, answered
  part{1..5}_*.json        each part's full detailed output
  figures/                 all figures
```

## Methodology by module

### Part 1 — willingness-to-pay research (`src/wtp_research.py`)

Two synthetic respondent panels: 400 simulated payer/formulary
decision-makers and 600 simulated cash-pay consumers, each with a
heterogeneous lognormal reservation price anchored to real market data (SSR
Health net price for payers, blended LillyDirect/NovoCare self-pay pricing
for cash-pay). All three methods run INDEPENDENTLY on BOTH panels — there is
no pooling or cross-panel reconciliation:

- **Gabor-Granger**: sequential price-ladder acceptance, modeled as a
  logistic (not deterministic-cliff) function of price vs. reservation
  price.
- **Van Westendorp PSM**: four-question price sensitivity meter, deriving
  the standard PMC/IPP/PME/OPP intersections from simulated per-respondent
  threshold prices.
- **Conjoint / discrete choice**: a full-factorial synthetic choice-based
  conjoint (price, efficacy, dosing route, tolerability, coverage tier),
  fit via maximum-likelihood conditional logit (McFadden) SEPARATELY on
  each panel's own choice data. A "true vs. estimated part-worth" recovery
  check is reported directly in the output for both panels — the estimated
  coefficients land within a few percent of the hidden data-generating
  truth, validating that the simulate-then-estimate pipeline actually
  works, not just runs.

An earlier version of this module ran Gabor-Granger and Van Westendorp on
the cash-pay panel only and the conjoint on a pooled panel, which produced
a $299-vs-$1,049 "3.5x method disagreement" that was actually a population
mismatch, not a methodological finding. See "Why the panels diverge, and
why that is the point" below for how this project now reads that spread.

### Part 2 — longitudinal access and uptake model (`src/access_model.py`)

20,000 simulated eligible individuals, simulated month-by-month for 36
months (vectorized numpy, not a per-agent Python loop). Each individual has
BMI class, T2D/cardiovascular/sleep-apnea comorbidity flags, and a payer
type drawn from real US insurance-mix data. Payer-specific access rules are
modeled explicitly: Medicare Part D's statutory weight-loss exclusion with
the real Wegovy-precedent cardiovascular-indication carve-out; Medicaid
state-by-state coverage variation; commercial coverage gated by employer
size; and a cash-pay/DTC channel for everyone else. A real PA process
(submission, ~40% first-pass approval, appeal, 80.7% appeal-overturn rate,
CMS-mandated decision timing) produces genuine delay and abandonment. A
monthly discontinuation hazard — varying by titration-phase dose escalation
(sourced to the real Zepbound label schedule), individual GI tolerability,
and coverage stability — produces persistence curves and a
titration-phase discontinuation spike that **emerges from the hazard
structure**; no month was targeted in advance (see Key Findings).

### Part 3 — gross-to-net waterfall (`src/gtn_waterfall.py`)

Takes Part 1's launch price and Part 2's monthly patient counts (by channel
and payer type) and computes, layer by layer: gross sales at WAC,
distribution fees, commercial rebates, manufacturer copay assistance
(modeled on the real Zepbound savings-card structure, including the
accumulator/maximizer dynamic), Medicaid's statutory Unit Rebate Amount
computed from the actual formula (`max(AMP × 23.1%, AMP − Best Price)` plus
a CPI-U inflation penalty, 42 CFR 447.509), the 340B ceiling price
(`AMP − URA`, 42 CFR Part 10), returns/chargebacks, and an IRA scenario
layer (post-2025 Part D Manufacturer Discount Program vs. the legacy
Coverage Gap Discount, plus the IRA-created Medicare inflation rebate). The
statutory arithmetic is independently verified against hand-worked numbers
in `tests/test_statutory.py`.

### Part 4 — Monte Carlo and sensitivity analysis (`src/monte_carlo.py`)

Runs the full Part 2 + Part 3 pipeline 2,500 times, redrawing six genuinely
uncertain parameters each iteration from documented Triangular
distributions (PA approval rate, discontinuation hazard scale, commercial
rebate depth, Medicaid coverage share, 340B volume share, and a competitor
price-response proxy) plus a fresh random seed for the underlying agent
simulation. The tornado ranking is a standardized-regression variance
decomposition across the 2,500 draws (R²=0.97), not an eyeballed
one-at-a-time sweep. A separate, deterministic four-scenario comparison
(base / aggressive access / premium narrow / cash-pay-forward) shows the
access-vs-margin trade-off directly.

### Part 5 — Price optimization (`src/price_optimization.py`)

Sweeps launch price across a documented range (bounded so it never exceeds
the range Part 1's conjoint share curve actually covers, after an earlier
version of this sweep quietly relied on `np.interp`'s flat extrapolation
past that range and reintroduced a demand-blind, always-rises-with-price
artifact — fixed by adding an explicit bound check, not just widening the
number). Runs the full Part 2 + Part 3 pipeline once per price point with a
fixed seed (isolating the price effect from simulation noise), scaling
Part 2's monthly uptake ceiling by the payer panel's own conjoint
share-of-preference ratio at each test price vs. a reference price — real,
already-sourced Part 1 data used as the sweep's only price-response
mechanism, not a fabricated elasticity. Cash price is held fixed throughout
(decoupled from the swept WAC in `gtn_waterfall.py`, since Fix 1
established WAC and the cash-pay price as independent decisions). Outputs
the efficient frontier (net revenue vs. patients treated) and the launch
price that maximizes 36-month net revenue, distinct from the conjoint's
static revenue-max ceiling.

## Key findings (from `outputs/results.json`)

**Three different prices, three different jobs — do not conflate them:**

| Price | Value | What it is |
|---|---|---|
| Conjoint revenue-max (payer panel) | $1,699/mo | A CEILING — what a static demand curve supports for a fixed patient pool at one point in time |
| Net-revenue-max, constant-access assumption | $1,900/mo | Maximizes 36-month NET revenue once volume responds to price via payer preference — **NOT a launch-price recommendation** (see below for why) |
| Base pipeline price | $1,049/mo | Parts 2-4's base case, Monte Carlo, and scenario comparison all run on this price. Set at competitive parity with Zepbound's real WAC ($1,059.87, ~1% above), NOT derived from Part 1's WTP research — see `parameters.py LAUNCH_WAC_MONTHLY` |

**Why the $1,900 figure is explicitly not a recommendation**: it holds
payer PA approval rates and coverage/formulary behavior exactly constant
at every price tested. The only price-response mechanism it models is the
payer panel's own conjoint preference share — a demand-side effect (would
a payer decision-maker prefer this over competitors at this price), not a
supply-side access effect (would a payer's P&T committee actually approve
PAs or grant formulary placement at this price). Real payer behavior
plausibly gets more restrictive as list price rises — that is the exact
mechanism behind Part 4's finding that aggressive-access beats the
revenue-max price — but no citable, quantifiable price-to-restrictiveness
relationship was found in the literature to model that response directly
(checked specifically: only general demand-price-elasticity research and
qualitative rebate-economics discussion turned up, neither giving a
defensible slope), and none was invented to fill the gap. That is exactly
why this figure can exceed the conjoint ceiling in a way real payer access
behavior likely would not allow unchecked. Read it as "net-revenue-maximizing
price if access holds constant," not as what to charge.

The base pipeline price was never meant to equal either of the two figures
above — it is a competitive-parity starting price (~1% below Zepbound's
real WAC), not an output of Part 1's WTP research or Part 5's sweep. See
`outputs/results.json`, `part1_wtp_research.base_pipeline_price_note`, for
the full rationale, and treat every Part 2-4 dollar figure elsewhere in
this README as computed at $1,049, not at the constant-access $1,900 figure.

**The price you set vs. the price you realize:**

| Stage | Monthly price |
|---|---|
| List price (WAC) | $1,049.00 |
| Insurance-channel net price (rebate gap only) | $662.87 |
| Blended net price, all channels, 36-month average (rebate + channel-mix gap) | $468.47 |

(A single month-36 snapshot of this last figure, useful only for showing the
upward trend as WAC steps up and channel mix shifts over time, is reported
separately in `outputs/results.json` — it should not be quoted as "the"
blended price; the 36-month average above is the correct one to cite.)

The insurance-channel figure landed within 6.4% of the SSR Health commercial
net-price benchmark ($708.33/month) — but this is a disclosed calibration,
not an independent validation. `parameters.py COMMERCIAL_REBATE_PCT_OF_WAC`
(0.38) was chosen specifically so this model's blended insurance-channel net
price would land near that same SSR Health benchmark — see the parameter's
own comment in `parameters.py`, which states this plainly. A parameter tuned
to hit a target and the resulting proximity to that target is not evidence
of independent validation, regardless of the residual gap; it is the
calibration working as intended, the same way Part 2's discontinuation
hazard baseline was calibrated to land inside its sourced 30-65% range. This
project has no independent out-of-sample validation anywhere — that is
normal for a simulation built from assumptions, not a shortcoming specific
to this figure.

**Access:** of the 20,000-person simulated eligible cohort, 4,413 ever
submit a prior authorization, 6,709 ever reach therapy (via PA approval or
direct/switched cash-pay), and 11,746 are ultimately never treated.

**Persistence:** cumulative discontinuation is 45.6% at 12 months and 65.3%
at 24 months, both inside the sourced real-world range (30-65%, from
real-world GLP-1 claims literature). The titration-phase discontinuation
spike **peaks at month 2** of therapy — this number was not chosen; the
hazard was built to rise across the titration window in proportion to real
dose-response nausea data, and month 2 is where the rising hazard and the
shrinking at-risk population actually crossed when simulated.

**Revenue:** 36-month gross sales of $51.6M produce $38.6M of net revenue
(74.7% overall net-to-gross, blending the low-priced but high-volume
cash-pay channel with the higher-priced but heavily rebated insurance
channel).

**The Monte Carlo says the point estimate is optimistic.** Across 2,500
iterations, 36-month net revenue has P10/P50/P90 of $32.0M / $36.8M / $41.9M
— the Part 3 point estimate ($38.6M) is *beaten* (i.e., actual net revenue
comes in below it) in 66.6% of draws. If this project had only reported the
single deterministic number, it would have overstated the likely outcome.

**The headline sensitivity finding — discontinuation hazard, not price or
access policy, dominates net revenue uncertainty:**

| Driver | Share of variance |
|---|---|
| Discontinuation hazard (overall scale) | 64.7% |
| Competitor price response (uptake scale) | 24.8% |
| PA first-submission approval rate | 6.7% |
| Commercial rebate depth | 3.2% |
| Medicaid coverage share (channel mix) | 0.6% |
| 340B share of volume | 0.0% |

This was not decided in advance — it is the model's output. The practical
implication: for this product, a persistence/adherence program is a bigger
lever on 3-year revenue than any single pricing or access-strategy decision
modeled here.

**Scenario comparison — volume beats margin in this model:**

| Scenario | Net revenue (36mo) | Patients ever on therapy |
|---|---|---|
| Base | $38.6M | 6,709 |
| Aggressive access | $44.4M | 7,720 |
| Premium narrow | $33.2M | 6,063 |
| Cash-pay-forward | $40.7M | 10,209 |

Both aggressive-access and cash-pay-forward beat the base case on total net
revenue *despite* lower per-patient net price than premium-narrow — the
premium-narrow strategy's higher unit economics ($760/patient-month vs.
$564-663 for the other scenarios) are not enough to offset its much lower
volume.

**Price optimization does NOT repeat the "aggressive access wins" story —
and the reason why is itself the finding.** Sweeping launch price from
$700-$2,300/month, with volume responding to price via the payer panel's
own conjoint share-of-preference curve (real data from Part 1, not a
fabricated elasticity — see `src/price_optimization.py`), 36-month net
revenue peaks at **$1,900/month ($51.1M, 6,542 patients)** — *above*, not
below, the $1,699 conjoint ceiling, and above the aggressive-access
scenario's implied price too. That is because this sweep holds payer PA
approval and coverage/formulary behavior exactly constant at every price —
the only volume response modeled is the payer segment's own preference
decay, which is gentle enough that a higher price still nets more revenue
right up to about $1,900. Part 4's scenario comparison shows a DIFFERENT
mechanism (payers becoming more willing to cover at a deeper rebate)
beating a high price; this sweep cannot represent that mechanism at all,
because no citable, quantifiable price-to-restrictiveness relationship
was found in the literature to model it, and none was invented to fill
the gap (see the Key Findings caveat above). So this $1,900 figure and
Part 4's aggressive-access finding are not in tension — they are answers
to two different, non-overlapping questions. The revenue curve here was
checked well past its peak (through $2,300) to confirm a genuine decline,
not a truncated sweep — this project made exactly that mistake once
already during this fix (see Fix 1's price-sweep bug) and re-verified
directly here rather than assume it was fixed elsewhere.

## Why the panels diverge, and why that is the point

Every method is run independently on both the payer panel and the cash-pay
panel — there is no pooled, blended, or "reconciled" cross-panel estimate
anywhere in this project. An earlier version pooled the conjoint across
both panels while running Gabor-Granger and Van Westendorp on the cash-pay
panel alone, which produced a $299-vs-$1,049 "3.5x method disagreement"
that read as a methodological problem. It wasn't one — the three numbers
were never measuring the same population, so the spread was a design
artifact of an inconsistent setup, not a finding about pricing methodology.

**The correct comparison is two-dimensional: within a panel, and across
panels — and they behave differently, which is the actual result.**

*Within a panel*, the three methods diverge by a large margin (roughly
2-3x, in both panels), and TWO separate factors drive it — one about what
the methods measure, one about how this project built them, and neither
should be read as softening the other:

1. **Methodological, and a documented pattern in pricing research generally,
   not something specific to this simulation**: Gabor-Granger and Van
   Westendorp test the product in isolation with no competitive frame of
   reference — a respondent is only ever asked "would you pay $X for
   this," never "would you pay $X for this instead of the alternative at
   $Y" — while the conjoint is the only method that presents the product
   competitively against real incumbents at their real WAC and lets
   coverage tier and efficacy trade off against price. Choice-based/
   conjoint methods are widely reported in the pricing-research literature
   to read substantially higher than direct-elicitation methods (Gabor-
   Granger, Van Westendorp) for the same underlying population — this
   project's own within-panel conjoint-vs-Gabor-Granger gap (payer
   $1,699 vs. $599, ~2.8x; cash-pay $849 vs. $299, ~2.8x) is consistent
   with that known pattern, cited here the same way this project already
   cites Gabor-Granger's no-competitive-frame bias: as an established
   methodological phenomenon, not a specific study result. Coverage tier
   came out as the single most important conjoint attribute in the payer
   panel (35.7%, ahead of price at 28.5%) and price dominates in the
   cash-pay panel (49.4%) — the asymmetry you'd expect from decision-makers
   who are and are not spending their own money.
2. **A modeling limitation, stated plainly, not softened into a "textbook
   caveat"**: Gabor-Granger and Van Westendorp draw each respondent's
   answers from a single reservation-price field; the conjoint draws its
   answers from a SEPARATE, independently-parameterized true-utility model
   for the same synthetic respondents. These two data-generating
   mechanisms were never jointly calibrated to agree with each other. Some
   share of the within-panel gap is therefore an artifact of this
   project's construction, not solely a property of how the three methods
   would behave on a single shared underlying population. This is a real
   limitation of this specific implementation, not a restatement of the
   standard Gabor-Granger/Van Westendorp critique.

*Across panels*, payer-panel numbers run systematically higher than
cash-pay-panel numbers at every method, and land in a strikingly
consistent band — roughly 1.9-2.0x — regardless of method (Gabor-Granger
$599 vs. $299 = 2.00x; Van Westendorp IPP $661 vs. $329 = 2.01x, PME $774
vs. $393 = 1.97x; conjoint $1,699 vs. $849 = 2.00x). **That consistency is
NOT evidence of independently-modeled payer psychology, and this project
will not claim it is.** Checked directly against the code: there is no
single hardcoded "2x" scalar anywhere in `parameters.py`. What actually
drives it is four SEPARATELY-set assumptions compounding toward a similar
ratio by coincidence, not by design:
  - the payer reservation-price anchor ($708.33, the SSR Health commercial
    net-price benchmark) vs. the cash-pay anchor ($382.33, blended real
    self-pay program prices) — ratio 1.85, not 2.0;
  - the payer panel's tighter dispersion (`RESERVATION_PRICE_SIGMA_PAYER
    = 0.22`) vs. the cash-pay panel's wider one (`..._CASH_PAY = 0.35`) —
    payer decision-makers were modeled as a more homogeneous population,
    an analyst judgment call, not a sourced parameter;
  - the conjoint's price-sensitivity multipliers (payer 0.6, cash-pay
    1.4 — ratio 2.33, not 2.0);
  - and Gabor-Granger/Van Westendorp inheriting the same reservation-price
    draws that feed the anchor ratio above, so they are not independent
    checks on it.
  No published study comparing payer-vs-cash-pay WTP for this drug class
  was found to source a specific ratio (checked specifically for this fix;
  none turned up), so none of these four parameters was set, or tuned, to
  produce any target ratio — the ~1.9-2.0x convergence across three
  methodologically distinct measurements is a coincidence of independently
  reasonable choices, not a validated finding about how real payers and
  real cash-pay consumers actually diverge. Read it as "this project's
  payer panel behaves like a scaled, tighter-dispersion version of its
  cash-pay panel," not as "payers really do value this product ~2x more
  than cash-pay consumers" — the model was never built with the evidence
  to support the second, stronger claim.

**A discrepancy this restructuring surfaced, flagged rather than hidden:**
the payer-panel-only conjoint revenue-max price is **$1,699/month**, well
above the $1,049 `parameters.LAUNCH_WAC_MONTHLY` base case. These are not
the same number by design, not by omission — $1,049 is a competitive-
parity launch price (~1% below Zepbound's real WAC), not derived from
Part 1's WTP research at all; see `parameters.py LAUNCH_WAC_MONTHLY` for
the full rationale. $1,699 is reported alongside as Part 1's own finding
about what the payer panel's demand curve independently supports, and
Part 5 uses it directly as the reference price for its optimization
sweep — the two prices serve different purposes and neither supersedes
the other.

## What this model does not do

Specific and unsparing, per the project's own ground rules:

- **No fielded research or real claims data anywhere.** Every respondent,
  patient, and choice in this pipeline is synthetic, generated from cited
  real-world anchors, never from real individual-level data.
- **The payer panel's Van Westendorp PMC and OPP are not data-identified —
  flagged in the output, not silently reported.** For the payer panel
  specifically, the simulated "too cheap" and "expensive"/"too expensive"
  threshold distributions do not overlap at all: zero of 400 simulated
  respondents have a stated threshold in the roughly $478-$487 gap (for
  PMC) or the roughly $478-$659 gap (for OPP). An earlier version of
  `_find_intersection` did not detect this and returned PMC and OPP as
  identical to 14 decimal places — a falsely precise number from a
  sign-change test spuriously firing across a flat "both curves at zero"
  region, not a genuine data-driven crossing. The function has been fixed
  to detect this specific condition (the active, nonzero regions of the
  two curves not overlapping at all) and now reports the midpoint of the
  gap with an explicit `identified: false` flag (see
  `outputs/part1_wtp_results.json`, `by_panel.payer.van_westendorp.identified`,
  and `RESULTS.md`'s Part 1 table) rather than presenting it as a
  measured value. The underlying cause is structural, not a numerical
  bug: the payer panel's higher reservation-price anchor spreads the four
  VW threshold multipliers (same absolute multiplier gaps as the cash-pay
  panel, applied to a higher base) far enough apart in dollar terms that,
  under this panel's noise parameters, the "too cheap" and "expensive"
  populations end up genuinely disjoint rather than overlapping. The
  cash-pay panel does not have this problem (its lower anchor keeps the
  four threshold distributions close enough to overlap normally) — this
  is specific to the payer panel's parameterization, not a defect in the
  Van Westendorp method itself or a bug that would recur elsewhere.
- **The conjoint uses random full-profile choice tasks**, not a
  D-efficient designed experiment (what real commercial conjoint software
  like Sawtooth would produce) — less statistically efficient, though the
  true-vs-estimated recovery check shows it still worked well here.
- **The hypothetical product's own efficacy, tolerability, and price are
  assumptions by definition** — there is no trial for a product that
  doesn't exist. Every such assumption is flagged in `parameters.py` and
  swept in Part 4's sensitivity analysis where it matters most.
- **Part 5's price-optimization sweep does not model payer access response
  to price at all** — PA approval rates and coverage/formulary behavior
  are held exactly constant across the entire sweep. It models only a
  demand-side effect (the payer panel's own conjoint preference decay),
  not the supply-side effect (payers getting more restrictive at higher
  asks) that Part 4's scenario comparison shows actually matters. This was
  a deliberate choice, not an oversight: no citable, quantifiable
  price-to-restrictiveness relationship was found in the literature to
  model that response directly, and none was invented to fill the gap.
  This is exactly why Part 5's constant-access net-revenue-max price
  ($1,900) can exceed the conjoint ceiling ($1,699) in a way real payer
  behavior likely would not allow unchecked — treat it as "net-revenue-max
  if access holds constant," never as a launch-price recommendation.
- **This entire pipeline is a cohort-scale model built on a unit-normalized
  20,000-person eligible sample, not a market-size forecast — this applies
  to every dollar figure downstream of Part 2, not just patient counts.**
  Every absolute total in this project (36-month gross sales, net revenue,
  the Monte Carlo distribution, scenario comparison dollars) would change
  if `N_ELIGIBLE_COHORT` were set differently, even though nothing about
  the underlying rates, ratios, or mechanics would. No claim in this
  project should be read as "$X nationally" or "N patients nationally will
  use this drug" — only as relative rates, ratios (net-to-gross, WAC-to-net
  compression), and per-10,000-eligible normalized figures, all of which
  `outputs/results.json` and `RESULTS.md` report ahead of the
  corresponding absolute totals for exactly this reason.
- **The Medicaid state-coverage share (13/50) uses a simple state-count
  proxy for population-weighted access, which is probably an
  OVERESTIMATE** — California, one of the largest state Medicaid
  populations, is among the states that dropped GLP-1 obesity coverage in
  2025, and no population-weighted figure was available to correct for this.
- **No dynamic new-eligibility entrants** — the simulated cohort is fixed
  at model start; nobody newly develops obesity or a qualifying comorbidity
  during the 36-month window.
- **PA and appeal decision delays are discretized to whole months** on a
  monthly simulation grid, understating the real week-scale variation in
  turnaround time.
- **Comorbidity prevalence (T2D, cardiovascular, sleep apnea) is sourced
  from a single tertiary-care hospital case series**, not a nationally
  representative sample, and is likely biased upward by referral/selection
  effects even after being shaded down.
- **The discontinuation hazard's overall MAGNITUDE was calibrated** to land
  inside a sourced real-world range (30-65% at 12 months) — it was not
  independently derived from a validated hazard model. Part 4 turns this
  into a modeled uncertainty range rather than a hidden point estimate, but
  even that range only targets one aggregate statistic (12-month cumulative
  rate); the underlying hazard *shape* could still be wrong even where the
  aggregate magnitude is right.
- **"Competitor price response" is a simple uptake-ceiling scalar proxy,
  not a competitive game-theoretic model.** This project does not simulate
  how Lilly or Novo Nordisk would actually react to this product's launch
  (price cuts, marketing spend, new indications, new formulations).
- **AMP is confidential by law for every real drug** — there is no way to
  source an actual AMP for this or any hypothetical product; the
  AMP-to-WAC ratio and Best Price discount are necessarily analyst
  assumptions, tested in sensitivity.
- **340B volume is modeled as carved from commercial-covered volume only**
  (to avoid the real Medicaid duplicate-discount conflict), a simplification
  of a more complex real-world allocation across covered-entity types.
- **Copay assistance is modeled as a flat blended monthly rate**, not a
  full within-year deductible/OOP-phase simulation of how accumulator and
  maximizer plan designs actually change a patient's cost-sharing month to
  month.
- **The IRA layer's three sub-mechanics behave differently, and reporting
  them as one thing would overstate what this model shows** — stated
  plainly rather than left to be inferred:
  - The **Part D Manufacturer Discount** (10% initial-coverage-phase, 20%
    catastrophic-phase) is genuinely ACTIVE and MATERIAL: $739,629 over
    36 months, 1.92% of net revenue — a real, working deduction already
    shaping every result in this project, computed from full 2029/2031
    phase-in rates throughout rather than the actual year-by-year
    phase-in schedule (a documented simplification, not an omission).
  - The **IRA-created Medicare inflation rebate** is ACTIVE and correctly
    computed (unit-tested against the same statutory formula as the
    pre-existing Medicaid CPI penalty) but IMMATERIAL at this horizon:
    $90,135 over 36 months, 0.23% of net revenue — small because WAC growth
    only modestly outpaces CPI-U and only Medicare-channel volume is
    exposed to it within 3 years.
  - **Medicare drug price negotiation is INERT within this model's
    horizon, not decorative** — the eligibility mechanism is correctly
    computed (year 9 post-approval for a small molecule) and unit-tested,
    but 9 years falls entirely outside this model's 3-year horizon, so no
    negotiated price is or could be simulated. Extending the horizon to
    make this material was considered and explicitly rejected for this
    build: it would require sourcing and implementing the actual IRA
    Maximum Fair Price statutory formula, which does not exist anywhere in
    this codebase and was not available to source and build responsibly
    within scope — building it without that sourcing would mean
    fabricating a negotiated-price number, which this project's own rules
    prohibit. The eligibility YEAR is a real, defensible finding; the
    absence of a negotiated PRICE is an honest scope boundary, not a gap
    in the arithmetic.
- **Part 4's Monte Carlo varies six named drivers and holds every other
  parameter fixed at its point estimate** — real total uncertainty is
  larger than the reported P10-P90 band, which only reflects uncertainty in
  the six modeled drivers.

## Sources

Every source below is cited inline, next to the specific parameter it
supports, in `parameters.py`. Access date is 2026-07-29 for all sources
unless noted.

**Real-world price anchors**
- Fierce Pharma, "With FDA approval, Eli Lilly's weight loss drug Zepbound arrives to challenge Novo Nordisk" — https://www.fiercepharma.com/pharma/fda-approval-eli-lillys-weight-loss-drug-zepbound-has-arrived
- Novo Nordisk / PR Newswire, "Novo Nordisk announces significant reduction in US list price for Wegovy, Ozempic, and Rybelsus" — https://www.prnewswire.com/news-releases/novo-nordisk-announces-significant-reduction-in-us-list-price-for-wegovy-ozempic-and-rybelsus-semaglutide-medicines-building-on-continued-efforts-to-expand-access-302695705.html
- Han et al., "Affordable access to GLP-1 obesity medications: strategies to guide market action and policy solutions in the US," J Comp Eff Res (2025), citing SSR Health data as of March 2025 — https://pmc.ncbi.nlm.nih.gov/articles/PMC12403326/
- Eli Lilly, official Zepbound pricing page — https://pricinginfo.lilly.com/zepbound
- Novo Nordisk / PR Newswire, "Novo Nordisk launches introductory self-pay offer for Wegovy and Ozempic for $199 per month" — https://www.prnewswire.com/news-releases/novo-nordisk-launches-introductory-self-pay-offer-for-wegovy-and-ozempic-for-199-per-month-302617100.html

**Clinical efficacy and tolerability**
- American College of Cardiology Journal Scan, "SURMOUNT-5: Greater Loss of Weight, Waist Circumference With Tirzepatide Than Semaglutide" — https://www.acc.org/Latest-in-Cardiology/Journal-Scans/2025/07/10/09/09/SURMOUNT-5
- Network meta-analysis of GI adverse events in GLP-1 receptor agonists, PMC12532569 — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12532569/
- FDA-approved prescribing information, ZEPBOUND (tirzepatide) injection — https://pi.lilly.com/us/zepbound-uspi.pdf

**Payer coverage and population data**
- Peterson-KFF Health System Tracker, "Perspectives from employers on the costs and issues associated with covering GLP-1 agonists for weight loss" — https://www.healthsystemtracker.org/brief/perspectives-from-employers-on-the-costs-and-issues-associated-with-covering-glp-1-agonists-for-weight-loss/
- CDC/NCHS Data Brief No. 508, "Obesity and Severe Obesity Prevalence in Adults: United States, August 2021-August 2023" — https://www.cdc.gov/nchs/products/databriefs/db508.htm
- "Burden of Obesity in Adults at a Tertiary Care Hospital," PMC12186711 — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12186711/
- "Obesity, obstructive sleep apnea and type 2 diabetes mellitus: Epidemiology and pathophysiologic insights," PMC6112821 — https://pmc.ncbi.nlm.nih.gov/articles/PMC6112821/
- KFF, "Employer-Sponsored Health Insurance 101" — https://www.kff.org/health-costs/health-policy-101-employer-sponsored-health-insurance/
- KFF, "Key Facts about the Uninsured Population" — https://www.kff.org/uninsured/key-facts-about-the-uninsured-population/

**Medicare / Medicaid coverage policy**
- KFF, "Medicaid Coverage of and Spending on GLP-1s" — https://www.kff.org/medicaid/medicaid-coverage-of-and-spending-on-glp-1s/
- HHS ASPE, "Medicare Coverage of Anti-Obesity Medications" — https://aspe.hhs.gov/sites/default/files/documents/127bd5b3347b34be31ac5c6b5ed30e6a/medicare-coverage-anti-obesity-meds.pdf
- Novo Nordisk / PR Newswire, "Wegovy receives FDA approval for cardiovascular risk reduction in adults with known heart disease and overweight or obesity" — https://www.prnewswire.com/news-releases/wegovy-receives-fda-approval-for-cardiovascular-risk-reduction-in-adults-with-known-heart-disease-and-overweight-or-obesity-302084454.html

**Prior authorization**
- IntuitionLabs, "GLP-1 Market Access: PBM Prior Auth & First-Fill Metrics" — https://intuitionlabs.ai/articles/glp-1-pbm-market-access-prior-authorization-benchmarks
- KFF, "Medicare Advantage Insurers Made Nearly 53 Million Prior Authorization Determinations in 2024" — https://www.kff.org/medicare/medicare-advantage-insurers-made-nearly-53-million-prior-authorization-determinations-in-2024/
- "The association between cost sharing, prior authorization, and specialty drug utilization: A systematic review," Journal of Managed Care & Specialty Pharmacy — https://www.jmcp.org/doi/10.18553/jmcp.2023.29.5.449

**Persistence / discontinuation**
- Medscape, "Real-World Study Finds Over 50% Stop GLP-1s Within 1 Year" — https://www.medscape.com/viewarticle/real-world-study-finds-over-50-stop-glp-1s-within-1-year-2025a1000obm

**Gross-to-net and statutory (regulatory primary sources)**
- eCFR, 42 CFR 447.509, Medicaid drug rebates (URA / offset calculation) — https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.509
- eCFR, 42 CFR 447.505, Determination of Best Price — https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.505
- eCFR, 42 CFR 447.504, Determination of Average Manufacturer Price — https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-447/subpart-I/section-447.504
- eCFR, 42 CFR Part 10 Subpart B, 340B Ceiling Price — https://www.ecfr.gov/current/title-42/chapter-I/subchapter-A/part-10/subpart-B
- Statutory basis: 42 U.S.C. § 1396r-8(c) (Medicaid rebate); 42 U.S.C. § 256b (340B)
- HRSA, "2025 340B Covered Entity Purchases" — https://www.hrsa.gov/opa/updates/2025-340b-covered-entity-purchases
- HHS-OIG, Special Advisory Bulletin, "Pharmaceutical Manufacturer Copayment Coupons" (September 2014) — https://oig.hhs.gov/documents/special-advisory-bulletins/878/SAB_Copayment_Coupons.pdf; statutory basis 42 U.S.C. § 1320a-7b(b) (Anti-Kickback Statute)
- Drug Channels (Adam J. Fein), "Copay Accumulators and Maximizers in 2025: Popular, Profitable, and Problematic" — https://www.drugchannels.net/2026/02/copay-accumulators-and-maximizers-in.html
- US Bureau of Labor Statistics, Consumer Price Index — https://www.bls.gov/cpi/
- AARP Public Policy Institute, Rx Price Watch Report — https://www.aarp.org/press/releases/2026-02-12-rx-price-watch-report.html
- KFF, "Changes to Medicare Part D in 2024 and 2025 Under the Inflation Reduction Act and How Enrollees Will Benefit" — https://www.kff.org/medicare/changes-to-medicare-part-d-in-2024-and-2025-under-the-inflation-reduction-act-and-how-enrollees-will-benefit/
- CMS, "Final CY 2025 Part D Redesign Program Instructions Fact Sheet" — https://www.cms.gov/files/document/fact-sheet-final-cy-2025-part-d-redesign-program-instructions.pdf

Parameters with no public source are marked `ASSUMPTION` directly in
`parameters.py`, next to the value, with the reasoning documented inline —
they are never disguised as sourced.
