-- People held on the latest day with a bond at or below the low-bond line, by facility.
with s as (select * from {{ ref('stg_ct_pretrial__snapshots') }}),
latest as (select max(snapshot_date) as d from s)

select
    s.facility,
    count(*)                                                   as people_held,
    count(*) filter (where s.bond_amount_usd <= {{ var('low_bond_max_usd') }})
                                                               as low_bond_people,
    count(*) filter (where s.is_stuck_on_low_bond)                as stuck_on_low_bond,
    median(s.days_held) filter (where s.bond_amount_usd <= {{ var('low_bond_max_usd') }})
                                                               as low_bond_median_days
from s join latest on s.snapshot_date = latest.d
group by s.facility
