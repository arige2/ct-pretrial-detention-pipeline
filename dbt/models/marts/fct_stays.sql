-- One row per pretrial stay (person + admission date), built from the daily snapshots.
with s as (select * from {{ ref('stg_ct_pretrial__snapshots') }}),
latest as (select max(snapshot_date) as max_date from s)

select
    s.identifier || '|' || s.admission_date                      as stay_key,
    s.identifier,
    s.admission_date,
    min(s.snapshot_date)                                         as first_seen,
    max(s.snapshot_date)                                         as last_seen,
    max(s.snapshot_date) = any_value(latest.max_date)            as still_held,
    max(s.days_held)                                             as days_held,
    arg_max(s.bond_amount_usd, s.snapshot_date)                  as latest_bond_usd,
    arg_max(s.offense_description, s.snapshot_date)              as latest_offense,
    arg_max(s.offense_level, s.snapshot_date)                    as latest_offense_level,
    arg_max(s.facility, s.snapshot_date)                         as latest_facility,
    arg_min(s.age, s.snapshot_date)                              as age_at_first_seen,
    bool_or(s.has_detainer)                                      as ever_had_detainer,
    any_value(s.race)                                            as race,
    any_value(s.gender)                                          as gender
from s cross join latest
group by s.identifier, s.admission_date
