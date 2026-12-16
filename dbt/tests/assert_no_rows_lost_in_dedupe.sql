-- Fails if the staging model has fewer person-days than the distinct person-days in bronze.
with bronze as (
    select count(distinct download_date || identifier) as n from {{ source('bronze', 'ct_pretrial') }}
),
stg as (select count(*) as n from {{ ref('stg_ct_pretrial__snapshots') }})
select * from bronze, stg where bronze.n <> stg.n
