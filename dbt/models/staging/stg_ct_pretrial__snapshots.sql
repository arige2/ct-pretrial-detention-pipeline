with source as (
    select distinct * from {{ source('bronze', 'ct_pretrial') }}
),

typed as (
    select
        cast(left(download_date, 10) as date)          as snapshot_date,
        identifier,
        cast(left(latest_admission_date, 10) as date)  as admission_date,
        race,
        gender,
        try_cast(age as integer)                        as age,
        try_cast(bond_amount as integer)                as bond_amount_usd,
        trim(regexp_replace(offense, '\s+[A-Z]{1,2}$', '')) as offense_description,
        regexp_extract(offense, '\s([A-Z]{1,2})$', 1)       as offense_code,
        facility,
        detainer
    from source
)

select
    snapshot_date || '|' || identifier                  as person_day_key,
    *,
    snapshot_date - admission_date                      as days_held,
    coalesce(detainer, 'NONE') <> 'NONE'                as has_detainer,
    coalesce(bond_amount_usd <= {{ var('low_bond_max_usd') }}, false)
        and snapshot_date - admission_date > {{ var('long_stay_days') }}
        and snapshot_date - admission_date <= {{ var('max_pretrial_days') }}
        and coalesce(detainer, 'NONE') = 'NONE'         as is_stuck_on_low_bond,
    case
        when offense_code like '%F' then 'Felony'
        when offense_code like '%M' then 'Misdemeanor'
        else 'Other'
    end                                                 as offense_level,
    case when length(offense_code) = 2 then left(offense_code, 1) end as offense_class
from typed
