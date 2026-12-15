{{
    config(
        materialized = "view",
    )
}}

select
    order_id,
    order_date,
    order_type as channel,
    customer_id
from {{ source('cymbal_pets', 'orders') }}
