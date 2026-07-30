"""
Part 2 — longitudinal access and uptake model for a hypothetical
next-generation GLP-1 obesity therapeutic.

Every individual in this simulation is SYNTHETIC — there is no real patient
or claims data behind any count here. Covariate prevalences, payer-mix
shares, PA process rates, and the titration schedule are grounded in cited
real-world sources (see parameters.py); the individual-level trajectories
they drive are simulated from those anchors.

This is a rules-engine (random-utility / hazard-based Monte Carlo) state
transition simulation, not a machine-learning model.

Design: 20,000 simulated individuals x 36 monthly periods, vectorized with
numpy. Each month, patients move between six mutually exclusive states:
  NOT_YET_PRESCRIBED -> PA_PENDING -> {APPEALING} -> ON_THERAPY -> DISCONTINUED
                                                    -> ABANDONED

Critically, the titration-phase discontinuation hazard
(parameters.GI_HAZARD_MULT_BY_TITRATION_MONTH) rises month-by-month across
the titration window in proportion to real dose-response nausea data, but
no month is singled out in advance as "the" spike. Whatever shape emerges in
the discontinuation-by-tenure-month histogram — including whether a spike
exists and which month it peaks in — is a genuine output of the hazard
structure interacting with the shrinking at-risk population, not an
asserted target.

Run standalone: `python src/access_model.py` from the project root.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import parameters as p  # noqa: E402
from src.style import apply_style, CATEGORICAL, INK_SECONDARY, INK_MUTED  # noqa: E402

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# State codes
# ---------------------------------------------------------------------------
NOT_YET_PRESCRIBED = 0
PA_PENDING = 1
APPEALING = 2
ABANDONED = 3
ON_THERAPY = 4
DISCONTINUED = 5

STATE_NAMES = {
    NOT_YET_PRESCRIBED: "not_yet_prescribed",
    PA_PENDING: "pa_pending",
    APPEALING: "appealing",
    ABANDONED: "abandoned",
    ON_THERAPY: "on_therapy",
    DISCONTINUED: "discontinued",
}


# ===========================================================================
# Cohort construction
# ===========================================================================

def build_cohort(rng: np.random.Generator) -> pd.DataFrame:
    n = p.N_ELIGIBLE_COHORT

    bmi_labels = list(p.BMI_CLASS_MIX.keys())
    bmi_probs = list(p.BMI_CLASS_MIX.values())
    bmi_class = rng.choice(bmi_labels, size=n, p=bmi_probs)

    has_t2d = rng.random(n) < p.COMORBIDITY_PREVALENCE_T2D
    has_cvd = rng.random(n) < p.COMORBIDITY_PREVALENCE_CARDIOVASCULAR
    has_osa = rng.random(n) < p.COMORBIDITY_PREVALENCE_SLEEP_APNEA

    payer_type = rng.choice(
        ["commercial", "medicaid", "medicare", "uninsured"],
        size=n,
        p=[p.PAYER_MIX_COMMERCIAL, p.PAYER_MIX_MEDICAID, p.PAYER_MIX_MEDICARE, p.PAYER_MIX_UNINSURED_CASH],
    )

    # --- Determine whether each patient has ANY insurance pathway to a PA process ---
    has_coverage_pathway = np.zeros(n, dtype=bool)

    is_commercial = payer_type == "commercial"
    is_large_employer = rng.random(n) < p.POPULATION_SHARE_LARGE_EMPLOYER_5000PLUS
    employer_covers = np.where(
        is_large_employer, rng.random(n) < p.EMPLOYER_COVERAGE_RATE_5000PLUS, rng.random(n) < p.EMPLOYER_COVERAGE_RATE_200PLUS
    )
    has_coverage_pathway |= is_commercial & employer_covers

    is_medicaid = payer_type == "medicaid"
    state_covers = rng.random(n) < p.MEDICAID_STATE_COVERAGE_SHARE
    has_coverage_pathway |= is_medicaid & state_covers

    is_medicare = payer_type == "medicare"
    # Statutory Part D exclusion for weight loss; only the CV-indication
    # carve-out (proxied by the has_cvd flag) opens a Part D pathway.
    has_coverage_pathway |= is_medicare & has_cvd

    # uninsured: never has an insurance pathway (has_coverage_pathway stays False)

    is_poor_tolerator = rng.random(n) < p.GI_NAUSEA_INCIDENCE_NEXTGEN

    return pd.DataFrame(
        {
            "patient_id": np.arange(n),
            "bmi_class": bmi_class,
            "has_t2d": has_t2d,
            "has_cvd": has_cvd,
            "has_osa": has_osa,
            "payer_type": payer_type,
            "has_coverage_pathway": has_coverage_pathway,
            "is_poor_tolerator": is_poor_tolerator,
        }
    )


# ===========================================================================
# Monthly uptake ramp
# ===========================================================================

def uptake_rate(month: int) -> float:
    """Logistic adoption ramp — see parameters.UPTAKE_RAMP_* for sourcing notes."""
    x = p.UPTAKE_RAMP_STEEPNESS * (month - p.UPTAKE_RAMP_MONTHS_TO_HALF_MAX)
    return p.UPTAKE_RATE_CEILING_MONTHLY / (1.0 + np.exp(-x))


# ===========================================================================
# Simulation
# ===========================================================================

def simulate(cohort: pd.DataFrame, rng: np.random.Generator) -> dict:
    n = len(cohort)
    state = np.full(n, NOT_YET_PRESCRIBED, dtype=np.int8)
    channel = np.array(["n/a"] * n, dtype=object)  # 'covered' or 'cash_pay', set on therapy start
    pa_submit_month = np.full(n, -1, dtype=np.int16)
    appeal_start_month = np.full(n, -1, dtype=np.int16)
    therapy_start_month = np.full(n, -1, dtype=np.int16)
    discontinue_month = np.full(n, -1, dtype=np.int16)
    tenure_at_discontinuation = np.full(n, -1, dtype=np.int16)

    has_coverage_pathway = cohort["has_coverage_pathway"].values
    is_poor_tolerator = cohort["is_poor_tolerator"].values
    payer_type = cohort["payer_type"].values

    monthly_state_counts = []
    monthly_on_therapy_channel_mix = []
    monthly_on_therapy_payer_mix = []
    monthly_on_therapy_joint_mix = []

    for month in range(1, p.N_MONTHS + 1):
        # ---- 1. New prescriptions from the not-yet-prescribed pool ----
        pool_mask = state == NOT_YET_PRESCRIBED
        rate = uptake_rate(month)
        newly_prescribed = pool_mask & (rng.random(n) < rate)

        submits_pa = newly_prescribed & has_coverage_pathway & (rng.random(n) < p.PA_SUBMISSION_RATE)
        state[submits_pa] = PA_PENDING
        pa_submit_month[submits_pa] = month

        no_pathway_group = newly_prescribed & ~submits_pa
        goes_cash_pay = no_pathway_group & (rng.random(n) < p.CASH_PAY_UPTAKE_SHARE_AMONG_UNCOVERED)
        state[goes_cash_pay] = ON_THERAPY
        channel[goes_cash_pay] = "cash_pay"
        therapy_start_month[goes_cash_pay] = month

        never_starts = no_pathway_group & ~goes_cash_pay
        state[never_starts] = ABANDONED

        # ---- 2. Resolve PA_PENDING patients who have waited >= 1 month ----
        pa_ready = (state == PA_PENDING) & (pa_submit_month < month)
        approved = pa_ready & (rng.random(n) < p.PA_FIRST_SUBMISSION_APPROVAL_RATE)
        state[approved] = ON_THERAPY
        channel[approved] = "covered"
        therapy_start_month[approved] = month

        denied = pa_ready & ~approved
        will_appeal = denied & (rng.random(n) < p.PA_APPEAL_RATE)
        state[will_appeal] = APPEALING
        appeal_start_month[will_appeal] = month

        final_denied_no_appeal = denied & ~will_appeal
        aband1 = final_denied_no_appeal & (rng.random(n) < p.PA_ABANDONMENT_RATE_ON_FINAL_DENIAL)
        state[aband1] = ABANDONED
        switch1 = final_denied_no_appeal & ~aband1
        state[switch1] = ON_THERAPY
        channel[switch1] = "cash_pay"
        therapy_start_month[switch1] = month

        # ---- 3. Resolve APPEALING patients who have waited >= 1 month ----
        appeal_ready = (state == APPEALING) & (appeal_start_month < month)
        overturned = appeal_ready & (rng.random(n) < p.PA_APPEAL_OVERTURN_RATE)
        state[overturned] = ON_THERAPY
        channel[overturned] = "covered"
        therapy_start_month[overturned] = month

        not_overturned = appeal_ready & ~overturned
        aband2 = not_overturned & (rng.random(n) < p.PA_ABANDONMENT_RATE_ON_FINAL_DENIAL)
        state[aband2] = ABANDONED
        switch2 = not_overturned & ~aband2
        state[switch2] = ON_THERAPY
        channel[switch2] = "cash_pay"
        therapy_start_month[switch2] = month

        # ---- 4. Discontinuation hazard for patients on therapy since a prior month ----
        at_risk = (state == ON_THERAPY) & (therapy_start_month < month) & (therapy_start_month >= 0)
        tenure = month - therapy_start_month
        in_titration = at_risk & (tenure <= p.TITRATION_MONTHS_TO_MAINTENANCE)

        hazard = np.full(n, p.DISCONTINUATION_HAZARD_BASELINE_MONTHLY)
        titration_mult_by_month = np.array(p.GI_HAZARD_MULT_BY_TITRATION_MONTH)
        # tenure is 1-indexed; in_titration guarantees 1 <= tenure <= len(titration_mult_by_month)
        hazard[in_titration] *= titration_mult_by_month[tenure[in_titration] - 1]
        hazard[in_titration & is_poor_tolerator] *= p.GI_HAZARD_MULT_POOR_TOLERATOR
        hazard[at_risk & (channel == "cash_pay")] *= p.DISCONTINUATION_HAZARD_MULT_UNSTABLE_COVERAGE

        discontinue_now = at_risk & (rng.random(n) < hazard)
        state[discontinue_now] = DISCONTINUED
        discontinue_month[discontinue_now] = month
        tenure_at_discontinuation[discontinue_now] = tenure[discontinue_now]

        # ---- 5. Snapshot ----
        counts = {STATE_NAMES[s]: int(np.sum(state == s)) for s in STATE_NAMES}
        counts["month"] = month
        monthly_state_counts.append(counts)

        on_therapy_mask = state == ON_THERAPY
        n_on_therapy = int(on_therapy_mask.sum())
        if n_on_therapy > 0:
            channel_mix = pd.Series(channel[on_therapy_mask]).value_counts(normalize=True).to_dict()
            payer_mix = pd.Series(payer_type[on_therapy_mask]).value_counts(normalize=True).to_dict()
        else:
            channel_mix, payer_mix = {}, {}
        monthly_on_therapy_channel_mix.append({"month": month, "n_on_therapy": n_on_therapy, **channel_mix})
        monthly_on_therapy_payer_mix.append({"month": month, "n_on_therapy": n_on_therapy, **payer_mix})

        # Joint (channel x payer_type) counts — GTN economics in Part 3 need
        # both dimensions together: a "covered" patient's rebate treatment
        # depends on their payer_type (commercial/Medicaid/Medicare), while
        # ALL "cash_pay" patients face the same self-pay price and no
        # statutory rebate regardless of their original payer_type, so
        # cash-pay is reported as one blended bucket rather than split by
        # payer_type.
        joint = {"month": month, "n_on_therapy": n_on_therapy}
        for pt in ("commercial", "medicaid", "medicare"):
            joint[f"{pt}_covered"] = int(np.sum(on_therapy_mask & (channel == "covered") & (payer_type == pt)))
        joint["cash_pay"] = int(np.sum(on_therapy_mask & (channel == "cash_pay")))
        monthly_on_therapy_joint_mix.append(joint)

    return {
        "monthly_state_counts": monthly_state_counts,
        "monthly_on_therapy_channel_mix": monthly_on_therapy_channel_mix,
        "monthly_on_therapy_payer_mix": monthly_on_therapy_payer_mix,
        "monthly_on_therapy_joint_mix": monthly_on_therapy_joint_mix,
        "tenure_at_discontinuation": tenure_at_discontinuation,
        "final_state": state,
        "pa_submit_month": pa_submit_month,
        "therapy_start_month": therapy_start_month,
    }


# ===========================================================================
# PA funnel summary
# ===========================================================================

def compute_pa_funnel(cohort: pd.DataFrame, sim: dict) -> dict:
    pa_submitted = int((sim["pa_submit_month"] >= 0).sum())
    final_state = sim["final_state"]
    ever_on_therapy = int((sim["therapy_start_month"] >= 0).sum())
    ever_abandoned = int((final_state == ABANDONED).sum())
    return {
        "pa_submitted": pa_submitted,
        "ever_reached_therapy": ever_on_therapy,
        "ever_abandoned": ever_abandoned,
        "final_state_distribution": {
            STATE_NAMES[s]: int((final_state == s).sum()) for s in STATE_NAMES
        },
    }


# ===========================================================================
# Figures
# ===========================================================================

def plot_state_composition(monthly_counts: pd.DataFrame):
    apply_style()
    order = ["not_yet_prescribed", "pa_pending_and_appealing", "abandoned", "on_therapy", "discontinued"]
    df = monthly_counts.copy()
    df["pa_pending_and_appealing"] = df["pa_pending"] + df["appealing"]

    colors = {
        "not_yet_prescribed": "#c3c2b7",
        "pa_pending_and_appealing": CATEGORICAL[3],
        "abandoned": CATEGORICAL[1],
        "on_therapy": CATEGORICAL[2],
        "discontinued": CATEGORICAL[6],
    }
    labels = {
        "not_yet_prescribed": "Not yet prescribed",
        "pa_pending_and_appealing": "PA pending / appealing",
        "abandoned": "Abandoned",
        "on_therapy": "On therapy",
        "discontinued": "Discontinued",
    }

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    ax.stackplot(
        df["month"],
        [df[k] for k in order],
        labels=[labels[k] for k in order],
        colors=[colors[k] for k in order],
    )
    ax.set_xlabel("Month since launch")
    ax.set_ylabel("Simulated individuals")
    ax.set_xlim(1, df["month"].max())
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=9, frameon=False)
    ax.set_title("Simulated cohort state composition over 36 months", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "access_state_composition.png")
    plt.close(fig)


def plot_persistence_curve(monthly_counts: pd.DataFrame, therapy_start_month: np.ndarray, final_state: np.ndarray, discontinue_month: np.ndarray):
    """
    Persistence curve: of everyone who ever started therapy, what fraction
    is still on therapy N months after THEIR OWN start (not calendar month)
    — the standard way persistence/adherence curves are read.
    """
    apply_style()
    started_mask = therapy_start_month >= 0
    starts = therapy_start_month[started_mask]
    disc = discontinue_month[started_mask]
    max_tenure = int(p.N_MONTHS)

    # Only patients who started therapy early enough in the 36-month window
    # can be OBSERVED at a given tenure (someone who started month 30 can
    # never be observed at tenure 20). As tenure grows the eligible
    # denominator shrinks to just the earliest starters, which gets noisy
    # and eventually tiny — plotting past that point shows sampling noise,
    # not a real persistence signal, so the curve is truncated once the
    # denominator drops below a statistical-validity floor.
    MIN_SAMPLE_FOR_DISPLAY = 300
    persistence = []
    valid_tenures = []
    for tenure in range(0, max_tenure + 1):
        eligible = starts <= (p.N_MONTHS - tenure)
        n_eligible = int(eligible.sum())
        if n_eligible < MIN_SAMPLE_FOR_DISPLAY:
            break
        still_on = eligible & ((disc < 0) | (disc - starts > tenure))
        persistence.append(100 * still_on.sum() / n_eligible)
        valid_tenures.append(tenure)

    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    ax.plot(valid_tenures, persistence, color=CATEGORICAL[2], linewidth=2.2)
    ax.annotate(
        f"Truncated at tenure month {valid_tenures[-1]} — fewer than\n{MIN_SAMPLE_FOR_DISPLAY} simulated patients are old enough\nto observe beyond this point",
        xy=(0.02, 0.04),
        xycoords="axes fraction",
        fontsize=8,
        color=INK_MUTED,
    )
    ax.axvline(p.TITRATION_MONTHS_TO_MAINTENANCE, color=INK_MUTED, linewidth=1, linestyle=":")
    ax.annotate(
        f"End of titration\n(month {p.TITRATION_MONTHS_TO_MAINTENANCE})",
        xy=(p.TITRATION_MONTHS_TO_MAINTENANCE, 95),
        fontsize=9,
        color=INK_SECONDARY,
    )
    ax.set_xlabel("Months since therapy start")
    ax.set_ylabel("Simulated patients still on therapy (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Persistence curve (time since individual therapy start)", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "persistence_curve.png")
    plt.close(fig)


def plot_discontinuation_by_tenure(tenure_at_discontinuation: np.ndarray):
    apply_style()
    values = tenure_at_discontinuation[tenure_at_discontinuation >= 0]
    max_month = int(values.max()) if len(values) else 1
    bins = np.arange(1, max_month + 2)
    counts, _ = np.histogram(values, bins=bins)

    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    bar_colors = [CATEGORICAL[6] if m <= p.TITRATION_MONTHS_TO_MAINTENANCE else CATEGORICAL[0] for m in bins[:-1]]
    ax.bar(bins[:-1], counts, color=bar_colors, width=0.85)
    ax.axvline(p.TITRATION_MONTHS_TO_MAINTENANCE + 0.5, color=INK_MUTED, linewidth=1, linestyle=":")
    ax.annotate("Titration window", xy=(p.TITRATION_MONTHS_TO_MAINTENANCE - 1.5, counts.max() * 0.95), fontsize=9, color=INK_SECONDARY)
    peak_month = int(bins[:-1][np.argmax(counts)])
    ax.annotate(
        f"Peak: month {peak_month}",
        xy=(peak_month, counts.max()),
        xytext=(10, 8),
        textcoords="offset points",
        fontsize=9,
        color=INK_SECONDARY,
    )
    ax.set_xlabel("Months of therapy completed at discontinuation")
    ax.set_ylabel("Simulated discontinuations")
    ax.set_title("When discontinuations happen — emergent from the hazard structure", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "discontinuation_by_tenure.png")
    plt.close(fig)


def plot_pa_funnel(funnel: dict):
    """
    NOTE: these four counts are NOT nested subsets of each other (many
    "ever reached therapy" patients bypassed PA entirely via direct
    cash-pay, and many "ever abandoned" patients never submitted a PA
    either) — this is a set of independent cohort-outcome counts, not a
    sequential funnel, and is titled and ordered accordingly rather than
    implying strict narrowing.
    """
    apply_style()
    steps = [
        ("Eligible cohort", p.N_ELIGIBLE_COHORT),
        ("Ever abandoned", funnel["ever_abandoned"]),
        ("Ever reached therapy", funnel["ever_reached_therapy"]),
        ("PA submitted", funnel["pa_submitted"]),
    ]
    labels = [s[0] for s in steps]
    values = [s[1] for s in steps]

    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    ax.barh(labels, values, color=CATEGORICAL[0])
    for i, v in enumerate(values):
        ax.text(v + max(values) * 0.01, i, f"{v:,}", va="center", fontsize=9, color=INK_SECONDARY)
    ax.set_xlabel("Simulated individuals, cohort-to-date (independent counts, not a nested funnel)")
    ax.set_title("Cohort outcomes to date", loc="left", fontsize=13, color="#0b0b0b")
    fig.tight_layout()
    fig.savefig(FIGURES / "access_funnel.png")
    plt.close(fig)


# ===========================================================================
# Main
# ===========================================================================

def main():
    rng = np.random.default_rng(p.RANDOM_SEED + 1)  # distinct stream from Part 1

    cohort = build_cohort(rng)
    sim = simulate(cohort, rng)

    monthly_counts = pd.DataFrame(sim["monthly_state_counts"])
    funnel = compute_pa_funnel(cohort, sim)

    plot_state_composition(monthly_counts)
    plot_persistence_curve(monthly_counts, sim["therapy_start_month"], sim["final_state"], sim["tenure_at_discontinuation"])
    plot_discontinuation_by_tenure(sim["tenure_at_discontinuation"])
    plot_pa_funnel(funnel)

    # ---- 12/24/max-month cumulative discontinuation among those who ever started therapy ----
    # therapy_start_month is 1-indexed (earliest possible start is month 1), so
    # in an N_MONTHS-long simulation the longest tenure ANYONE can be observed
    # for is N_MONTHS - 1 (a month-1 starter, tracked through the final month).
    # Reporting a horizon equal to N_MONTHS itself would require someone to
    # have started at "month 0", which cannot happen — that horizon's eligible
    # cohort is provably empty on every run, not just occasionally small, so
    # the third horizon is capped at that true maximum rather than N_MONTHS.
    started = sim["therapy_start_month"] >= 0
    tenure_at_disc = sim["tenure_at_discontinuation"]
    max_observable_horizon = p.N_MONTHS - 1
    cum_disc_by_month = {}
    for horizon in (12, 24, max_observable_horizon):
        # cohort of patients who started therapy at least `horizon` months before the model end
        cohort_for_horizon = started & (sim["therapy_start_month"] <= p.N_MONTHS - horizon)
        discontinued_within_horizon = cohort_for_horizon & (tenure_at_disc >= 0) & (tenure_at_disc <= horizon)
        denom = int(cohort_for_horizon.sum())
        cum_disc_by_month[f"month_{horizon}"] = {
            "n_eligible_for_this_horizon": denom,
            "cumulative_discontinuation_rate": (
                float(discontinued_within_horizon.sum() / denom) if denom > 0 else None
            ),
        }

    peak_discontinuation_month = None
    if (tenure_at_disc >= 0).any():
        vals = tenure_at_disc[tenure_at_disc >= 0]
        peak_discontinuation_month = int(np.bincount(vals).argmax())

    results = {
        "random_seed": p.RANDOM_SEED + 1,
        "n_eligible_cohort": p.N_ELIGIBLE_COHORT,
        "n_months": p.N_MONTHS,
        "monthly_state_counts": monthly_counts.to_dict(orient="records"),
        "monthly_on_therapy_channel_mix": sim["monthly_on_therapy_channel_mix"],
        "monthly_on_therapy_payer_mix": sim["monthly_on_therapy_payer_mix"],
        "monthly_on_therapy_joint_mix": sim["monthly_on_therapy_joint_mix"],
        "pa_funnel": funnel,
        "cumulative_discontinuation_by_horizon": cum_disc_by_month,
        "peak_discontinuation_tenure_month": peak_discontinuation_month,
        "final_month_snapshot": monthly_counts.iloc[-1].to_dict(),
    }

    with open(OUTPUTS / "part2_access_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)

    print("Part 2 — access and uptake model complete.")
    print(f"  Cohort: {p.N_ELIGIBLE_COHORT:,} simulated eligible individuals, {p.N_MONTHS} months")
    print(f"  PA submitted: {funnel['pa_submitted']:,}")
    print(f"  Ever reached therapy: {funnel['ever_reached_therapy']:,}")
    print(f"  Ever abandoned: {funnel['ever_abandoned']:,}")
    print(f"  Final month snapshot: {monthly_counts.iloc[-1].to_dict()}")
    for horizon in (12, 24, max_observable_horizon):
        d = cum_disc_by_month[f"month_{horizon}"]
        rate = d["cumulative_discontinuation_rate"]
        rate_str = f"{rate:.1%}" if rate is not None else "n/a (no cohort old enough)"
        print(f"  Cumulative discontinuation at {horizon}mo (n={d['n_eligible_for_this_horizon']:,}): {rate_str}")
    print(f"  Peak discontinuation tenure month: {peak_discontinuation_month} (titration window ends month {p.TITRATION_MONTHS_TO_MAINTENANCE})")
    print(f"  Wrote: {OUTPUTS / 'part2_access_results.json'}")
    print(f"  Figures: {FIGURES}")


if __name__ == "__main__":
    main()
