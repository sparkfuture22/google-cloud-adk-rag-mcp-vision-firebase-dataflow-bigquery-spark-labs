{{
    config(
        materialized = "table",
        partition_by = {
            "field": "month",
            "data_type": "date",
            "granularity": "month",
        },
        cluster_by = ["channel"],
    )
}}

select
    month,
    channel,
    count(*) as order_count,
    sum(order_value) as total_order_value,
    safe_divide(sum(order_value), count(*)) as average_order_value
from {{ ref('fct_order_analysis') }}
group by
    month,
    channel
