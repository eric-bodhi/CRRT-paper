# Pre-registration review, 2026-12-09

A read-only review of `main` at 4e3cbe5, before the OSF registration and
before any model is fit. Its scope, in order: leakage, labels, docs against
code, tests, reproducibility, and readiness for registration. It read
CLAUDE.md, the outline, `docs/decisions.md`, `docs/data_dictionary.md`,
`config/config.yaml`, `BEFORE_OSF_CHECKLIST.md`, every file under `src/`,
`sql/` and `tests/`, and `run_all.sh`. It ran the project check and the full
test suite, aggregate queries against `data/crrt.duckdb`, and one synthetic
leakage test. Nothing in the pipeline was changed.

Data rules (2026-10-02, "Aggregate results are exempt"): every query printed
aggregates only, every count from 1 to 9 is shown as `<10`, and nothing under
`data/adjudication/` was opened.

Line numbers refer to 4e3cbe5. Entries of `docs/decisions.md` are cited by
date and title, as the log cites itself. The queries and the synthetic test
are in the appendix, so every number here can be produced again.

## Bottom line

The project is feasible. The cohort, circuits, labels and seven feature
tables are built, the stored tables match the code, both outcomes have events
to spare, and the features use only data stored by *t* apart from one
negligible case. No finding below inflates performance, and none is fatal.

Six findings change what the registration says or registers, so they must be
settled before it is submitted: 1, 2, 3, 5, 6 and 7. So must the faculty
mentor's answers to the questions below. The rest can follow.
`BEFORE_OSF_CHECKLIST.md` §12 lists each as a box.

The risks to the paper are label validity, the size of what remains, and
time ("Feasibility", at the end).

## Checks run

| Command | Result |
|---|---|
| `.claude/check` (`uv run pytest -x --ignore=tests/test_adjudication_viewer.py`) | 378 passed in 12.84 s, exit 0 |
| `uv run pytest -rs` (full suite) | 416 passed in 67.40 s, none skipped |
| `uv run ruff check .` | All checks passed |
| `python3 scripts/check_repo.py files` and `commits HEAD` | exit 0 |
| `uv lock --check` | lockfile current |
| The eleven test files of branch `test/per-patient-joins`, against main's code | 238 passed |

## Findings, worst first

Ranked by how much each would hurt the paper if a journal reviewer found it.

### 1. The registration plan says no outcome association was seen; the repo shows otherwise

`BEFORE_OSF_CHECKLIST.md:17-20` holds the line that no feature–outcome
association is computed and no comparator is scored against the label.
`:34-35` has the registration state that neither was seen. Both had been
computed by then, and two design choices were made after seeing them:

- `docs/feasibility.md:174-186`: the change in filter pressure, TMP and
  pressure drop over each circuit, by how it ended. Pressure drop rose more
  than 20 mmHg in 0.69 of documented clots, against 0.23 to 0.35 of other
  endings.
- `docs/feasibility.md:200-213`: `Clots Increasing` charted in the 6 h before
  22% of documented clots and 1–2% of other endings; `Clots Present`, 0.54
  against 0.32–0.35. These are the nurse comparator's sensitivity and
  false-alert rate.
- 2026-10-03, "Plausibility bounds for the CRRT machine items": out-of-range
  raw pressures are 0.63% of rows in the last 3 h of clotted circuits
  against 0.056% elsewhere. That chose `pressure_clip_margin_mmhg`
  (`config/config.yaml:567-573`).
- 2026-10-07, "Contribution 3 pre-specified": the nurse rule stays on until
  the circuit ends, in part because it precedes only 22% of clots and a
  shorter window "would turn the comparator into a straw man".
- 2026-10-04, "Access features": catheter site known in 8.0% of rows of
  circuits that end in death, none of those that end at ICU discharge, and
  38.6–60.1% of the rest.

Effect: no number changes. A registration that says "not seen" would be
contradicted by this public log, and the comparator's window and one
preprocessing rule were chosen with the outcome in view. Disclosing them
costs little; a reviewer who found them undisclosed would discount the
registration as a whole.

Verified, from the documents.

### 2. Documented clots inside the prediction window are labelled negative

A row is labelled by how its circuit ended
(`sql/circuit_failure_labels.sql:166-172`). A `Clotted` entry charted
mid-circuit stops scoring from when it is stored (`:85-94`, `:145`). The rows
before it keep a negative label even when the entry falls inside their
window. 2026-11-29, "Circuit-failure rows" (item 3) left this unfixed and put
the deciding question to the clinical co-investigators: is a mid-circuit
`Clotted` a lost filter?

Query A: 857 labelled negative rows, in 164 circuits and 142 patients, have
a 224146 `Clotted` charted in (*t*, *t* + 6 h]. By termination class:
`clotted` 283 (the circuit's final clot is beyond the window),
`long_running` 261, `undocumented` 96, `crrt_ended` 57, `death` 54,
`clots_increasing` 50, `stopped_then_restarted` 44,
`procedure_or_line_change` 12. There are 7,624 positive rows.

Effect: label noise about a ninth the size of the positive class. It biases
toward the null and does not inflate performance. But the registered
estimand is the cumulative incidence of documented clotting in (*t*, *t* + H],
and these rows contradict it as written. If the clinical answer is "yes",
circuits end at such entries, which changes termination classes and the
frame of the frozen adjudication sample. After registration that is a
deviation, and it breaks the sample's fingerprint.

Verified (query A).

### 3. Phoxillum and ongoing phosphate supplements are not features

2026-10-03, "Hypophosphatemia prediction rows": "Phoxillum is a feature and a
stratifier, not a censor… The feature stage carries it from 230083/230084."
2026-10-03, "Phosphate repletion is read from orders": an order started
before *t* means "the patient is already on supplements at *t*. That is a
feature". `docs/feasibility.md:256-258` says the same of Phoxillum. No
feature SQL and no feature config key reads 230083, 230084, 225976 or
`prescriptions`; 225976 appears only in the sweep's recall list
(`config/config.yaml:140`). The feature stage is described as complete
(`src/crrt/features.py:3`, `run_all.sh:57-64`).

Effect: the confirmatory hypophosphatemia model cannot see the two most
direct inputs to phosphate balance on CRRT other than phosphate itself.
Phoxillum appears only in 2020–22 (174 of 882 stays, feasibility §3), so the
temporal test era carries a driver the model cannot see. No Phoxillum
subgroup is registered.

Verified (search of `sql/`, `src/` and the feature keys of the config).

### 4. Numbers behind contribution 2 cannot be reproduced from the repo

`run_all.sh` is meant to reproduce every number in the paper (CLAUDE.md;
Part 2.4). Three sets of numbers the paper will use come from outside it:

- The validation of circuits against terminal pressure (feasibility §2.4),
  which contribution 2 names (Part 3.1), and the gap-rule result that
  motivates it (feasibility §2.2: under the 2 h gap rule, 43% of circuits
  ≥4 h end with no termination documentation). They come from scripts in
  `data/feas/scripts/`, which is gitignored. Nothing in `src/`, `sql/` or
  `run_all.sh` computes them.
- The Yang comparison rates (2026-10-05, "Yang 2024 read in full"): "an
  exploratory query, not part of `run_all.sh`", which the entry says to use
  "when the manuscript contrasts event rates".
- Stages 7–10 (`run_all.sh:73-79`), not yet written.

Effect: a credentialed reader cannot regenerate the evidence for a stated
contribution. `docs/feasibility.md` itself calls its numbers planning numbers,
not paper numbers.

Verified.

### 5. Tables the registration will copy are out of date

2026-11-29 changed the scored and labelled rows. The stored tables reflect
it exactly: query J gives 286,569 scored, 7,624 positive and 279,492
labelled rows, the entry's "After" column, and all ten circuit-failure
sensitivity schemas carry the same rules (query I). Earlier tables in the log
were not regenerated, and the checklist has the registration copy some of
them.

- 2026-10-07, "Validation and leakage values locked": the 2020–22 test era
  has 2,147 positive of 67,886 labelled rows. Query K now gives 1,836 of
  59,040.
- Also out of date: the results table of 2026-10-04, "Sensitivity analyses";
  the counts of 2026-10-17, "Death is a competing ending"; the per-fold
  numbers of 2026-10-07 and `config/config.yaml:799-800`; every coverage
  table on 317,028 scored rows.
- The shuffled-label tolerance still holds. The null SE of AUROC is now
  0.0034 for the primary and 0.0048 at horizon 3 h (3,718 events), so 0.02
  is 4.2 SE where 2026-10-07 computed 4.4.

Effect: counts misstated in the registration, caught by anyone who reruns
stage 6.

Verified (queries I, J, K).

### 6. The 4 h floor selects circuits on how long they ran

`sql/crrt_cohort.sql:102` and `:131-134` exclude a circuit whose final
duration is under `cohort.min_session_duration_hours`
(`config/config.yaml:155`). Final duration is unknown while the circuit runs.
The log rejects such selection elsewhere: an upper limit "would select on
total duration, which is unknown while the circuit runs" (2026-10-02,
"Cohort rules"), and "Censoring by nulling the window selects rows on the
future" (2026-10-17, "Death is a competing ending"). The floor's stated
reason is documentation artefacts, with 841 circuits under 1 h (2026-10-02,
"Primary event, unclear and death handling, ESRD, duration floor, feature
windows").

Query H: with the 2 h warm-up and 30 min blanking, only a circuit longer
than 2.5 h can have a row past both. The floor removes 192 circuits of
2.5–4 h in 180 patients. 46 of them ended `clotted` (24%, against 20% of included
circuits), and 98 started with a New Filter, so they are not plainly
artefacts. Below 2.5 h are 841 circuits under 1 h (144 clotted) and 282 of
1–2.5 h (42 clotted); they would have no scored rows either way.

Effect: the earliest clots leave the study, 46 event circuits against 1,562
circuits with a positive row. A small count; a reviewer applying the paper's
own rule will object in principle.

Verified (query H).

### 7. The segment-gap analyses mostly vary which rows are scored

`sessionization.gap_hours` cuts machine charting into segments
(`src/crrt/circuits.py:34`) and is also the downtime rule that decides whether
a row is scored (`src/crrt/outcomes.py:51`). Since downtime reads machine
charting stored by *t* (2026-11-29), changing the gap mostly changes which
rows are scored. 2026-10-04, "Sensitivity analyses" left open whether the gap
analyses stay; checklist §7 lists them for registration.

Query I: downtime rows are 31,664 in the primary, 109,532 at a 1 h gap and
4,703 at 4 h. Scored rows are 286,569, 206,351 (28% fewer) and 311,387.

Effect: registered as circuit-definition analyses, they would misdescribe
what they vary. `max_downtime_*` is the circuit-definition analysis.

Verified (query I).

### 8. The cross-patient and cross-stay tests on main cannot fail

In `tests/test_lab_features.py:147` and the matching tests
(`test_anticoag_features.py:218`, `test_machine_features.py:157`,
`test_access_features.py:186`, `test_hemodynamic_features.py:181`,
`test_static_features.py:166`, and the last-dialysis, tunneled-catheter and
earlier-admission ICD tests in `test_cohort.py`), the other patient or stay
has no circuit. The SQL's prefilter (for example `sql/lab_features.sql:49`)
drops its rows before any join runs, so the test passes whatever the join
does. The local branch `test/per-patient-joins` (9f54f5b; not pushed, not
merged) gives the other side a circuit. Its eleven test files, run against
main's code from a copy outside the repo: 238 passed.

Effect: none on any result; the joins are right. CI does not check that rows
stay with their patient and stay.

Verified.

### 9. Two small dependencies on data after *t*

- Calcium ratio. `sql/anticoag_features.sql:141-156` pairs each total calcium
  with the ionized calcium nearest to it within `calcium_pair_minutes` either
  side, chosen among all draws, including ones drawn or stored after *t*. A
  ratio enters only once both results are stored, so no later value enters,
  but which pair exists at *t* can depend on a later draw. The synthetic test
  (appendix O) changes only data first available after a cutoff and rebuilds
  the six time-varying feature tables (590 columns). Four columns changed
  and no others: `calcium_ratio_last`, `_hours_since_last`, `_delta`,
  `_delta_hours`. Query E: 600 of 59,462 pairs wait for a partner stored
  after the total, and in fewer than 10 was another partner already stored.
  `tests/test_anticoag_features.py:263` asserts the documented rule, so it
  cannot catch this.
- Circuit start. A circuit is new when, among other rules, a New Filter is
  charted within `windows_hours.new_filter_at_start` of its start. For 198
  circuits that entry is the only rule that makes the circuit new, and it
  was first stored more than `warmup_hours` after the start (query F). 434
  scored rows, fewer than 10 of them positive, in 128 of those circuits come
  before the entry was stored. At those rows `circuit_hours` and the
  circuit-limited machine windows rest on a later entry.

Effect: negligible in size. They matter only because the paper will claim
that nothing after *t* is used.

Verified (queries E, F; appendix O).

### 10. Documentation gaps

- The 17 `labevents` itemids the pipeline reads are in neither
  `docs/itemids.md` nor `config/itemid_review.yaml`: 50808, 50813, 50882,
  50893, 50912, 50931, 50960, 50970, 50971, 51000, 51006, 51214, 51221,
  51222, 51237, 51265, 51275. Their review exists as prose in the 2026-10-04
  entries "Laboratory features", "Anticoagulation features" and "Hemodynamic
  features". Every `d_items` itemid the pipeline reads is an `include` in
  `docs/itemids.md`.
- 2026-12-01, "Two readers split the sample" describes the assignment
  fingerprint as the SHA-256 of "each reader's
  `review_order,stay_id,circuit_start` lines". The code hashes
  `reader,review_order,stay_id,circuit_start`
  (`src/crrt/adjudication.py:178`), as `docs/data_dictionary.md` says. A hash
  recomputed from the log's wording would not match.

Effect: none on results.

Verified.

## Leakage checklist, item by item

CLAUDE.md and Part 6.4, plus blanking (6.2), warm-up (6.3) and the
shuffled-label control (6.5). No model code exists, so the items that apply
at fit time are not enforced by anything yet.

- No feature computed with information after *t*: enforced. Every
  time-varying value enters at the first prediction time at or after
  `greatest(charttime, storetime)`: `sql/machine_features.sql:75,156-166`,
  `sql/anticoag_features.sql:73,86-96,176`, `sql/lab_features.sql:45,64-65`,
  `sql/access_features.sql:65-66,77-78`,
  `sql/hemodynamic_features.sql:70,89-99,160`,
  `sql/missingness_features.sql:50,70-71`. Static features use only what was
  stored by CRRT start (`sql/static_features.sql:104-135`). The synthetic test
  found the exception in finding 9 and nothing else. No feature SQL reads an
  outcome, end time, length of stay, discharge or duration column.
- Labs read on `storetime`: enforced wherever a lab is read, including
  `known_value` (`sql/hypophos_labels.sql:100`) and the mimic-code concepts,
  which run on views whose times are times of availability
  (`src/crrt/concepts.py:67-88`). Query D: none of the 3,101,511 lab rows or
  7,770,206 chart rows the pipeline reads has a null `storetime`, so
  `greatest()`, which skips nulls in DuckDB, never falls back to `charttime`.
- Nothing derived from length of stay, discharge disposition or total CRRT
  duration: enforced for features; not for the cohort (finding 6).
- No statistics fit on the full dataset: nothing is imputed or scaled yet.
  Two preprocessing choices were set on the full data, test folds and test
  era included: the plausibility bounds (label-blind) and the pressure clip
  margin (chosen with the outcome; finding 1).
- Splits by patient: not enforced; no split code exists, and
  `reproducibility.grouping_key` (`config/config.yaml:30`) is read by
  nothing. Both label tables carry `subject_id`, the feature tables join to
  them on (`circuit_id`, `pred_time`), and the temporal split is by patient by
  construction.
- Class balancing inside folds: not implemented.
- Blanking: enforced at every circuit end, before the label
  (`sql/circuit_failure_labels.sql:144`). A positive row's end falls in
  (*t* + 30 min, *t* + 6 h].
- Warm-up: enforced (`sql/circuit_failure_labels.sql:142`); the first scored
  row is at exactly 2 h. Not applied to hypophosphatemia, by decision
  (2026-10-03).
- Shuffled-label control: not implemented.
  `evaluation.shuffled_label_control` (`config/config.yaml:854-862`) is read
  by nothing.

## Checked and clean

- Labels against the log: the circuit definition and termination classes
  (`sql/crrt_circuits.sql:156-241`), the 72 h censor however the filter ends
  (`sql/circuit_failure_labels.sql:168`), death competing in both outcomes
  and censored only in `death_censor`, and `Clots Increasing` moving the end
  only when it is the event. The hypophosphatemia label matches 2026-10-03
  and 2026-10-17: first low since CRRT start, a known value stored by *t*
  within 24 h, repletion read from new orders.
- Window edges: an end at exactly *t* + H is positive; warm-up is `<`,
  maximum age `>=`, the censor `window_end > censor_time`, downtime `>`; the
  hypophosphatemia window and lookback are as documented. No off-by-one.
- The 86 circuits classed `clotted` by reason item 225956 alone: none has a
  positive row scored after the reason was stored (query B). No reason window
  holds `Clotted` with another value (query C).
- Numbers typed into code: none that sets a threshold or window. The SQL
  literals are 0, 1 and 2, as list indices, counts and on/off tests.
- Data dictionary: every column of every built table is defined.
- Adjudication: the stored sample matches `adjudication_sample_sha256`, and
  drawing again in memory from the stored circuits reproduces both
  fingerprints (appendix N).
- Ties: fewer than 10 phosphate charttimes carry two values on either side
  of 2.0 mg/dL; no CRRT-mode charttime carries two values (query M).
- Chronic dialysis flag: fewer than 10 stays rest on a 225128 last-dialysis
  date inside the same admission and nothing else (query G).
- Environment: `uv lock --check` passes, Python is pinned to 3.12, CI runs
  `uv sync --locked`, `random_seed` is fixed. Suspected only, not observed:
  `src/crrt/build_db.py:94-95` reuses an existing Parquet directory without
  checking that it is complete, and no stage checks the CSVs against
  `SHA256SUMS.txt`.
- Repo hygiene: `scripts/check_repo.py` passes; `docs/crrt_protocol.pdf` has
  empty Author and Title fields.

## Still open in BEFORE_OSF_CHECKLIST.md

- §0: all three boxes. The second and third cannot be ticked as written
  (finding 1).
- §1: both lists. "Not seen" has to be rewritten (finding 1).
- §5: reader roles mapped to people; the two safeguards; both fingerprints
  quoted (both reproduce); the plausibility-bound statement; the
  unclear-handling box (the values exist). The event-count kill rule has a
  number (`cohort.min_events_for_modeling`, 100) but no unit: circuits,
  patients or rows, overall, per fold or in the test era.
- §7: every sensitivity analysis by name, after finding 7 is settled.
- §8: protocol v1.0 (`docs/crrt_protocol.pdf` is the one-page v0.1 of
  2026-09-04), TRIPOD+AI, PROBAST+AI, exports of the config and log, the git
  tag, the upload to OSF storage.
- §9 and §10: every box.
- §11: the faculty mentor's answer on competing endings; the estimand
  statement; the rung 2 specification.
- §12: added with this review.
- Not in the checklist and not visible in the repo: the institutional
  determination letter of Part 1.5, which the outline wants on file before
  submitting anywhere.

## Questions for the faculty mentor

Statistical design questions, raised as questions, not changes.

1. Matching alert volume in contribution 3. Volume is matched in rows, the
   primary metric counts events, and the nurse rule stays on from its first
   entry until the circuit ends (2026-10-07, "Contribution 3 pre-specified").
   A rule that stays on spends its rows on circuits it has already flagged,
   while the model can spread the same number of rows across many circuits.
   Is matching by rows a fair operating point for the paper's one hypothesis
   test, or should volume be matched in alert episodes or circuits flagged?
   Under the primary label the nurse rule's alerts on the 543
   `clots_increasing` circuits also count as false.
2. The hypophosphatemia estimand. The primary label is null when a repletion
   order starts in the window (`sql/hypophos_labels.sql:156`) or no
   phosphate is drawn in it (`:161`). The log rejects nulling rows on future
   events for circuit failure (2026-10-17) and calls the repletion censor
   informative (2026-10-03); it removes 16.4% of scored rows in the test era
   against 7–9% before. What does the confirmatory analysis estimate, and
   does it need weighting for censoring, or a competing or composite
   formulation?
3. The test against a nested comparator. The confirmatory hypophosphatemia
   test is a bootstrap CI on the difference in AUPRC between a model and a
   comparator, the last known phosphate, that the model already contains
   (2026-10-17). Is that a valid test of added value? Testing a difference
   in AUC between nested models has known problems; leads to verify before
   citing: Pepe et al., Stat Med 2013; Demler et al., Stat Med 2012.
4. What κ validates. The readers see the same `Clotted` charting the label is
   built from (2026-10-04, "Adjudication viewer"), so κ largely measures
   agreement with the chart, not with clotting. What can κ ≥ 0.6 be claimed
   to show? The reference is now two readers, expected κ is about 0.64, and
   the kill rule reads the point estimate against 0.6, so it fires about one
   run in five on sampling noise alone (2026-10-04, "Adjudication sample").
   Should the registration state each reader's CRRT experience?
5. Temporal validation. Several feature decisions were made after looking at
   the 2020–22 covariates: D-dimer, the admission-type grouping, the
   norepinephrine-equivalent dose, `inputevents`, the height sources. Does
   that weaken the temporal split as a test of transportability, and how
   should it be disclosed?
6. The shuffled-label control. Permuting labels across rows catches label use
   during fitting. A feature computed with data after *t* says nothing about
   permuted labels, so the control cannot catch that kind of leakage. Is a
   check like appendix O worth registering beside it?

## Feasibility

Feasible. The data can carry the study. What can still sink the paper is
label validity, the amount of work left, and time.

What holds:

- Volume (query L). Circuit failure: 7,624 positive rows in 1,562 circuits
  and 853 patients; the 2020–22 test era alone has 393 event circuits in 194
  patients. Hypophosphatemia: 25,703 positive rows in 1,298 stays and 1,214
  patients, 234 stays and 216 patients of them in the test era. Both clear
  `cohort.min_events_for_modeling` many times over, overall and in each outer
  fold (about 170 circuit-failure event patients per fold).
- The pipeline. Stages 0–6 run end to end, the stored tables match the code,
  the features use only data stored by *t* apart from finding 9, and 416
  tests pass.
- A fallback already registered. If κ falls below 0.6, hypophosphatemia
  becomes primary with its own confirmatory test (2026-10-17). Failing
  everything else, the circuit definition and the complication burden make
  the descriptive paper of Part 13.
- The lane. A non-systematic search on 2026-12-09 found no hourly,
  per-circuit clotting model on MIMIC and no forward-prediction model for
  hypophosphatemia during CRRT. It found one new single-centre preprint:
  arXiv 2602.22902 (February 2026; 796 treatments in one ICU in Florence;
  predictions 10–60 min ahead, made every minute; a label defined by pressure
  thresholds; the split unit not stated). It belongs in Part 3.1 beside the
  other single-centre work, and its label puts pressure in both the label and
  the features, the design contribution 4 describes. Verify it before citing.

What is at risk, most serious first:

1. Label validity. Expected κ sits just above the kill line (question 4),
   more so if the two split readers disagree with each other. Adjudication
   has not started. Reader roles are not yet assigned, and no package goes
   out before each reader's credential and DUA are confirmed (2026-12-01).
   The hand-over rests on a reading of the DUA that PhysioNet has not
   confirmed (2026-10-04, "Hand the pages to a credentialed adjudicator"). If
   PhysioNet disagrees, each reader builds the database on their own machine,
   which was too slow on a laptop when it was tried.
2. What remains. Everything that produces a result is still to be written:
   the fold map, the leakage checks and shuffled-label control, both
   comparators, gradient boosting, the landmark competing-risks rung 2,
   event-level evaluation at matched volume, the patient-clustered bootstrap,
   calibration, decision curves, the temporal split, and every sensitivity
   analysis refit with its own shuffled-label control. The outline put the
   model ladder in weeks 11–14 (Part 13). The first commit is dated
   2026-09-06, so the project is in week 14 with registration still ahead.
   Most of the gap is the outcome definition, which took far longer than the
   3–4 weeks budgeted, and which is the paper's contribution 2.
3. Scope. Everything registered must be run and reported. The plan registers
   two confirmatory tests, about a dozen sensitivity analyses across two
   outcomes with their temporal splits, and four exploratory analyses. Until
   the registration is submitted the list can be shortened without a
   deviation; after, it cannot.
4. Contribution 3's test (question 1). If matching by rows favours the model,
   a reviewer can discount the paper's one hypothesis test.

What would end the modelling paper: κ well below 0.6 together with a
hypophosphatemia model that fails to beat the last known phosphate, or
adjudication becoming impossible (no credentialed reader, or the hand-over
ruled out). The first is unlikely on current evidence, and even it leaves
the descriptive paper.

## Appendix: how each number was produced

Every query ran read-only against `data/crrt.duckdb` as built on 2026-12-01,
through a helper that printed every integer from 1 to 9 as `<10` and nothing
row-level. Literals stand for the config values named beside them: 224146 is
`circuits.system_integrity_itemid`, 225956
`circuits.filter_change_reason_itemid`.

### A. Labelled rows with a `Clotted` charted in (*t*, *t* + H]

H is `prediction.horizon_hours` (6).

```sql
WITH clot AS (
  SELECT stay_id, charttime FROM chartevents WHERE itemid = 224146 AND value = 'Clotted'
)
SELECT l.label, l.termination_class, count(*) AS rows,
       count(DISTINCT l.circuit_id) AS circuits, count(DISTINCT l.subject_id) AS patients
FROM main.circuit_failure_labels l
WHERE l.label IS NOT NULL
  AND EXISTS (SELECT 1 FROM clot c WHERE c.stay_id = l.stay_id
              AND c.charttime > l.pred_time AND c.charttime <= l.pred_time + INTERVAL 6 HOUR)
GROUP BY ALL;
-- Totals: the same with WHERE l.label = false and no GROUP BY.
```

Negative rows by class as in finding 2; 857 in 164 circuits and 142 patients.
6,679 of the 7,624 positive rows have such an entry too. In the rest, the
circuit ends inside the window but its entry falls after the window (an
entry may be charted up to 3 h after the machine stops), or the circuit is
classed by the reason item.

### B. Circuits classed `clotted` by the reason item alone

```sql
SELECT c.end_clotted, c.end_reason = 'Clotted' AS reason_clotted, count(*)
FROM crrt_circuits c JOIN crrt_cohort k USING (circuit_id)
WHERE k.included AND c.termination_class = 'clotted' GROUP BY ALL;

WITH cc AS (
  SELECT c.circuit_id, c.stay_id, c.circuit_end
  FROM crrt_circuits c JOIN crrt_cohort k USING (circuit_id)
  WHERE k.included AND c.termination_class = 'clotted' AND NOT c.end_clotted
),
r AS (  -- circuits.windows_hours.reason_at_end = [2, 6]
  SELECT cc.circuit_id, min(x.charttime) AS reason_at,
         min(greatest(x.charttime, x.storetime)) AS reason_known
  FROM cc JOIN chartevents x
    ON x.stay_id = cc.stay_id AND x.itemid = 225956 AND x.value = 'Clotted'
   AND x.charttime BETWEEN cc.circuit_end - INTERVAL 2 HOUR AND cc.circuit_end + INTERVAL 6 HOUR
  GROUP BY 1
)
SELECT count(*) AS circuits,
       count(*) FILTER (WHERE reason_at < circuit_end - INTERVAL 30 MINUTE) AS charted_early,
       (SELECT count(*) FROM main.circuit_failure_labels l JOIN r USING (circuit_id)
         WHERE l.label AND l.pred_time >= r.reason_known) AS positive_rows_after
FROM cc JOIN r USING (circuit_id);
```

Of 1,674 included `clotted` circuits: 1,525 by System Integrity alone, 63 by
both, 86 by the reason item alone. Of those 86, fewer than 10 have the reason
charted more than 30 min (`prediction.blanking_minutes`) before the end, and
no positive row is scored after a reason was stored.

### C. Reason windows holding `Clotted` with another value

```sql
WITH cc AS (
  SELECT c.circuit_id, c.stay_id, c.circuit_end
  FROM crrt_circuits c JOIN crrt_cohort k USING (circuit_id) WHERE k.included
),
w AS (
  SELECT cc.circuit_id, bool_or(x.value = 'Clotted') AS has_clotted,
         bool_or(x.value <> 'Clotted') AS has_other
  FROM cc JOIN chartevents x
    ON x.stay_id = cc.stay_id AND x.itemid = 225956 AND x.value IS NOT NULL
   AND x.charttime BETWEEN cc.circuit_end - INTERVAL 2 HOUR AND cc.circuit_end + INTERVAL 6 HOUR
  GROUP BY 1
)
SELECT count(*) FROM w WHERE has_clotted AND has_other;
```

None.

### D. Null `storetime` in the rows the pipeline reads

```sql
SELECT count(*), count(*) FILTER (WHERE storetime IS NULL),
       count(*) FILTER (WHERE storetime < charttime)
FROM labevents
WHERE itemid IN (/* every item of features.lab_groups, calcium_labs, hemodynamic_labs */)
  AND valuenum IS NOT NULL
  AND subject_id IN (SELECT subject_id FROM crrt_cohort WHERE included);

SELECT count(*), count(*) FILTER (WHERE storetime IS NULL)
FROM chartevents
WHERE itemid IN (/* features.machine_signals, anticoag_signals, hemodynamic_signals,
                    weight_items, height_items, access_catheter_types, crrt_mode_itemid;
                    circuits.machine_itemids, system_integrity_itemid */)
  AND stay_id IN (SELECT stay_id FROM crrt_cohort WHERE included);
-- datetimeevents for features.access_insertion_date_itemid, the same way.

SELECT greatest(TIMESTAMP '2000-01-01', NULL::TIMESTAMP) IS NULL;  -- false: nulls are skipped
```

Lab rows 3,101,511, none null, 25 stored before drawn. Chart rows 7,770,206,
none null. Insertion-date rows 107,464, none null.

### E. Calcium-ratio partners

Bounds from `features.plausibility_bounds`; 60 is `calcium_pair_minutes`.

```sql
WITH labs AS (
  SELECT subject_id, itemid, charttime, max(greatest(charttime, storetime)) AS avail
  FROM labevents
  WHERE itemid IN (50808, 50893)
    AND subject_id IN (SELECT subject_id FROM crrt_cohort WHERE included)
    AND ((itemid = 50808 AND valuenum BETWEEN 0.6 AND 2.0)
      OR (itemid = 50893 AND valuenum BETWEEN 4 AND 15))
  GROUP BY ALL
),
pairs AS (  -- the pipeline's rule: nearest ionized calcium either side, ties to the earlier
  SELECT t.subject_id, t.charttime AS t_time, t.avail AS t_avail,
         i.charttime AS i_time, i.avail AS i_avail
  FROM labs t JOIN labs i
    ON i.subject_id = t.subject_id AND i.itemid = 50808
   AND i.charttime BETWEEN t.charttime - INTERVAL 60 MINUTE AND t.charttime + INTERVAL 60 MINUTE
  WHERE t.itemid = 50893
  QUALIFY row_number() OVER (PARTITION BY t.subject_id, t.charttime
                             ORDER BY abs(epoch(i.charttime - t.charttime)), i.charttime) = 1
)
SELECT count(*) AS pairs,
       count(*) FILTER (WHERE i_avail > t_avail) AS partner_stored_later,
       count(*) FILTER (WHERE i_avail > t_avail AND EXISTS (
         SELECT 1 FROM labs i2
         WHERE i2.subject_id = p.subject_id AND i2.itemid = 50808
           AND i2.charttime BETWEEN p.t_time - INTERVAL 60 MINUTE AND p.t_time + INTERVAL 60 MINUTE
           AND i2.avail <= p.t_avail AND i2.charttime <> p.i_time)) AS another_already_stored
FROM pairs p;
```

59,462 pairs; 600 wait for a partner stored later; fewer than 10 of those had
another partner already stored.

### F. Circuit starts resting on a New Filter stored late

`windows_hours.new_filter_at_start` is [3, 1], `warmup_hours` 2,
`max_downtime_hours` 6.

```sql
WITH cc AS (
  SELECT c.*, p.circuit_end AS prev_end, p.end_clotted AS prev_clotted,
         p.end_reason AS prev_reason
  FROM crrt_circuits c JOIN crrt_cohort k USING (circuit_id)
  JOIN crrt_circuits p ON p.stay_id = c.stay_id AND p.circuit_no = c.circuit_no - 1
  WHERE k.included AND c.start_reason = 'new_filter'
),
ev AS (
  SELECT cc.*,
         (SELECT min(greatest(x.charttime, x.storetime)) FROM chartevents x
          WHERE x.stay_id = cc.stay_id AND x.itemid = 224146 AND x.value = 'New Filter'
            AND x.charttime BETWEEN cc.circuit_start - INTERVAL 3 HOUR
                                AND cc.circuit_start + INTERVAL 1 HOUR) AS known_at
  FROM cc
),
late_only AS (  -- no other rule starts the circuit
  SELECT * FROM ev
  WHERE known_at > circuit_start + INTERVAL 2 HOUR
    AND circuit_start - prev_end <= INTERVAL 6 HOUR
    AND NOT prev_clotted AND prev_reason IS NULL
)
SELECT (SELECT count(*) FROM late_only) AS circuits,
       count(*) AS scored_rows, count(*) FILTER (WHERE l.label) AS positive_rows,
       count(DISTINCT l.circuit_id) AS circuits_with_rows
FROM main.circuit_failure_labels l JOIN late_only o USING (circuit_id)
WHERE l.scored AND l.pred_time < o.known_at;
```

198 circuits; 434 scored rows, fewer than 10 positive, in 128 circuits. Starts
on `after_clotted` or `after_reason` whose entry was first stored after the
first scored row: fewer than 10 of each.

### G. Chronic dialysis resting on a same-admission last-dialysis date

225128 is `cohort.chronic_dialysis.last_dialysis_itemid`.

```sql
WITH s AS (
  SELECT k.stay_id, any_value(k.hadm_id) AS hadm_id, min(c.circuit_start) AS crrt_start,
         bool_or(k.src_admission_history) AS ah, bool_or(k.src_last_dialysis) AS ld,
         bool_or(k.src_tunneled_catheter) AS tc, bool_or(k.src_prior_admission_icd) AS pi
  FROM crrt_cohort k JOIN crrt_circuits c USING (circuit_id)
  WHERE k.included GROUP BY 1
),
d AS (
  SELECT s.stay_id, bool_and(d.value >= a.admittime) AS all_in_admission
  FROM s
  JOIN datetimeevents d ON d.stay_id = s.stay_id AND d.itemid = 225128 AND d.value < s.crrt_start
  JOIN admissions a ON a.hadm_id = s.hadm_id
  GROUP BY 1
)
SELECT count(*) FROM s JOIN d USING (stay_id)
WHERE s.ld AND NOT (s.ah OR s.tc OR s.pi) AND d.all_in_admission;
```

Fewer than 10 stays.

### H. Circuits the 4 h floor removes

2.5 h is `warmup_hours` plus `blanking_minutes`.

```sql
SELECT CASE WHEN c.duration_hours < 1 THEN 'under 1 h'
            WHEN c.duration_hours < 2.5 THEN '1-2.5 h' ELSE '2.5-4 h' END AS band,
       count(*) AS circuits,
       count(*) FILTER (WHERE c.termination_class = 'clotted') AS clotted,
       count(DISTINCT c.subject_id) AS patients
FROM crrt_circuits c JOIN crrt_cohort k USING (circuit_id)
WHERE k.exclusion_reason = 'under_min_duration'
GROUP BY 1;
-- The 2.5-4 h band again, by start_reason.
```

| Band | Circuits | Clotted | Patients |
|---|--:|--:|--:|
| under 1 h | 841 | 144 | 532 |
| 1–2.5 h | 282 | 42 | 247 |
| 2.5–4 h | 192 | 46 | 180 |

98 of the 192 started with a New Filter.

### I. Sensitivity schemas

For each circuit-failure sensitivity schema `s`:

```sql
SELECT count(*) FILTER (WHERE scored), count(*) FILTER (WHERE label), count(label),
       count(*) FILTER (WHERE not_scored_reason = 'clot_charted'),
       count(*) FILTER (WHERE not_scored_reason = 'downtime')
FROM s.circuit_failure_labels;
```

| Schema | Scored | Positive | Labelled | Clot charted | Downtime |
|---|--:|--:|--:|--:|--:|
| `main` | 286,569 | 7,624 | 279,492 | 3,941 | 31,664 |
| `horizon_3h` | 286,569 | 3,718 | 284,243 | 3,941 | 31,664 |
| `horizon_12h` | 286,569 | 14,221 | 267,295 | 3,941 | 31,664 |
| `blanking_60min` | 282,471 | 6,727 | 275,940 | 3,885 | 31,107 |
| `event_clotted_clots_increasing` | 286,124 | 10,086 | 279,084 | 3,933 | 31,631 |
| `unclear_exclude` | 254,817 | 7,624 | 247,740 | 3,597 | 28,272 |
| `death_censor` | 286,569 | 7,624 | 275,725 | 3,941 | 31,664 |
| `max_downtime_4h` | 288,278 | 7,672 | 281,792 | 3,998 | 29,886 |
| `max_downtime_12h` | 283,608 | 7,522 | 276,306 | 4,126 | 32,999 |
| `segment_gap_1h` | 206,351 | 6,016 | 201,666 | 1,514 | 109,532 |
| `segment_gap_4h` | 311,387 | 7,678 | 303,479 | 5,477 | 4,703 |

### J. The stored primary tables

```sql
SELECT count(*), count(*) FILTER (WHERE scored), count(*) FILTER (WHERE label), count(label),
       count(*) FILTER (WHERE not_scored_reason = 'clot_charted'),
       count(*) FILTER (WHERE not_scored_reason = 'downtime'),
       count(*) FILTER (WHERE not_scored_reason = 'blanking'),
       count(*) FILTER (WHERE censor_reason = 'max_age')
FROM main.circuit_failure_labels;
```

364,036 rows; 286,569 scored; 7,624 positive; 279,492 labelled; 3,941 clot
charted; 31,664 downtime; 5,315 blanking; 7,077 censored at 72 h. The same for
`hypophos_labels`: 364,036 rows, 195,343 scored, 25,703 positive, 172,324
labelled.

### K. Circuit failure by era

```sql
SELECT p.anchor_year_group, count(*) FILTER (WHERE l.label), count(l.label)
FROM main.circuit_failure_labels l JOIN patients p USING (subject_id)
GROUP BY 1 ORDER BY 1;
```

| Era | Positive | Labelled |
|---|--:|--:|
| 2008–10 | 1,712 | 65,366 |
| 2011–13 | 980 | 44,262 |
| 2014–16 | 1,304 | 49,730 |
| 2017–19 | 1,792 | 61,094 |
| 2020–22 | 1,836 | 59,040 |

### L. Events by outcome and split

The test era is `validation.temporal_split_anchor_year_group`.

```sql
SELECT p.anchor_year_group = '2020 - 2022' AS test_era,
       count(*) FILTER (WHERE l.label) AS positive_rows,
       count(DISTINCT l.circuit_id) FILTER (WHERE l.label) AS event_circuits,
       count(DISTINCT l.subject_id) FILTER (WHERE l.label) AS event_patients,
       count(DISTINCT l.subject_id) AS patients
FROM main.circuit_failure_labels l JOIN patients p USING (subject_id)
GROUP BY 1;
-- hypophos_labels the same, counting stay_id for circuits.
```

| | Positive rows | Event circuits or stays | Event patients |
|---|--:|--:|--:|
| Circuit failure, training eras | 5,788 | 1,169 | 659 |
| Circuit failure, 2020–22 | 1,836 | 393 | 194 |
| Circuit failure, all | 7,624 | 1,562 | 853 |
| Hypophosphatemia, training eras | 21,379 | 1,064 | 998 |
| Hypophosphatemia, 2020–22 | 4,324 | 234 | 216 |
| Hypophosphatemia, all | 25,703 | 1,298 | 1,214 |

The 2020–22 era has 512 patients, the training eras 2,052.

### M. Ties

50970 is `outcomes.hypophosphatemia.phosphate_itemid`; 2.0 is `moderate_mg_dl`.

```sql
WITH d AS (
  SELECT subject_id, charttime, min(valuenum) AS lo, max(valuenum) AS hi
  FROM labevents
  WHERE itemid = 50970 AND valuenum IS NOT NULL
    AND subject_id IN (SELECT subject_id FROM crrt_cohort WHERE included)
  GROUP BY 1, 2 HAVING count(*) > 1
)
SELECT count(*), count(*) FILTER (WHERE lo <> hi),
       count(*) FILTER (WHERE lo < 2.0 AND hi >= 2.0)
FROM d;
-- And CRRT mode (features.crrt_mode_itemid): charttimes in included stays
-- with more than one distinct value.
```

149 duplicated phosphate charttimes, 115 with different values, fewer than
10 on either side of 2.0. No CRRT-mode charttime with two values.

### N. Adjudication fingerprints

Run from the repo root; the database is attached read-only.

```python
import duckdb
from crrt import adjudication, config

cfg = config.load()
cf = cfg["outcomes"]["circuit_failure"]
con = duckdb.connect()
con.execute("ATTACH 'data/crrt.duckdb' AS src (READ_ONLY)")
print(adjudication.fingerprint(con, "src.main.adjudication_sample") == cf["adjudication_sample_sha256"])
con.execute("CREATE VIEW crrt_circuits AS SELECT * FROM src.main.crrt_circuits")
con.execute("CREATE VIEW crrt_cohort AS SELECT * FROM src.main.crrt_cohort")
adjudication.draw(con, cfg)
print(adjudication.fingerprint(con) == cf["adjudication_sample_sha256"])
print(adjudication.assignment_fingerprint(con) == cf["adjudication_assignment_sha256"])
```

True, True, True.

### O. Future-perturbation test

Synthetic data only. Builds the six time-varying feature tables with the
repo's SQL and config, then changes only data first available after a cutoff
(values changed, rows dropped, late-stored copies of earlier rows added) and
rebuilds. Every feature cell at a prediction time at or before the cutoff
must be unchanged. Five seeds. Save outside the repo and run with
`uv run python <file>` from the repo root.

```python
"""Leakage check: feature rows at t must not change when only data
first available after a cutoff T0 changes. Synthetic data only; builds the
six time-varying feature tables with the repo's own SQL and config."""
from datetime import datetime, timedelta
import numpy as np
import duckdb
from crrt import config
from crrt import features as F

CFG = config.load()
FC = CFG["features"]
B = FC["plausibility_bounds"]
O = datetime(2150, 1, 1)
STEP = CFG["prediction"]["step_hours"]
def at(h): return O + timedelta(hours=float(h))

# circuits: (circuit_id, subject_id, stay_id, start_h, end_h); 2 and 3 share a stay.
CIRCUITS = [(1, 1, 10, 0, 40), (2, 2, 20, 5, 30), (3, 2, 20, 33, 70)]
T0 = 21.5  # cutoff, hours after origin

num_chart = {**FC["machine_signals"], **FC["anticoag_signals"]}
vital_items = [i for v in FC["hemodynamic_signals"].values() for i in v]
labs = {**{n: i for g in FC["lab_groups"].values() for n, i in g.items()},
        **FC["calcium_labs"], **FC["hemodynamic_labs"]}
cath = [(i, v) for i, m in FC["access_catheter_types"].items() for v in m]

def gen(rng, lo_h, hi_h, n):
    return np.sort(rng.uniform(lo_h, hi_h, n))

def make(seed):
    rng = np.random.default_rng(seed)
    chart, lab, dte = [], [], []
    for cid, subj, stay, s, e in CIRCUITS:
        shared = gen(rng, s - 14, e + 6, int((e - s) * 1.2))
        for itemid in list(num_chart.values()) + vital_items:
            lo, hi = B[itemid]
            times = shared if itemid in num_chart.values() else gen(rng, s - 14, e + 6, int((e - s) * 1.2))
            for h in times:
                v = rng.uniform(lo - 0.1 * (hi - lo), hi + 0.1 * (hi - lo))
                chart.append((subj, stay, at(h), at(h + rng.exponential(0.6)), itemid, None, float(v)))
        for h in gen(rng, s - 3, e + 3, 12):
            chart.append((subj, stay, at(h), at(h + rng.exponential(0.5)), FC["crrt_mode_itemid"],
                          str(rng.choice(["CVVHDF", "CVVH", "CVVHD"])), None))
        for h in gen(rng, s - 30, e + 3, 10):
            i, v = cath[rng.integers(len(cath))]
            chart.append((subj, stay, at(h), at(h + rng.exponential(0.5)), int(i), v, None))
        for h in gen(rng, s - 30, e + 3, 8):
            ins = at(h - rng.uniform(0, 96))
            dte.append((subj, stay, at(h), at(h + rng.exponential(0.5)), FC["access_insertion_date_itemid"], ins))
    for subj in {c[1] for c in CIRCUITS}:
        for itemid in labs.values():
            lo, hi = B[itemid]
            for h in gen(rng, -30, 80, 40):
                v = rng.uniform(lo - 0.1 * (hi - lo), hi + 0.1 * (hi - lo))
                lab.append((subj, at(h), at(h + rng.exponential(1.0)), itemid, float(v)))
    return chart, lab, dte

def perturb(rows, tidx, sidx, vidx, rng):
    """Change every row first available after T0; add late-stored and future rows."""
    out = []
    cut = at(T0)
    for r in rows:
        r = list(r)
        if max(r[tidx], r[sidx]) > cut:
            if isinstance(r[vidx], float):
                r[vidx] = r[vidx] * rng.uniform(0.5, 1.5)
            if rng.random() < 0.3:
                continue  # drop it
        out.append(tuple(r))
    # duplicate some pre-T0-charted rows as late-stored copies with new values
    extra = []
    for r in rows:
        if r[tidx] <= cut and rng.random() < 0.2:
            r = list(r)
            r[sidx] = cut + timedelta(minutes=float(rng.uniform(1, 300)))
            r[tidx] = r[tidx] - timedelta(minutes=float(rng.uniform(1, 20)))
            if isinstance(r[vidx], float):
                r[vidx] = r[vidx] * rng.uniform(0.5, 1.5)
            extra.append(tuple(r))
    return out + extra

def build(chart, lab, dte):
    con = duckdb.connect()
    con.execute("CREATE TABLE crrt_circuits (circuit_id INTEGER, subject_id INTEGER, stay_id INTEGER, "
                "circuit_start TIMESTAMP, circuit_end TIMESTAMP)")
    con.execute("CREATE TABLE circuit_failure_labels (circuit_id INTEGER, pred_time TIMESTAMP)")
    for cid, subj, stay, s, e in CIRCUITS:
        con.execute("INSERT INTO crrt_circuits VALUES (?,?,?,?,?)", [cid, subj, stay, at(s), at(e)])
        h = s
        while h <= e:
            con.execute("INSERT INTO circuit_failure_labels VALUES (?,?)", [cid, at(h)])
            h += STEP
    con.execute("CREATE TABLE chartevents (subject_id INTEGER, stay_id INTEGER, charttime TIMESTAMP, "
                "storetime TIMESTAMP, itemid INTEGER, value VARCHAR, valuenum DOUBLE)")
    con.executemany("INSERT INTO chartevents VALUES (?,?,?,?,?,?,?)", chart)
    con.execute("CREATE TABLE labevents (subject_id INTEGER, charttime TIMESTAMP, storetime TIMESTAMP, "
                "itemid INTEGER, valuenum DOUBLE)")
    con.executemany("INSERT INTO labevents VALUES (?,?,?,?,?)", lab)
    con.execute("CREATE TABLE datetimeevents (subject_id INTEGER, stay_id INTEGER, charttime TIMESTAMP, "
                "storetime TIMESTAMP, itemid INTEGER, value TIMESTAMP)")
    con.executemany("INSERT INTO datetimeevents VALUES (?,?,?,?,?,?)", dte)
    F.build_machine_features(con, CFG)
    F.build_anticoag_features(con, CFG)
    F.build_lab_features(con, CFG)
    F.build_access_features(con, CFG)
    F.build_hemodynamic_features(con, CFG)
    F.build_missingness_features(con, CFG)
    return con

TABLES = ["machine_features", "anticoag_features", "lab_features", "access_features",
          "hemodynamic_features", "missingness_features"]

def snapshot(con):
    snap = {}
    for t in TABLES:
        cur = con.execute(f"SELECT * FROM {t} WHERE pred_time <= ? ORDER BY circuit_id, pred_time", [at(T0)])
        cols = [d[0] for d in cur.description]
        snap[t] = (cols, cur.fetchall())
    return snap

def same(a, b):
    if a is None or b is None:
        return a is b
    if isinstance(a, float):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a))
    return a == b

diffs = {}
nonnull = {}
for seed in range(5):
    chart, lab, dte = make(seed)
    base = snapshot(build(chart, lab, dte))
    rng = np.random.default_rng(1000 + seed)
    chart2 = perturb(chart, 2, 3, 6, rng)
    lab2 = perturb(lab, 1, 2, 4, rng)
    dte2 = perturb(dte, 2, 3, 5, rng)
    new = snapshot(build(chart2, lab2, dte2))
    for t in TABLES:
        cols, rows_a = base[t]
        cols_b, rows_b = new[t]
        assert cols == cols_b and len(rows_a) == len(rows_b), t
        for ra, rb in zip(rows_a, rows_b):
            for c, x, y in zip(cols, ra, rb):
                if x is not None:
                    nonnull[(t, c)] = nonnull.get((t, c), 0) + 1
                if not same(x, y):
                    diffs[(t, c)] = diffs.get((t, c), 0) + 1

print("rows compared per seed (pred_time <= T0):", {t: len(base[t][1]) for t in TABLES})
print("columns with at least one non-null value at rows <= T0:",
      len({k for k in nonnull}), "of", sum(len(base[t][0]) for t in TABLES))
print("never non-null at rows <= T0:", sorted(f"{t}.{c}" for t in TABLES for c in base[t][0] if (t, c) not in nonnull))
if diffs:
    print("COLUMNS THAT CHANGED when only post-T0 data changed:")
    for (t, c), n in sorted(diffs.items()):
        print(f"  {t}.{c}: {n} cells")
else:
    print("no feature cell at pred_time <= T0 changed")
```

Output: 590 of 590 columns non-null at some row at or before the cutoff;
changed: `anticoag_features.calcium_ratio_delta` (5 cells),
`calcium_ratio_delta_hours` (5), `calcium_ratio_hours_since_last` (2),
`calcium_ratio_last` (2); no other column.

## Addendum, 2026-12-10: the circuit algorithm

A second read-only pass, on `sql/crrt_circuits.sql` alone, because its
classes are what the clinical co-investigators will be asked to agree with,
and because the definition is contribution 2. `crrt_circuits` was rebuilt in
memory from the repo's own SQL and config, against `data/crrt.duckdb`
attached read-only. The rebuild matches the stored table exactly: 9,729
circuits from 17,728 pieces (appendix P). Nothing in the pipeline was
changed.

The algorithm does what the spec says. Every class rests on documentation,
never on a pressure, and the first-match-wins order matches
`docs/data_dictionary.md`. One rule has a bug. Two cases need clinical
answers. A few rules put a non-event circuit in the wrong non-event class.

### C1. One New Filter entry starts two circuits

A piece that starts after a charting gap counts as a new filter when a New
Filter entry falls within `circuits.windows_hours.new_filter_at_start` of its
start, 3 h before to 1 h after (`sql/crrt_circuits.sql:111-116`). Nothing
checks that the entry belongs to the gap rather than to the piece before.
When a new filter runs briefly, pauses for more than
`sessionization.gap_hours` and resumes, the same entry that started the first
piece also starts the second.

Query P1: 190 circuits are started on a New Filter entry charted at or before
the previous piece's end and within 1 h of that piece's own start. The
previous circuit is under 4 h every time, so it is excluded as an artefact.
179 of the 190 are included circuits. Each starts a median 2.4 h after its
filter did. Fewer than 10 are in the frozen adjudication sample.

Effect: circuit age is understated by about 2.4 h for 179 circuits, which
moves warm-up, the 72 h censor, `long_running` and the start of the circuit's
feature windows. The STROBE count of short circuits holds about 190
fragments of filters that continue. Fixing it moves `circuit_start` for those
circuits, which breaks the frozen sample's fingerprint. Before registration
that is a logged change to the protocol; after, a deviation.

Verified (query P1).

### C2. Filters joined across a "Discontinued"

Pieces are joined onto the same filter after a gap of up to
`circuits.max_downtime_hours` unless a New Filter, a clot or a documented
reason says otherwise (`sql/crrt_circuits.sql:160-166`). A `Discontinued` or
`Recirculating` entry at the end of the earlier piece does not stop a join.

Query P2: about 120 joins follow a `Discontinued` with no `Reinitiated`
charted at the restart (median gap 2.5 h); 136 follow a `Discontinued` with
a `Reinitiated`. 923 follow `Recirculating`, which keeps the filter primed, so
those joins are expected. None of the circuits with an unconfirmed join is in
the frozen sample.

Effect: if a restart after `Discontinued` usually means a new set that was
not charted, about 120 circuits span two filters. Their lifespans are too
long and the first filter's ending is lost. A clinical question:
"After `Discontinued`, with the machine running again a few hours later (a
joined gap is over 2 h and up to 6 h) and neither `New Filter` nor
`Reinitiated` charted, is that the same set or a new one?"

Verified (query P2); the answer is clinical.

### C3. A clot entry shared with a short replacement filter

End windows reach up to 3 h (`Clotted`) and 6 h (reason) past the end, and
look across the whole stay.

Query P3: 117 `Clotted` entries fall in the end windows of two circuits. In
every case the second is a circuit under 4 h, excluded from the cohort, so no
clot counts twice among included circuits. But for 99 included `clotted`
circuits, holding 420 positive rows, the only clot entry is one of these
shared entries, so it may document the short replacement filter rather than
this one. Separately, 93 of the 1,453 included `clotted` circuits that have a
later circuit are classed only by entries charted after that circuit
started: 55 by `Clotted` entries that all follow its start, and 38 by a
225956 `Clotted` reason alone, whose 6 h window reaches into it. In 57 of
the 93 the entry has the same timestamp as the next circuit's start, which
reads as the change charted in one go. Only 36 (20 by `Clotted`, 16 by the
reason alone) were charted after the next filter was running. The groups
overlap.

Effect: a few percent of the primary events rest on an entry whose filter is
uncertain. A clinical question: "A filter clots, its replacement fails within
an hour or two. Is `Clotted` charted for each filter or once for the
episode?"

Verified (query P3); the answer is clinical.

### C4. Non-event circuits in the wrong non-event class

None of these changes a label, since every class here is a non-event in the
primary. They change descriptive counts and the adjudication strata.

- `death` takes any circuit that ends up to 12 h before the death
  (`circuits.windows_hours.death_after_end`). Of included `death` circuits,
  108 end within 1 h of the death, 605 within 1–6 h and 164 within 6–12 h. 26
  of the 6–12 h group, and fewer than 10 of the 1–6 h group, are followed by
  another circuit in the stay, so they did not end at the death (query P4).
- `last_of_stay` counts circuits under 4 h (`sql/crrt_circuits.sql:229,238`).
  21 `undocumented` circuits are followed only by such fragments and would
  be `crrt_ended` without them (query P4).
- The deciding entry lies only inside the next circuit for 18
  `procedure_or_line_change` and 16 `stopped_then_restarted` circuits
  (query P3).

Verified.

### Checked and clean

- Charting after the pump stops: 348 included circuits keep charting more
  than 1 h after the last blood flow of at least 10 ml/min. Fewer than 10 of
  them have a `Clotted` missed by the end window, and fewer than 10 scored
  rows come after a zero-flow row (query P5).
- `Clotted` in the first 3 h of a stay's first circuit, which the
  clot-charted rule ignores: fewer than 10 circuits (query P5).
- Every `Clotted` entry in stays with an included circuit: 1,722 fall in some
  circuit's end window, 213 mid-circuit (finding 2), and 13 between circuits,
  used by none.
- Reason-window ties: none (query C).

### Appendix P. How the circuit numbers were produced

Run from the repo root. The database is attached read-only; the circuits are
rebuilt in memory with the repo's SQL and config.

```python
import duckdb
from crrt import circuits, config

cfg = config.load()
con = duckdb.connect()
con.execute("ATTACH 'data/crrt.duckdb' AS src (READ_ONLY)")
for t in ["chartevents", "icustays", "admissions"]:
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM src.main.{t}")
circuits.bind(con, cfg)
body = circuits.SQL_PATH.read_text().split("CREATE OR REPLACE TABLE crrt_circuits AS", 1)[1]
ctes = body[:body.index("\nSELECT\n    row_number()")]
con.execute("CREATE TABLE pieces AS " + ctes + "\nSELECT * FROM pieces_numbered")
con.execute("CREATE TABLE circ AS " + body.rstrip().rstrip(";"))
# circ EXCEPT src.main.crrt_circuits, both ways, on
# (stay_id, circuit_no, circuit_start, circuit_end, termination_class): 0 rows.
```

P1. The reused New Filter (windows as in `new_filter_at_start`).

```sql
WITH p AS (SELECT *, lag(piece_start) OVER w AS prev_start
           FROM pieces WINDOW w AS (PARTITION BY stay_id ORDER BY piece_start)),
s AS (SELECT p.*, (SELECT max(x.charttime) FROM chartevents x
                   WHERE x.stay_id = p.stay_id AND x.itemid = 224146 AND x.value = 'New Filter'
                     AND x.charttime BETWEEN p.piece_start - INTERVAL 3 HOUR
                                         AND p.piece_start + INTERVAL 1 HOUR) AS nf
      FROM p WHERE kind = 'segment_start' AND start_reason = 'new_filter')
SELECT count(*), count(*) FILTER (WHERE nf <= prev_start + INTERVAL 1 HOUR),
       median(epoch(piece_start - prev_end) / 3600)
FROM s WHERE nf <= prev_end;
-- Then joined to circ (previous circuit's duration_hours), src.main.crrt_cohort
-- (included) and src.main.adjudication_sample (stay_id, circuit_start).
```

P2. Joins after a stop entry: for each piece with `start_reason` null in an
included circuit, whether `Discontinued` or `Recirculating` is charted in the
earlier piece's `stopped_at_end` window, and whether `Reinitiated` is charted
between the earlier piece's end and 1 h after the restart; counts and the
median gap.

P3. Shared and late clot entries: every `Clotted` entry matched to every
circuit whose `clotted_at_end` window holds it; entries matched by two
circuits, with each circuit's inclusion and class; included `clotted`
circuits whose only matches are shared entries, and their positive rows in
`circuit_failure_labels`. Late evidence: for each included circuit, the
earliest entry in the window that decides its class (for `clotted`, the
earliest 224146 `Clotted` in `clotted_at_end`, or if none, the earliest
225956 `Clotted` in `reason_at_end`), compared with the `circuit_start` of
the stay's next circuit of any length.

P4. `death` circuits by `admissions.deathtime − circuit_end`, and whether
the stay has a later circuit. Included circuits not `last_of_stay` whose
later circuits are all under `cohort.min_session_duration_hours`, by class.

P5. For each included circuit, the last 224144 blood flow at or above its
plausibility bound's low end inside the circuit, compared with
`circuit_end`; `Clotted` entries between that time less 1 h and the end
window's start; scored rows at or after the first lower blood-flow row that
follows it. `Clotted` entries in the first `clotted_at_end` `after` hours of
a `first_of_stay` circuit, outside its end window.
