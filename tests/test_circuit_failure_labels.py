"""The circuit-failure prediction rows (sql/circuit_failure_labels.sql) on
hand-built circuits.

Each test builds one or more circuits whose correct rows and labels are
obvious by construction. No MIMIC data is read. Times are hours after an
arbitrary origin; the horizon, warm-up, blanking and windows come from
config/config.yaml, so scenarios are written relative to them.
"""

import re
from datetime import datetime, timedelta

import pytest

from crrt import config
from crrt.outcomes import CIRCUIT_FAILURE_SQL, bind_circuit_failure, build_circuit_failure

duckdb = pytest.importorskip("duckdb")

CFG = config.load()
P = CFG["prediction"]
O = CFG["outcomes"]["circuit_failure"]
C = CFG["circuits"]
ORIGIN = datetime(2150, 1, 1)
H = P["horizon_hours"]
WARMUP = P["warmup_hours"]
BLANK_H = P["blanking_minutes"] / 60
STEP = P["step_hours"]
GAP = CFG["sessionization"]["gap_hours"]
BLOOD_FLOW = C["machine_itemids"][0]
INTEGRITY = C["system_integrity_itemid"]


def at(h: float) -> datetime:
    return ORIGIN + timedelta(hours=h)


class Circuits:
    """Synthetic crrt_circuits, crrt_cohort and chartevents rows."""

    def __init__(self):
        self.circuits: list[tuple] = []
        self.chart: list[tuple] = []

    def circuit(self, cid: int, end_h: float, cls: str, included: bool = True,
                charting: tuple[tuple[float, float], ...] | None = None):
        """Circuit `cid` (its own stay and patient) from hour 0 to `end_h`,
        with hourly blood flow over `charting` runs (default: the whole
        circuit)."""
        self.circuits.append((cid, end_h, cls, included))
        for start, stop in charting or ((0, end_h),):
            h = start
            while h <= stop:
                self.chart.append((cid, at(h), at(h), BLOOD_FLOW, None, 150.0))
                h += 1
        return self

    def integrity(self, cid: int, h: float, value: str, stored_h: float | None = None):
        self.chart.append((cid, at(h), at(h if stored_h is None else stored_h), INTEGRITY, value, None))
        return self

    def stored(self, cid: int, from_h: float, to_h: float, stored_h: float):
        """Charting of circuit `cid` in [from_h, to_h] is stored at `stored_h`."""
        self.chart = [(s, ct, at(stored_h) if s == cid and at(from_h) <= ct <= at(to_h) else st, *rest)
                      for s, ct, st, *rest in self.chart]
        return self

    def run(self, cfg=CFG) -> dict[int, list[dict]]:
        con = duckdb.connect()
        con.execute("CREATE TABLE crrt_circuits (circuit_id INTEGER, subject_id INTEGER, "
                    "stay_id INTEGER, circuit_start TIMESTAMP, circuit_end TIMESTAMP, "
                    "termination_class VARCHAR)")
        con.execute("CREATE TABLE crrt_cohort (circuit_id INTEGER, included BOOLEAN)")
        con.execute("CREATE TABLE chartevents (stay_id INTEGER, charttime TIMESTAMP, "
                    "storetime TIMESTAMP, itemid INTEGER, value VARCHAR, valuenum DOUBLE)")
        for cid, end_h, cls, included in self.circuits:
            con.execute("INSERT INTO crrt_circuits VALUES (?, ?, ?, ?, ?, ?)",
                        [cid, cid, cid, ORIGIN, at(end_h), cls])
            con.execute("INSERT INTO crrt_cohort VALUES (?, ?)", [cid, included])
        if self.chart:
            con.executemany("INSERT INTO chartevents VALUES (?, ?, ?, ?, ?, ?)", self.chart)
        build_circuit_failure(con, cfg)
        cur = con.execute("SELECT * FROM circuit_failure_labels ORDER BY circuit_id, pred_time")
        cols = [d[0] for d in cur.description]
        out: dict[int, list[dict]] = {}
        for row in cur.fetchall():
            r = dict(zip(cols, row))
            out.setdefault(r["circuit_id"], []).append(r)
        return out


def by_hour(rows: list[dict]) -> dict[float, dict]:
    return {r["hours_since_start"]: r for r in rows}


# ── Parameter binding ─────────────────────────────────────────────────────


def test_every_sql_variable_is_bound():
    """An unset getvariable() is NULL, and a NULL horizon makes every row a
    non-event instead of failing."""
    used = set(re.findall(r"getvariable\('(\w+)'\)", CIRCUIT_FAILURE_SQL.read_text()))
    con = duckdb.connect()
    bind_circuit_failure(con, CFG)
    unset = {v for v in used if con.execute(f"SELECT getvariable('{v}')").fetchone()[0] is None}
    assert used and not unset, f"unbound SQL variables: {sorted(unset)}"


def test_sql_has_no_numeric_literals():
    """CLAUDE.md: a number typed into a .sql file is a bug. Code may only use
    the unit INTERVAL '1 hour'."""
    code = "\n".join(line.split("--")[0] for line in CIRCUIT_FAILURE_SQL.read_text().splitlines())
    code = code.replace("INTERVAL '1 hour'", "")
    assert not re.findall(r"\b\d+(?:\.\d+)?\b", code)


# ── Rows ──────────────────────────────────────────────────────────────────


def test_another_stays_charting_does_not_reach_a_circuit():
    """Circuit 2's `Clotted` entries (one mid-circuit, one inside circuit 1's
    end window) and its machine charting during circuit 1's pause belong to
    stay 2 only."""
    before, _ = C["windows_hours"]["clotted_at_end"]
    end, pause_from, pause_to = 30, 10, 10 + GAP + 3
    rows = Circuits().circuit(1, end, "clotted", charting=((0, pause_from), (pause_to, end))) \
        .circuit(2, end, "crrt_ended") \
        .integrity(2, 15, "Clotted").integrity(2, end - before + 0.5, "Clotted").run()
    one = rows[1]
    assert one[0]["end_time"] == at(end)
    reasons = {r["not_scored_reason"] for r in one}
    assert "clot_charted" not in reasons and "downtime" in reasons
    assert "clot_charted" in {r["not_scored_reason"] for r in rows[2]}


def test_one_row_per_step_and_only_included_circuits():
    rows = Circuits().circuit(1, 10, "crrt_ended").circuit(2, 10, "crrt_ended", included=False).run()
    assert set(rows) == {1}
    assert [r["hours_since_start"] for r in rows[1]] == [k * STEP for k in range(int(10 / STEP) + 1)]


def test_warmup_rows_are_not_scored():
    rows = by_hour(Circuits().circuit(1, 20, "crrt_ended").run()[1])
    for h, r in rows.items():
        if h < WARMUP:
            assert r["not_scored_reason"] == "warmup" and r["label"] is None
    assert rows[WARMUP]["scored"]


# ── Labels ────────────────────────────────────────────────────────────────


def test_clotted_circuit_is_positive_within_the_horizon_of_its_end():
    end = 30
    rows = by_hour(Circuits().circuit(1, end, "clotted").run()[1])
    for h, r in rows.items():
        if h < WARMUP:
            continue
        if h + BLANK_H >= end:
            assert r["not_scored_reason"] == "blanking"
        elif end - h <= H:
            assert r["label"] is True, h
        else:
            assert r["label"] is False, h


def test_clot_charted_before_the_machine_stops_ends_the_filter_there():
    """113 clotted circuits chart `Clotted` more than 30 min before the last
    machine charting (2026-10-03 entry). Rows after it predict the present."""
    before, _ = C["windows_hours"]["clotted_at_end"]
    end = 30
    clot = end - before + 0.5
    assert end - clot > BLANK_H
    rows = Circuits().circuit(1, end, "clotted").integrity(1, clot, "Clotted").run()[1]
    assert rows[0]["end_time"] == at(clot)
    for r in by_hour(rows).values():
        if r["hours_since_start"] + BLANK_H >= clot:
            assert r["not_scored_reason"] == "blanking"


def test_documenting_entry_outside_the_class_window_is_ignored():
    before, _ = C["windows_hours"]["clotted_at_end"]
    end = 30
    rows = Circuits().circuit(1, end, "clotted").integrity(1, end - before - 2, "Clotted").run()[1]
    assert rows[0]["end_time"] == at(end)


def test_non_event_end_is_negative_and_blanked_the_same_way():
    """Blanking is applied at every end, so scoring cannot depend on the label."""
    end = 30
    rows = by_hour(Circuits().circuit(1, end, "long_running").run()[1])
    for h, r in rows.items():
        if h >= WARMUP:
            if h + BLANK_H >= end:
                assert r["not_scored_reason"] == "blanking"
            else:
                assert r["label"] is False


def test_death_is_a_non_event_in_the_primary():
    """Death competes (decisions.md 2026-10-17): every scored row of a
    circuit that ends in death is labelled false, near the end or not."""
    rows = Circuits().circuit(1, 30, "death").run()[1]
    assert {(r["label"], r["censor_reason"]) for r in rows if r["scored"]} == {(False, None)}


def test_death_handling_censor_censors_rows_whose_horizon_contains_it():
    end = 30
    cfg = {**CFG, "outcomes": {**CFG["outcomes"],
                               "death_handling_primary": CFG["outcomes"]["death_handling_sensitivity"]}}
    rows = by_hour(Circuits().circuit(1, end, "death").run(cfg)[1])
    for h, r in rows.items():
        if not r["scored"]:
            continue
        if end - h <= H:
            assert r["label"] is None and r["censor_reason"] == "death"
        else:
            assert r["label"] is False and r["censor_reason"] is None


def test_unclear_handling():
    primary = Circuits().circuit(1, 30, "undocumented").run()[1]
    assert {r["label"] for r in primary if r["scored"]} == {False}

    cfg = {**CFG, "outcomes": {**CFG["outcomes"], "circuit_failure": {
        **O, "unclear_handling_primary": O["unclear_handling_sensitivity"]}}}
    excluded = Circuits().circuit(1, 30, "undocumented").run(cfg)[1]
    assert {r["not_scored_reason"] for r in excluded} == {"unclear_excluded"}


def test_clots_increasing_is_not_an_event_in_the_primary():
    rows = Circuits().circuit(1, 30, "clots_increasing").run()[1]
    assert {r["label"] for r in rows if r["scored"]} == {False}


def test_clots_increasing_entry_moves_the_end_only_when_it_is_an_event():
    """In the primary the filter runs on after `Clots Increasing`, so the
    hours up to the machine stopping are scored negatives. Under the
    sensitivity event classes the entry is the event and ends the filter."""
    before, _ = C["windows_hours"]["clots_increasing_at_end"]
    end = 30
    entry = end - before + 0.5
    assert end - entry > BLANK_H + STEP

    primary = by_hour(Circuits().circuit(1, end, "clots_increasing")
                      .integrity(1, entry, "Clots Increasing").run()[1])
    assert primary[0]["end_time"] == at(end)
    late = [h for h in primary if entry < h and h + BLANK_H < end]
    assert late and all(primary[h]["label"] is False for h in late)

    cfg = {**CFG, "outcomes": {**CFG["outcomes"], "circuit_failure": {
        **O, "event_classes_primary": O["event_classes_sensitivity"]}}}
    sens = Circuits().circuit(1, end, "clots_increasing").integrity(1, entry, "Clots Increasing").run(cfg)[1]
    assert sens[0]["end_time"] == at(entry)


# ── A clot charted mid-circuit ────────────────────────────────────────────

_, CLOT_AFTER = C["windows_hours"]["clotted_at_end"]


def test_rows_after_a_clot_charted_mid_circuit_are_not_scored():
    """A `Clotted` entry outside the end window leaves the filter's state
    unknown; rows from when it is stored on are not scored."""
    clot, stored = 15, 16.5
    rows = by_hour(Circuits().circuit(1, 40, "crrt_ended").integrity(1, clot, "Clotted", stored).run()[1])
    for h, r in rows.items():
        if WARMUP <= h < stored:
            assert r["scored"], h
        elif stored <= h and h + BLANK_H < 40:
            assert r["not_scored_reason"] == "clot_charted", h


def test_clot_charted_early_in_a_circuit_may_belong_to_the_previous_filter():
    """The previous filter's `Clotted` can be charted up to the end window's
    `after` hours into this one, so such an entry stops nothing."""
    rows = Circuits().circuit(1, 40, "crrt_ended").integrity(1, CLOT_AFTER, "Clotted").run()[1]
    assert "clot_charted" not in {r["not_scored_reason"] for r in rows}


# ── Downtime ──────────────────────────────────────────────────────────────


def test_rows_in_a_pause_longer_than_the_gap_are_not_scored():
    """Two runs on one filter with a pause: rows more than `gap_hours` after
    the last machine charting are downtime."""
    pause_from, pause_to = 10, 10 + GAP + 3
    rows = by_hour(Circuits().circuit(1, 30, "crrt_ended",
                                      charting=((0, pause_from), (pause_to, 30))).run()[1])
    for h, r in rows.items():
        if pause_from + GAP < h < pause_to:
            assert r["not_scored_reason"] == "downtime", h
        elif WARMUP <= h <= pause_from + GAP:
            assert r["scored"], h
    assert rows[pause_to]["scored"]


def test_downtime_reads_machine_charting_stored_by_the_row():
    """Charting entered later in a batch is not available at t, so the
    filter looks paused until the batch is stored."""
    last_live, batch_at = 10, 10 + GAP + 4
    rows = by_hour(Circuits().circuit(1, 30, "crrt_ended")
                   .stored(1, last_live + 0.5, batch_at, batch_at).run()[1])
    for h, r in rows.items():
        if last_live + GAP < h < batch_at:
            assert r["not_scored_reason"] == "downtime", h
    assert rows[batch_at]["scored"]


# ── Censoring at the maximum circuit age ──────────────────────────────────

MAX_AGE = O["scheduled_change_interval_hours"]


def test_rows_from_the_maximum_age_on_are_not_scored():
    rows = by_hour(Circuits().circuit(1, MAX_AGE + 20, "crrt_ended").run()[1])
    for h, r in rows.items():
        if h >= MAX_AGE:
            assert r["not_scored_reason"] == "past_max_age", h
    assert rows[MAX_AGE - STEP]["scored"]


def test_clot_after_the_maximum_age_is_not_observed():
    """Windows reaching past the maximum age are censored; earlier windows
    saw the filter running and are negative."""
    rows = by_hour(Circuits().circuit(1, MAX_AGE + 8, "clotted").run()[1])
    for h, r in rows.items():
        if not r["scored"]:
            continue
        if h + H <= MAX_AGE:
            assert r["label"] is False, h
        else:
            assert r["label"] is None and r["censor_reason"] == "max_age", h


@pytest.mark.parametrize("cls", ["clotted", "long_running"])
def test_window_past_the_maximum_age_is_censored_however_the_filter_ends(cls):
    """Whether a window runs past max_age is known at t. Keeping it when the
    filter happened to come down first would select rows on the outcome."""
    end = MAX_AGE - 2
    rows = by_hour(Circuits().circuit(1, end, cls).run()[1])
    crossing = [h for h, r in rows.items() if r["scored"] and h + H > MAX_AGE]
    assert crossing
    for h in crossing:
        assert rows[h]["label"] is None and rows[h]["censor_reason"] == "max_age", h
