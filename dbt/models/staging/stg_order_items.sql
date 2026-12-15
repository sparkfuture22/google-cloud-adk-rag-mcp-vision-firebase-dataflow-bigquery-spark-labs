{{
    config(
        materialized = "view",
    )
}}

select
    order_id,
    cast(price as numeric) as line_total
from {{ source('cymbal_pets', 'order_items') }}
