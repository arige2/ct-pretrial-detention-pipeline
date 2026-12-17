"""Make a small, fake bronze file so CI can run dbt without Azure.

It writes data/bronze/ct_pretrial.parquet with the same text columns the
CT Open Data API returns. All people are invented. One day is written twice
on purpose, to prove the dedupe step works (like the real 3 doubled days).

It refuses to overwrite a real file unless you pass --force.
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

OUT = Path("data/bronze/ct_pretrial.parquet")
START = date(2026, 1, 1)
DAYS = 60
PEOPLE = 40
FACILITIES = ["HARTFORD CC", "NEW HAVEN CC", "BRIDGEPORT CC", "YORK CI", "GARNER"]
OFFENSES = ["ASSAULT 3RD DEG AM", "BURGLARY 3RD DEG DF", "LARCENY 6TH DEG CM",
            "ROBBERY 1ST DEG BF", "VIOL OF PROBATION F", "BREACH OF PEACE BM"]
DOUBLED_DAY = START + timedelta(days=20)


def make_rows():
    rng = random.Random(42)
    people = []
    for i in range(PEOPLE):
        people.append({
            "identifier": f"FAKE{i:04d}",
            "admitted": START - timedelta(days=rng.choice([5, 20, 45, 90, 200, 500])),
            "release_day": rng.randint(10, DAYS + 10),
            "race": rng.choice(["WHITE", "BLACK", "HISPANIC"]),
            "gender": rng.choice(["M", "F"]),
            "age": str(rng.randint(18, 70)),
            "bond": str(rng.choice([500, 2500, 5000, 20000, 150000])),
            "offense": rng.choice(OFFENSES),
            "facility": rng.choice(FACILITIES),
            "detainer": rng.choice(["NONE", "NONE", "NONE", "FEDERAL"]),
        })
    rows = []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        for p in people:
            if d >= p["release_day"]:
                continue
            row = (day.isoformat() + "T00:00:00.000", p["identifier"],
                   p["admitted"].isoformat() + "T00:00:00.000", p["race"], p["gender"],
                   p["age"], p["bond"], p["offense"], p["facility"], p["detainer"])
            rows.append(row)
            if day == DOUBLED_DAY:
                rows.append(row)
    return rows


def main():
    if OUT.exists() and "--force" not in sys.argv:
        sys.exit(f"{OUT} already exists (real data?). Use --force to overwrite.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Path("data/warehouse").mkdir(parents=True, exist_ok=True)
    rows = make_rows()
    con = duckdb.connect()
    con.execute("""create table t (download_date varchar, identifier varchar,
        latest_admission_date varchar, race varchar, gender varchar, age varchar,
        bond_amount varchar, offense varchar, facility varchar, detainer varchar)""")
    con.executemany("insert into t values (?,?,?,?,?,?,?,?,?,?)", rows)
    con.execute(f"copy t to '{OUT}' (format parquet)")
    print(f"Wrote {len(rows):,} fake rows to {OUT}")


if __name__ == "__main__":
    main()
