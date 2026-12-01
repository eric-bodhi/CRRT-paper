"""Draw the label adjudication sample (Part 5.1 step 4) -> `adjudication_sample`.

A stratified sample of included circuits by `termination_class`, one stratum
per `outcomes.circuit_failure.adjudication_strata` entry, drawn with
`reproducibility.random_seed` (docs/decisions.md 2026-10-04, "Adjudication
sample"). It is frozen before any model is fit, so model output cannot steer
which circuits a clinician reviews ("Clinical review waits for a clinical
mentor").

The table is row-level data and is never committed (Part 2.4). What is
committed is the fingerprint this module prints: a SHA-256 over the sampled
circuits' (stay_id, circuit_start), which do not depend on row numbering. A
rerun on the same data reproduces the sample, and a matching fingerprint
proves it. A different fingerprint means the sample moved and must be logged.

`adjudication_practice` holds a few more circuits per stratum, drawn after
the sample from what it left, for the calibration session; their verdicts
are never counted.

`adjudication_assignment` says who reads which circuit (docs/decisions.md
2026-12-01, "Two readers split the sample"). The sample is split between
the two `split` readers, a patient's circuits all to one reader, each
stratum about evenly. The `overlap` reader reads `overlap_fraction` of each
stratum again, about half from each split reader's circuits, for agreement
between clinicians. It is drawn by the same generator after the practice
circuits, so neither the sample nor the practice set moves, and has its own
fingerprint.

`review_order` shuffles the strata together, so a circuit's position does
not reveal its stratum. `stratum` and `termination_class` are for the
analysis only; nothing shown to the adjudicator may include them. `weight`
is the stratum's frame size over the circuits drawn, for kappa weighted
back to the frame.

Prints aggregates only, every count under `reporting.small_cell_threshold`
suppressed (Part 1.4).

Usage: uv run python -m crrt.adjudication
"""

import hashlib
from collections import defaultdict
from typing import Any

import duckdb
import numpy as np

from crrt import config
from crrt.report import count


def draw(con: duckdb.DuckDBPyConnection, cfg: dict[str, Any]) -> None:
    """Build `adjudication_sample` and `adjudication_practice` from
    crrt_circuits and crrt_cohort."""
    cf = cfg["outcomes"]["circuit_failure"]
    strata = cf["adjudication_strata"]
    rng = np.random.default_rng(cfg["reproducibility"]["random_seed"])
    drawn: list[tuple] = []
    left: dict[str, list[int]] = {}
    for name, s in strata.items():
        # Sorted, so the same seed picks the same circuits on any machine.
        frame = [r[0] for r in con.execute(
            "SELECT c.circuit_id FROM crrt_circuits AS c "
            "JOIN crrt_cohort AS k USING (circuit_id) "
            "WHERE k.included AND list_contains(?, c.termination_class) "
            "ORDER BY c.circuit_id",
            [s["classes"]],
        ).fetchall()]
        n = s["circuits"]
        if len(frame) < n:
            raise ValueError(f"stratum {name}: {n} circuits requested, and the frame is smaller")
        picked = sorted(rng.choice(len(frame), size=n, replace=False))
        drawn += [(frame[i], name, len(frame), n) for i in picked]
        chosen = set(picked)
        left[name] = [c for i, c in enumerate(frame) if i not in chosen]
    order = rng.permutation(len(drawn)) + 1

    # Practice circuits come from what the sample left, and only after it is
    # drawn: the generator reaches them last, so they cannot move the sample.
    per = cf["adjudication_practice_per_stratum"]
    practice = [(int(c), name) for name, frame in left.items()
                for c in rng.choice(frame, size=per, replace=False)]
    practice_order = rng.permutation(len(practice)) + 1

    con.execute("CREATE OR REPLACE TEMP TABLE adjudication_drawn (circuit_id BIGINT, "
                "stratum VARCHAR, frame_circuits INTEGER, drawn_circuits INTEGER, "
                "review_order INTEGER)")
    con.executemany("INSERT INTO adjudication_drawn VALUES (?, ?, ?, ?, ?)",
                    [(*d, int(o)) for d, o in zip(drawn, order)])
    con.execute(
        "CREATE OR REPLACE TABLE adjudication_sample AS "
        "SELECT d.review_order, c.circuit_id, c.subject_id, c.stay_id, "
        "       c.circuit_start, c.circuit_end, d.stratum, c.termination_class, "
        "       d.frame_circuits, d.drawn_circuits, "
        "       d.frame_circuits / d.drawn_circuits AS weight "
        "FROM adjudication_drawn AS d JOIN crrt_circuits AS c USING (circuit_id) "
        "ORDER BY d.review_order"
    )
    con.execute("CREATE OR REPLACE TEMP TABLE adjudication_practice_drawn "
                "(circuit_id BIGINT, stratum VARCHAR, practice_order INTEGER)")
    con.executemany("INSERT INTO adjudication_practice_drawn VALUES (?, ?, ?)",
                    [(*p, int(o)) for p, o in zip(practice, practice_order)])
    con.execute(
        "CREATE OR REPLACE TABLE adjudication_practice AS "
        "SELECT d.practice_order, c.circuit_id, c.subject_id, c.stay_id, "
        "       c.circuit_start, c.circuit_end, d.stratum, c.termination_class "
        "FROM adjudication_practice_drawn AS d JOIN crrt_circuits AS c USING (circuit_id) "
        "ORDER BY d.practice_order"
    )
    assign(con, cfg, rng)


def assign(con: duckdb.DuckDBPyConnection, cfg: dict[str, Any], rng: np.random.Generator) -> None:
    """Build `adjudication_assignment` from `adjudication_sample`: one row
    per circuit a reader reads, `review_order` 1 to that reader's count, in
    the sample's own (shuffled) order."""
    readers = cfg["outcomes"]["circuit_failure"]["adjudication_readers"]
    split = readers["split"]
    sample = con.execute("SELECT review_order, subject_id, stratum FROM adjudication_sample "
                         "ORDER BY review_order").fetchall()

    # A patient's circuits go to one reader. Patients are grouped by the
    # strata of their circuits and dealt out in turn within each group, each
    # group starting with the reader who has fewer circuits so far, so every
    # stratum and the totals split about evenly.
    by_patient: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for order, subject, stratum in sample:
        by_patient[subject].append((order, stratum))
    groups: dict[tuple, list[int]] = defaultdict(list)
    for subject, circuits in sorted(by_patient.items()):
        groups[tuple(sorted(s for _, s in circuits))].append(subject)
    reader_of: dict[int, str] = {}
    load = dict.fromkeys(split, 0)
    for key in sorted(groups):
        turn = sorted(split, key=lambda r: (load[r], split.index(r)))
        for i, j in enumerate(rng.permutation(len(groups[key]))):
            for order, _ in by_patient[groups[key][j]]:
                reader_of[order] = turn[i % len(turn)]
                load[turn[i % len(turn)]] += 1

    # The overlap: overlap_fraction of each stratum, dealt between the split
    # readers' circuits the same way, then drawn at random within each.
    overlap: list[int] = []
    taken = dict.fromkeys(split, 0)
    for name in cfg["outcomes"]["circuit_failure"]["adjudication_strata"]:
        in_stratum = [o for o, _, s in sample if s == name]
        k = round(len(in_stratum) * readers["overlap_fraction"])
        turn = sorted(split, key=lambda r: (taken[r], split.index(r)))
        for i, r in enumerate(turn):
            n = k // len(turn) + (i < k % len(turn))
            pool = [o for o in in_stratum if reader_of[o] == r]
            overlap += [int(o) for o in rng.choice(pool, size=n, replace=False)]
            taken[r] += n

    rows = [(r, o) for o, r in reader_of.items()] + [(readers["overlap"], o) for o in overlap]
    con.execute("CREATE OR REPLACE TEMP TABLE adjudication_readers_drawn "
                "(reader VARCHAR, sample_order INTEGER)")
    con.executemany("INSERT INTO adjudication_readers_drawn VALUES (?, ?)", rows)
    con.execute(
        "CREATE OR REPLACE TABLE adjudication_assignment AS "
        "SELECT d.reader, "
        "       row_number() OVER (PARTITION BY d.reader ORDER BY d.sample_order)::INTEGER AS review_order, "
        "       d.sample_order, s.circuit_id, s.stay_id, s.circuit_start, s.stratum "
        "FROM adjudication_readers_drawn AS d "
        "JOIN adjudication_sample AS s ON s.review_order = d.sample_order "
        "ORDER BY d.reader, review_order"
    )


def assignment_fingerprint(con: duckdb.DuckDBPyConnection) -> str:
    """SHA-256 over each reader's (review_order, stay_id, circuit_start), in a
    fixed order. It covers the order too, because a returned verdict names
    its circuit by the reader's review_order."""
    rows = con.execute(
        "SELECT reader, review_order, stay_id, circuit_start FROM adjudication_assignment "
        "ORDER BY reader, review_order"
    ).fetchall()
    text = "\n".join(f"{r},{o},{stay},{start.isoformat()}" for r, o, stay, start in rows)
    return hashlib.sha256(text.encode()).hexdigest()


def fingerprint(con: duckdb.DuckDBPyConnection, table: str = "adjudication_sample") -> str:
    """SHA-256 over the sampled (stay_id, circuit_start), in a fixed order."""
    rows = con.execute(
        f"SELECT stay_id, circuit_start FROM {table} ORDER BY stay_id, circuit_start"
    ).fetchall()
    text = "\n".join(f"{stay},{start.isoformat()}" for stay, start in rows)
    return hashlib.sha256(text.encode()).hexdigest()


def summarize(con: duckdb.DuckDBPyConnection, cfg: dict[str, Any]) -> None:
    small = cfg["reporting"]["small_cell_threshold"]
    rows = con.execute(
        "SELECT stratum, any_value(frame_circuits), count(*), "
        "       count(DISTINCT subject_id), any_value(weight) "
        "FROM adjudication_sample GROUP BY stratum ORDER BY stratum"
    ).fetchall()
    print(f"{'stratum':18s} {'frame':>7s} {'drawn':>6s} {'patients':>9s} {'weight':>7s}")
    for stratum, frame, n, patients, weight in rows:
        print(f"{stratum:18s} {count(frame, small):>7s} {count(n, small):>6s} "
              f"{count(patients, small):>9s} {weight:>7.2f}")
    total, patients = con.execute(
        "SELECT count(*), count(DISTINCT subject_id) FROM adjudication_sample"
    ).fetchone()
    print(f"{'total':18s} {'':>7s} {count(total, small):>6s} {count(patients, small):>9s}")
    sha = fingerprint(con)
    frozen = cfg["outcomes"]["circuit_failure"]["adjudication_sample_sha256"]
    print(f"\nfingerprint (sha256 of stay_id, circuit_start): {sha}")
    print("matches the frozen sample" if sha == frozen else
          "DOES NOT MATCH the frozen sample in the config: the circuits or the "
          "cohort changed. Log it as a deviation before adjudicating.")
    print(f"practice circuits: {count(con.execute('SELECT count(*) FROM adjudication_practice').fetchone()[0], small)}, "
          f"fingerprint {fingerprint(con, 'adjudication_practice')}")

    strata = list(cfg["outcomes"]["circuit_failure"]["adjudication_strata"])
    cells = dict(((r, s), n) for r, s, n in con.execute(
        "SELECT reader, stratum, count(*) FROM adjudication_assignment GROUP BY ALL").fetchall())
    readers = sorted({r for r, _ in cells})
    print(f"\n{'reader':8s}" + "".join(f" {s:>18s}" for s in strata) + f" {'total':>6s} {'patients':>9s}")
    for r in readers:
        total, patients = con.execute(
            "SELECT count(*), count(DISTINCT s.subject_id) FROM adjudication_assignment AS a "
            "JOIN adjudication_sample AS s USING (circuit_id) WHERE a.reader = ?", [r]).fetchone()
        print(f"{r:8s}" + "".join(f" {count(cells.get((r, s), 0), small):>18s}" for s in strata)
              + f" {count(total, small):>6s} {count(patients, small):>9s}")
    sha = assignment_fingerprint(con)
    frozen = cfg["outcomes"]["circuit_failure"]["adjudication_assignment_sha256"]
    print(f"assignment fingerprint: {sha}")
    print("matches the frozen assignment" if sha == frozen else
          "DOES NOT MATCH the frozen assignment in the config. Log it as a deviation before adjudicating.")


def main() -> None:
    cfg = config.load()
    con = duckdb.connect(str(config.path(cfg, "duckdb")))
    draw(con, cfg)
    summarize(con, cfg)
    con.close()


if __name__ == "__main__":
    main()
