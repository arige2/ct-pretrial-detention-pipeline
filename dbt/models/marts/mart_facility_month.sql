-- Monthly average population per facility (average of the daily counts).
with daily as (
    select snapshot_date, facility,
           count(*) as people,
           count(*) filter (where bond_amount_usd <= {{ var('low_bond_max_usd') }}) as low_bond_people,
           avg(days_held) as avg_days_held
    from {{ ref('stg_ct_pretrial__snapshots') }}
    group by snapshot_date, facility
)
select
    date_trunc('month', snapshot_date)::date as month,
    facility,
    round(avg(people), 1)                    as avg_daily_people,
    round(avg(low_bond_people), 1)           as avg_daily_low_bond_people,
    round(avg(avg_days_held), 1)             as avg_days_held
from daily
group by 1, 2
