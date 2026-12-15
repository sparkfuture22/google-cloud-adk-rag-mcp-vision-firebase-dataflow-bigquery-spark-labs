{{
    config(
        materialized = "table",
    )
}}

select
    customer_id,
    customer_type
from external_query(
    '{{ var("cloudsql_connection") }}',
    'SELECT customer_id, customer_type FROM customers'
)
