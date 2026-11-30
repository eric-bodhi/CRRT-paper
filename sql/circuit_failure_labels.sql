-- circuit_failure_labels: one row per circuit per prediction time, with the
-- circuit-failure label (Parts 5.1, 5.3, 6.1-6.3).
--
-- Decisions in docs/decisions.md (2026-10-02, "Primary event, unclear and
-- death handling"; 2026-10-03, "Circuit-failure prediction rows";
-- 2026-10-17, "Death is a competing ending"). Every column is defined in
-- docs/data_dictionary.md.
--
-- Rows: every included crrt_cohort circuit, at circuit_start + k * `step`
-- up to circuit_end. No row is dropped. A row that is not scored names the
-- first rule it fails in `not_scored_reason`; the model stages read
-- `WHERE scored`.
--
-- The filter ends at `end_time`. For a circuit whose class is in
-- `event_classes`, that is the earlier of the last machine charting and the
-- System Integrity entry that documents the class (`Clotted`, or
-- `Clots Increasing`), searched in the same window crrt_circuits used to
-- classify it: a clot charted before the machine stops is the moment the
-- filter failed, and scoring after it predicts the present. For every other
-- circuit it is the last machine charting. In the primary a filter charted
-- `Clots Increasing` runs on until it is taken down, and those hours are
-- negatives (decisions.md 2026-11-29, "Circuit-failure rows").
--
-- Scoring rules, in order:
--   1. unclear_excluded: the circuit's class is in `unclear_classes` and
--      `unclear_handling` is 'exclude' (a sensitivity analysis).
--   2. warmup: less than `warmup` since circuit_start (Part 6.3).
--   3. past_max_age: `max_age` or more since circuit_start. Past it a
--      "circuit" may be several filters stitched together, so follow-up
--      is censored there (decisions.md 2026-10-02, "Cohort rules").
--   4. blanking: within `blanking` of end_time, or after it (Part 6.2).
--      Applied at every circuit end, whatever its class, so that which rows
--      are scored does not depend on the label.
--   5. clot_charted: a `Clotted` entry on the stay, charted more than the
--      `clotted_at_end` window's `after` hours past circuit_start (earlier
--      ones may document the previous filter), is stored by the row. Outside
--      the end window it leaves the filter's state unknown.
--   6. downtime: no machine charting stored by the row falls in the
--      `running_gap` before it. The filter is paused, or looks paused to a
--      system that reads the chart at t; there is nothing to alert on.
--
-- Label, for scored rows: did the filter end as an event in (t, t + horizon]?
-- Follow-up stops at circuit_start + `max_age`.
--   NULL   the window runs past max_age. This is known at t from the
--          circuit's age, whatever happens next, so the censor does not
--          select rows on the outcome.
--   true   an `event_classes` end_time falls in the window.
--   NULL   a `death_classes` end_time falls in the window and
--          `death_handling` is 'censor' (a sensitivity analysis).
--   false  the filter came down in the window for a reason that is not an
--          event (death included when `death_handling` is 'competing',
--          Part 5.3), or it ran through the window.
-- censor_reason says which NULL a row is.
--
-- Parameters are DuckDB variables, set from config/config.yaml by
-- crrt.outcomes. Expects crrt_circuits, crrt_cohort and chartevents.

CREATE OR REPLACE TABLE circuit_failure_labels AS
WITH circ AS (
    SELECT c.circuit_id, c.subject_id, c.stay_id, c.circuit_start, c.circuit_end,
           c.termination_class
    FROM crrt_circuits AS c
    JOIN crrt_cohort AS k USING (circuit_id)
    WHERE k.included
),

documented_end AS (
    SELECT c.circuit_id, min(x.charttime) AS documented_at
    FROM circ AS c
    JOIN chartevents AS x
      ON x.stay_id = c.stay_id
     AND x.itemid = getvariable('system_integrity_itemid')
    WHERE list_contains(getvariable('event_classes'), c.termination_class)
      AND ((c.termination_class = 'clotted' AND x.value = 'Clotted'
           AND x.charttime BETWEEN c.circuit_end - getvariable('clotted_at_end_before')
                               AND c.circuit_end + getvariable('clotted_at_end_after'))
       OR (c.termination_class = 'clots_increasing' AND x.value = 'Clots Increasing'
           AND x.charttime BETWEEN c.circuit_end - getvariable('clots_increasing_at_end_before')
                               AND c.circuit_end + getvariable('clots_increasing_at_end_after')))
    GROUP BY c.circuit_id
),

-- When a `Clotted` entry outside the circuit's first `clotted_at_end_after`
-- hours is first stored.
clot_charted AS (
    SELECT c.circuit_id, min(greatest(x.charttime, x.storetime)) AS clot_known_at
    FROM circ AS c
    JOIN chartevents AS x
      ON x.stay_id = c.stay_id
     AND x.itemid = getvariable('system_integrity_itemid')
    WHERE x.value = 'Clotted'
      AND x.charttime > c.circuit_start + getvariable('clotted_at_end_after')
    GROUP BY c.circuit_id
),

ends AS (
    SELECT
        c.*,
        -- least() skips NULL: circuits with no documenting entry end at
        -- circuit_end.
        least(c.circuit_end, d.documented_at) AS end_time,
        k.clot_known_at,
        list_contains(getvariable('event_classes'), c.termination_class) AS is_event,
        list_contains(getvariable('death_classes'), c.termination_class)
            AND getvariable('death_handling') = 'censor' AS is_censored,
        list_contains(getvariable('unclear_classes'), c.termination_class)
            AND getvariable('unclear_handling') = 'exclude' AS is_excluded
    FROM circ AS c
    LEFT JOIN documented_end AS d USING (circuit_id)
    LEFT JOIN clot_charted AS k USING (circuit_id)
),

grid AS (
    SELECT *, unnest(generate_series(circuit_start, circuit_end, getvariable('step'))) AS pred_time
    FROM ends
),

-- Machine charting by when it was stored, with the latest charttime stored
-- by then: charting can be entered out of order.
machine AS (
    SELECT stay_id, greatest(charttime, storetime) AS available_at,
           max(charttime) OVER (PARTITION BY stay_id
                                ORDER BY greatest(charttime, storetime)) AS last_charted
    FROM chartevents
    WHERE list_contains(getvariable('machine_itemids'), itemid)
      AND valuenum IS NOT NULL
),

-- The last machine charting stored by each prediction time.
running AS (
    SELECT g.*, m.last_charted AS last_machine_at
    FROM grid AS g
    ASOF LEFT JOIN machine AS m
      ON m.stay_id = g.stay_id AND m.available_at <= g.pred_time
),

flagged AS (
    SELECT
        *,
        CASE
            WHEN is_excluded THEN 'unclear_excluded'
            WHEN pred_time - circuit_start < getvariable('warmup') THEN 'warmup'
            WHEN pred_time - circuit_start >= getvariable('max_age') THEN 'past_max_age'
            WHEN pred_time + getvariable('blanking') >= end_time THEN 'blanking'
            WHEN clot_known_at <= pred_time THEN 'clot_charted'
            WHEN last_machine_at IS NULL
              OR pred_time - last_machine_at > getvariable('running_gap') THEN 'downtime'
        END AS not_scored_reason
    FROM running
),

windows AS (
    SELECT
        *,
        pred_time + getvariable('horizon') AS window_end,
        circuit_start + getvariable('max_age') AS censor_time
    FROM flagged
)

SELECT
    circuit_id, subject_id, stay_id, pred_time,
    epoch(pred_time - circuit_start) / epoch(INTERVAL '1 hour') AS hours_since_start,
    termination_class, end_time,
    not_scored_reason,
    not_scored_reason IS NULL AS scored,
    CASE
        WHEN not_scored_reason IS NOT NULL THEN NULL
        WHEN window_end > censor_time THEN NULL
        WHEN end_time <= window_end THEN
            CASE WHEN is_event THEN true WHEN is_censored THEN NULL ELSE false END
        ELSE false
    END AS label,
    CASE
        WHEN not_scored_reason IS NOT NULL THEN NULL
        WHEN window_end > censor_time THEN 'max_age'
        WHEN end_time <= window_end AND is_censored THEN 'death'
    END AS censor_reason
FROM windows
ORDER BY circuit_id, pred_time;
