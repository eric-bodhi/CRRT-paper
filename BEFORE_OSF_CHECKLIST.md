# Before OSF pre-registration — checklist

Plan Part 12 and the 2026-10-02 decision ("Novelty rests on the task and the
outcome definition") require pre-registration on OSF **before any model is
fit**. Every box below is closed before the registration is submitted. Written
2026-10-04.

## 0. Hold the line until submission

Part 12 originally said "before you look at outcome data". That point has
passed: stages 2–6 of `run_all.sh` print aggregate label counts for both
outcomes, primary and every sensitivity variant. The binding deadline is now
the one in `docs/decisions.md`: before any model is fit. Until the
registration is submitted:

- [ ] No model is fit (stages 7–9 stay unimplemented on `main`).
- [ ] No feature–outcome association is computed: no univariate AUROC, no
      event-rate-by-feature-bin table, no plot of a feature split by label.
- [ ] No comparator is scored against the label: not the Hu 2026 pressure
      rule, not nurse-charted `Clots Increasing`.

## 1. Disclosure of prior knowledge of the data

The registration states what was seen before it was written. Disclosing only
`docs/feasibility.md` is no longer enough.

- [ ] **Seen** — list each:
  - feasibility counts and event rates (`docs/feasibility.md`)
  - the STROBE flow (`docs/strobe.md`)
  - label counts and distributions for circuit failure and hypophosphatemia,
    primary and every sensitivity variant (stages 4 and 6)
  - feature coverage (stage 5)
  - itemid value distributions (`docs/itemids.md`)
- [ ] **Not seen** — state explicitly: any feature–outcome association, and
      any model or comparator performance.

## 2. Gates from the decision log

- [x] Yang 2024 (PMID 38704337) read in full; their clotting and circuit
      definitions confirmed and logged in `docs/decisions.md`
      (2026-10-02, "Before locking"). Done 2026-10-05: see "Yang 2024 read
      in full: the framing stands".

## 3. Lock every open value in `config/config.yaml`

Each one gets a dated entry in `docs/decisions.md` (Part 14). Done
2026-10-07: see "Validation and leakage values locked".

- [x] `validation.outer_folds` (5)
- [x] `validation.inner_folds` (3)
- [x] `validation.bootstrap_iterations` (2,000; CIs only, no optimism
      correction — for the authors to confirm)
- [x] `validation.temporal_split_anchor_year_group` (`2020 - 2022`)
- [x] `evaluation.shuffled_label_control.auroc_tolerance` (0.02, two-sided).
      This is the leakage tripwire; it is fixed before any result exists to
      tune it against.
- [x] `blanking_minutes` — 30 with 60 as sensitivity, locked and the
      UNLOCKED marker removed.
- [x] `grep -n "UNLOCKED\|: null" config/config.yaml` returns nothing that
      shapes the cohort, a label, a feature window or an evaluation cut-point
      (only the header's explanation of the marker).

## 4. Pre-specify contribution 3: "does ML add anything"

This is the claim a reviewer will hold against the registration. Done
2026-10-07: see "Contribution 3 pre-specified" in `docs/decisions.md`.

- [x] One primary performance metric named: event-level sensitivity at
      matched alert volume, for gradient boosting on the primary label and
      horizon, pooled out-of-fold. AUPRC stays the headline discrimination
      metric and does not decide.
- [x] The test that decides "beats the comparator" named: a
      patient-clustered bootstrap CI on the paired difference, with a lower
      bound above 0. The model must beat all three arms (intersection–union,
      no correction).
- [x] Hu 2026 rule: reported both as published (derived BFR/TFR, which
      match Hu's formulas, so no offset) and recalibrated. Recalibration
      picks one Youden-optimal threshold per Δ inside each outer training
      set.
- [x] `Clots Increasing` comparator: alerts from its first entry on the
      circuit until the circuit ends.
- [x] Stated in advance: if the model does not beat both comparators, that is
      reported as the finding.

## 5. Decision rules written as rules

- [ ] Label adjudication: the ~150-circuit sample, who adjudicates, and the
      kill rule — κ < 0.6 drops circuit failure to secondary and promotes
      hypophosphatemia (Part 13, week 9). There is no clinical mentor yet,
      so adjudication follows model development (decision 2026-10-04,
      "Clinical review waits for a clinical mentor"). Three clinical
      co-investigators joined 2026-12-01: two split the sample and a third
      reads a stratified fifth of it again (decision 2026-12-01, "Two
      readers split the sample"). The registration says so, names who holds
      each role once assigned, and states the two safeguards:
  - [ ] the sample is drawn and frozen with the fixed seed before any
        model is fit;
  - [ ] the adjudicator is blinded to model scores and comparator alerts.
- [x] Adjudication sample: stratified, 40 / 25 / 45 / 40 by ending class,
      κ weighted back to the frame (decision 2026-10-04, "Adjudication
      sample"). Drawn and frozen 2026-10-04.
- [ ] Quote the sample's fingerprint
      (`a1d751af9f20e8cf6579c1ea290f062bd56c0b8ad022dcb18663885dffc99d24`) in
      the registration, and check that stage 3b still prints it.
- [ ] Quote the reader assignment's fingerprint
      (`44acf0570358b54e84515c641dd1ca111664d741c32725408d65a7f27269a36d`)
      the same way. Drawn and frozen 2026-12-01.
- [x] κ rules (decision 2026-10-04, "Kappa rules for adjudication"). Copy
      them into the registration:
  - the kill rule reads the point estimate of the frame-weighted κ for the
    primary label, against the two split readers' verdicts, one per
    circuit; the CI is reported, and does not decide;
  - κ between the overlap reader and the split reader, and the primary
    label's κ for each split reader, are reported and decide nothing;
    disagreements are not re-adjudicated (decision 2026-12-01);
  - an "unclear" verdict counts as not a clot; the unclear share per
    stratum and κ without them are reported as secondary numbers;
  - κ for the sensitivity label, the PPV of `clotted` and the clot share
    among `undocumented` and `clots_increasing` are reported, and none of
    them can replace the primary label;
  - κ is weighted back to the frame of the four strata, every included
    circuit that does not end in death. Death endings are labelled
    non-events but not adjudicated (decision 2026-10-17, "Death is a
    competing ending").
- [ ] Plausibility bounds: data-derived until clinical review; a bound
      changed after registration is reported as a deviation.
- [ ] Event-count kill rule: the minimum event count below which the paper
      becomes descriptive epidemiology (Part 13, week 14). Give the number.
- [ ] Unclear terminations: primary and sensitivity handling
      (`unclear_handling_sensitivity`).

## 6. Confirmatory vs exploratory

Done 2026-10-17: see "Confirmatory, secondary and exploratory analyses" in
`docs/decisions.md`. Copy its three lists into the registration.

- [x] **Confirmatory:** the comparison against both comparators on circuit
      failure at the primary horizon (contribution 3); the frame-weighted κ
      and its kill rule; incident hypophosphatemia below 2.0 mg/dL, as an
      estimate and compared against the last known phosphate. Not *severe*
      hypophosphatemia, which is descriptive only.
- [x] **Exploratory:** contribution 4 (AUROC inflation from circuit-level
      splits and from pressure in the label), SHAP, subgroups, group
      ablation. The ablation stays exploratory, with its feature split fixed.
- [x] Hypophosphatemia registered in full regardless of packaging, so that
      splitting it into its own short paper at drafting does not break the
      registration.
- [x] Decide whether hypophosphatemia gets a simple comparator. Done
      2026-10-17: yes, the last known phosphate, confirmatory, paired
      difference in AUPRC (see "Hypophosphatemia is compared against the
      last known phosphate"). Copy its table into the registration.

## 7. Every sensitivity analysis listed by name

One line each in the registration, so none reads as post hoc. Current
`*_sensitivity` keys in `config/config.yaml`:

- [ ] `esrd_handling_sensitivity`
- [ ] `same_admission_icd_sensitivity`
- [ ] `gap_hours_sensitivity`
- [ ] `max_downtime_hours_sensitivity`
- [ ] `horizon_hours_sensitivity`
- [ ] `blanking_minutes_sensitivity`
- [ ] `event_classes_sensitivity`
- [ ] `unclear_handling_sensitivity`
- [ ] `repletion_handling_sensitivity`
- [ ] `death_handling_sensitivity` (decision 2026-10-17): death censored
      instead of competing, both outcomes.
- [ ] `inputevents` anticoagulation (decision 2026-10-04): circuit
      failure, eras 2008–10 to 2017–19 only, compared with the primary
      feature set on the same eras and folds. It also carries the
      norepinephrine-equivalent dose (decision 2026-10-04, "Hemodynamic
      features"). Its config key lands with stage 8, so it is not in the
      grep below — list it by hand.
- [ ] Re-run the grep before submitting in case keys were added.

## 8. Documents to attach

- [ ] `docs/crrt_protocol.pdf` rebuilt as **v1.0** from the decision log.
      v0.1 is stale: it still defines sessions by a >2 h gap (superseded by
      filter identity, 2026-10-02) and predates the phosphate repletion
      handling (2026-10-03).
- [ ] TRIPOD+AI checklist filled in as a design specification (Part 12).
- [ ] PROBAST+AI self-assessment (Part 12).
- [ ] `config/config.yaml` and an export of `docs/decisions.md`.
- [ ] A git tag (e.g. `prereg-v1`) on `main`; its commit hash quoted in the
      registration. Optionally a Zenodo DOI for that tag.
- [ ] Files uploaded directly to OSF storage, not only linked through the
      GitHub add-on, so the registered snapshot is unambiguous.

## 9. Data and anonymity rules

- [ ] Only aggregate counts appear, every cell under
      `reporting.small_cell_threshold` suppressed. No row-level values, no
      identifiers, no timestamps (Part 1.4, DUA).
- [ ] Authors are the two investigators only. No tool attribution in the
      registration text, the attached files, or their metadata (check the
      PDF's Author/Creator fields).

## 10. Submission choices

- [ ] Template: OSF **Preregistration for Secondary Data Analysis**
      (van den Akker et al.) — it has the prior-knowledge questions section 1
      answers.
- [ ] Embargo or public now decided and logged. An embargo (up to 4 years)
      keeps the circuit definition private until submission; public now
      strengthens the priority claim. The timestamp counts either way.

## 11. The survival framing

Added 2026-10-13: see "Survival framing adopted, independent censoring
declined" in `docs/decisions.md`.

- [ ] The faculty mentor has answered on competing endings in place of
      independent censoring, and the answer is logged.
- [x] Death decided and logged: censored (as now) or a competing ending,
      with the other choice as a sensitivity analysis listed in §7. Done
      2026-10-17: a competing ending, censored as the sensitivity
      analysis (see "Death is a competing ending").
- [ ] The registration states the estimand: the H-hour cumulative incidence
      of documented clotting, with other endings competing.
- [ ] The registration specifies rung 2 as the landmark, competing-risks
      discrete-time model.

## 12. Close the 2026-12-09 review

Added 2026-12-09: see `docs/pre_osf_review.md` and "Pre-registration review"
in `docs/decisions.md`. Each box closes with a dated entry in the log.
Findings 1, 2, 3, 5, 6 and 7 change what the registration says or registers,
so they close before submission.

- [ ] Finding 1: §1 rewritten. "Seen" adds feasibility §2.4 (pressure change
      by how circuits end), §2.5 (nurse charting by how circuits end, which
      is the `Clots Increasing` comparator's sensitivity), the
      clotted-circuit pressure rates behind `pressure_clip_margin_mmhg`
      (2026-10-03) and catheter site by how circuits end (2026-10-04,
      "Access features"). The registration says the nurse rule's window and
      the clip margin were chosen after seeing them. §0's second and third
      boxes cannot be ticked as written.
- [ ] Finding 2: the clinical answer on a mid-circuit `Clotted`
      (2026-11-29) and the label rule for a documented clot inside the
      window, logged. If circuits change, the new adjudication frame and
      fingerprint are logged before registering.
- [ ] Finding 3: Phoxillum (230083, 230084) and ongoing phosphate
      supplementation built as features, or the reason they are not logged;
      whether Phoxillum is a registered subgroup decided.
- [ ] Finding 4: the queries behind contribution 2's numbers (feasibility
      §2.2, §2.4) and the Yang rates (2026-10-05) in the pipeline, or those
      numbers kept out of the manuscript.
- [ ] Finding 5: every table the registration copies from the log
      regenerated on the current tables.
- [ ] Finding 6: the 4 h floor kept with a stated reason, or changed, and
      logged.
- [ ] Finding 7: whether the segment-gap analyses stay decided (left open in
      2026-10-04, "Sensitivity analyses") before §7 is copied.
- [ ] Finding 8: `test/per-patient-joins` pushed and merged.
- [ ] Finding 9: the calcium-ratio pairing rule decided; the circuit-start
      dependency stated.
- [ ] Finding 10: the `labevents` itemids listed where the itemid review
      lives; the fingerprint description of 2026-12-01 amended.
- [ ] The six questions for the faculty mentor in the review answered and
      logged.
- [ ] The event-count kill rule (§5) given its unit.
- [ ] arXiv 2602.22902 verified and cited in Part 3.1 of the outline.
- [ ] Circuit audit C1 (2026-12-10): the reused New Filter fixed, the
      adjudication sample and assignment re-frozen with new fingerprints and
      logged; or the reason it stays logged.
- [ ] Circuit audit C2 and C3: the clinical answers on a restart after
      `Discontinued` and on a clot shared with a short replacement filter,
      logged with the label or circuit rule they lead to.
- [ ] Circuit audit C4: whether `death` and `last_of_stay` ignore later
      circuits and short fragments, decided.

## After submission

- Any change goes in as an OSF update with a dated rationale, mirrored in
  `docs/decisions.md`.
- The manuscript reports every deviation from the registration.
