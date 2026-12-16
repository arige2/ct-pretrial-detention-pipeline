-- One row per snapshot day: how many people were held pretrial and how many were stuck on a low bond.
select
    snapshot_date,
    count(*)                                                        as people_held,
    median(days_held)                                               as median_days_held,
    count(*) filter (where bond_amount_usd <= {{ var('low_bond_max_usd') }})
                                                                    as low_bond_people,
    count(*) filter (where is_stuck_on_low_bond)                    as stuck_on_low_bond_people
from {{ ref('stg_ct_pretrial__snapshots') }}
group by snapshot_date
