"""Export small, aggregated tables from DuckDB to CSV (docs/data) for the Power BI web report.
Only counts and averages are exported, never person-level rows."""
from pathlib import Path

import duckdb

DB = "data/warehouse/ct_pretrial.duckdb"
OUT = Path("docs/data")

EXPORTS = {
    "daily_population": "select * from marts.fct_daily_population order by snapshot_date",
    "low_bond_today": "select * from marts.mart_low_bond_today where people_held > 0 order by facility",
    "facility_month": "select * from marts.mart_facility_month order by month, facility",
    "stays_by_bond": """
        select case when latest_bond_usd <= 5000 then '1. $5,000 or less'
                    when latest_bond_usd <= 50000 then '2. $5,001 - $50,000'
                    else '3. Over $50,000' end as bond_group,
               latest_offense_level as offense_level,
               count(*) as finished_stays,
               median(days_held) as median_days_held,
               round(quantile_cont(days_held, 0.9)) as p90_days_held
        from marts.fct_stays
        where not still_held and first_seen > date '2025-01-01'
        group by 1, 2 order by 1, 2""",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(DB, read_only=True) as con:
        for name, sql in EXPORTS.items():
            df = con.sql(sql).df()
            df.to_csv(OUT / f"{name}.csv", index=False)
            print(f"{name}: {len(df):,} rows -> {OUT / (name + '.csv')}")


if __name__ == "__main__":
    main()
