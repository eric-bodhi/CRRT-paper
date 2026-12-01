"""The adjudication sample draw (crrt.adjudication) on hand-built circuits.

Every termination class gets a frame a few circuits larger than its stratum
needs, so which circuits may be drawn is obvious by construction. No MIMIC
data is read. Stratum sizes and the seed come from config/config.yaml.
"""

import copy
from datetime import datetime, timedelta

import pytest

from crrt import config
from crrt.adjudication import assignment_fingerprint, draw, fingerprint

duckdb = pytest.importorskip("duckdb")

CFG = config.load()
O = CFG["outcomes"]["circuit_failure"]
STRATA = O["adjudication_strata"]
READERS = O["adjudication_readers"]
DEATH = O["death_classes"]
ORIGIN = datetime(2150, 1, 1)
SPARE = 5


def world(cfg=CFG, extra_per_stratum: int = SPARE) -> duckdb.DuckDBPyConnection:
    """Each stratum's classes share circuits + extra_per_stratum included
    circuits. Every death class gets the same number again, and every
    stratum gets one excluded circuit of its first class."""
    con = duckdb.connect()
    con.execute("CREATE TABLE crrt_circuits (circuit_id BIGINT, subject_id INTEGER, "
                "stay_id INTEGER, circuit_start TIMESTAMP, circuit_end TIMESTAMP, "
                "termination_class VARCHAR)")
    con.execute("CREATE TABLE crrt_cohort (circuit_id BIGINT, included BOOLEAN)")
    circuits, cohort = [], []

    def add(cls: str, included: bool) -> None:
        i = len(circuits) + 1
        start = ORIGIN + timedelta(days=i)
        # Two circuits per patient, as in MIMIC: patients are not circuits.
        circuits.append((i, (i + 1) // 2, i, start, start + timedelta(hours=24), cls))
        cohort.append((i, included))

    for s in cfg["outcomes"]["circuit_failure"]["adjudication_strata"].values():
        n = s["circuits"] + extra_per_stratum
        for k in range(n):
            add(s["classes"][k % len(s["classes"])], True)
        add(s["classes"][0], False)
    for cls in DEATH:
        for _ in range(max(s["circuits"] for s in STRATA.values()) + SPARE):
            add(cls, True)
    con.executemany("INSERT INTO crrt_circuits VALUES (?, ?, ?, ?, ?, ?)", circuits)
    con.executemany("INSERT INTO crrt_cohort VALUES (?, ?)", cohort)
    return con


def sample(con) -> list[dict]:
    cur = con.execute("SELECT * FROM adjudication_sample ORDER BY review_order")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


@pytest.fixture
def drawn():
    con = world()
    draw(con, CFG)
    return con


def test_each_stratum_draws_its_configured_count(drawn):
    by = {}
    for r in sample(drawn):
        by[r["stratum"]] = by.get(r["stratum"], 0) + 1
    assert by == {name: s["circuits"] for name, s in STRATA.items()}


def test_circuits_come_from_their_stratum_classes_only(drawn):
    for r in sample(drawn):
        assert r["termination_class"] in STRATA[r["stratum"]]["classes"]


def test_excluded_and_death_circuits_are_never_drawn(drawn):
    excluded = {r[0] for r in drawn.execute(
        "SELECT circuit_id FROM crrt_cohort WHERE NOT included").fetchall()}
    for r in sample(drawn):
        assert r["circuit_id"] not in excluded
        assert r["termination_class"] not in DEATH


def test_weight_is_frame_size_over_circuits_drawn(drawn):
    for r in sample(drawn):
        n = STRATA[r["stratum"]]["circuits"]
        assert r["frame_circuits"] == n + SPARE
        assert r["weight"] == pytest.approx((n + SPARE) / n)


def test_review_order_is_a_permutation_that_mixes_strata(drawn):
    rows = sample(drawn)
    assert [r["review_order"] for r in rows] == list(range(1, len(rows) + 1))
    # Sorted by stratum, the order would tell the adjudicator the stratum.
    strata_in_order = [r["stratum"] for r in rows]
    assert strata_in_order != sorted(strata_in_order, key=list(STRATA).index)


def test_the_same_seed_draws_the_same_sample():
    a, b = world(), world()
    draw(a, CFG)
    draw(b, CFG)
    assert sample(a) == sample(b)
    assert fingerprint(a) == fingerprint(b)


def test_another_seed_draws_another_sample(drawn):
    cfg = copy.deepcopy(CFG)
    cfg["reproducibility"]["random_seed"] += 1
    other = world()
    draw(other, cfg)
    assert fingerprint(other) != fingerprint(drawn)


def test_a_stratum_larger_than_its_frame_fails():
    con = world(extra_per_stratum=-1)
    with pytest.raises(ValueError, match="frame is smaller"):
        draw(con, CFG)


def test_practice_circuits_are_outside_the_sample_one_set_per_stratum(drawn):
    sampled = {r["circuit_id"] for r in sample(drawn)}
    practice = drawn.execute("SELECT circuit_id, stratum FROM adjudication_practice").fetchall()
    assert not sampled & {c for c, _ in practice}
    per = O["adjudication_practice_per_stratum"]
    assert sorted(s for _, s in practice) == sorted(name for name in STRATA for _ in range(per))


def test_drawing_practice_circuits_does_not_move_the_sample(drawn):
    cfg = copy.deepcopy(CFG)
    cfg["outcomes"]["circuit_failure"]["adjudication_practice_per_stratum"] += 2
    other = world()
    draw(other, cfg)
    assert sample(other) == sample(drawn)


# ── Readers ───────────────────────────────────────────────────────────────


def assignment(con) -> list[dict]:
    cur = con.execute("SELECT a.*, s.subject_id FROM adjudication_assignment AS a "
                      "JOIN adjudication_sample AS s USING (circuit_id) ORDER BY reader, review_order")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def test_every_sampled_circuit_has_exactly_one_split_reader(drawn):
    split = [r for r in assignment(drawn) if r["reader"] in READERS["split"]]
    assert sorted(r["circuit_id"] for r in split) == sorted(r["circuit_id"] for r in sample(drawn))


def test_a_patients_circuits_all_go_to_one_split_reader(drawn):
    readers = {}
    for r in assignment(drawn):
        if r["reader"] in READERS["split"]:
            readers.setdefault(r["subject_id"], set()).add(r["reader"])
    assert all(len(v) == 1 for v in readers.values())
    assert any(len([r for r in sample(drawn) if r["subject_id"] == s]) > 1 for s in readers)


def test_split_readers_share_each_stratum_about_evenly(drawn):
    """Within the largest number of circuits one patient has (two here)."""
    rows = assignment(drawn)
    a, b = READERS["split"]
    for name in STRATA:
        n = {r: sum(x["reader"] == r and x["stratum"] == name for x in rows) for r in (a, b)}
        assert abs(n[a] - n[b]) <= 2, name
    assert abs(sum(x["reader"] == a for x in rows) - sum(x["reader"] == b for x in rows)) <= 2


def test_the_overlap_is_a_fraction_of_each_stratum_from_both_split_readers(drawn):
    rows = assignment(drawn)
    first = {x["circuit_id"]: x["reader"] for x in rows if x["reader"] in READERS["split"]}
    overlap = [x for x in rows if x["reader"] == READERS["overlap"]]
    assert len({x["circuit_id"] for x in overlap}) == len(overlap)
    for name, s in STRATA.items():
        assert sum(x["stratum"] == name for x in overlap) == round(s["circuits"] * READERS["overlap_fraction"])
    a, b = READERS["split"]
    from_a = sum(first[x["circuit_id"]] == a for x in overlap)
    assert abs(from_a - (len(overlap) - from_a)) <= 1


def test_each_reader_reads_in_the_sample_order_numbered_from_one(drawn):
    rows = assignment(drawn)
    for reader in {x["reader"] for x in rows}:
        mine = [x for x in rows if x["reader"] == reader]
        assert [x["review_order"] for x in mine] == list(range(1, len(mine) + 1))
        assert [x["sample_order"] for x in mine] == sorted(x["sample_order"] for x in mine)


def test_the_same_seed_draws_the_same_assignment():
    a, b = world(), world()
    draw(a, CFG)
    draw(b, CFG)
    assert assignment_fingerprint(a) == assignment_fingerprint(b)


def test_assigning_readers_does_not_move_the_sample_or_the_practice(drawn):
    cfg = copy.deepcopy(CFG)
    cfg["outcomes"]["circuit_failure"]["adjudication_readers"]["overlap_fraction"] /= 2
    other = world()
    draw(other, cfg)
    assert sample(other) == sample(drawn)
    assert fingerprint(other, "adjudication_practice") == fingerprint(drawn, "adjudication_practice")
    assert assignment_fingerprint(other) != assignment_fingerprint(drawn)
