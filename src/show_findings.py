"""Print the headline numbers from the DuckDB marts (run after dbt build)."""
import duckdb

DB = "data/warehouse/ct_pretrial.duckdb"

QUERIES = {
    "Latest day: people held and people stuck on a low bond (<= $5,000, 31-365 days, no detainer)": """
        select snapshot_date, people_held, median_days_held,
               low_bond_people, stuck_on_low_bond_people,
               round(100.0 * stuck_on_low_bond_people / people_held, 1) as pct_stuck
        from marts.fct_daily_population
        order by snapshot_date desc limit 1""",
    "Daily population: first day, last day, average": """
        select min(snapshot_date) as first_day, max(snapshot_date) as last_day,
               round(avg(people_held)) as avg_people_held,
               round(avg(stuck_on_low_bond_people)) as avg_stuck_on_low_bond
        from marts.fct_daily_population""",
    "Low bond today by facility": """
        select * from marts.mart_low_bond_today
        where people_held > 0 order by stuck_on_low_bond desc""",
    "Finished stays: how long people waited, by latest bond": """
        select case when latest_bond_usd <= 5000 then 'bond <= $5,000'
                    when latest_bond_usd <= 50000 then '$5,001 - $50,000'
                    else 'over $50,000' end as bond_group,
               count(*) as stays,
               median(days_held) as median_days,
               round(quantile_cont(days_held, 0.9)) as p90_days
        from marts.fct_stays
        where not still_held and first_seen > date '2025-01-01'
        group by 1 order by min(latest_bond_usd)""",
    "Longest current stuck-on-low-bond stays (top 5)": """
        select identifier, admission_date, days_held, latest_bond_usd,
               latest_offense, latest_offense_level, latest_facility
        from marts.fct_stays
        where still_held and latest_bond_usd <= 5000 and not ever_had_detainer and days_held <= 365
        order by days_held desc limit 5""",
}

with duckdb.connect(DB, read_only=True) as con:
    for title, sql in QUERIES.items():
        print(f"\n== {title}")
        print(con.sql(sql))
