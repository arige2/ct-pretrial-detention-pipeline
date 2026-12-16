select * from {{ ref('stg_ct_pretrial__snapshots') }} where days_held < 0
