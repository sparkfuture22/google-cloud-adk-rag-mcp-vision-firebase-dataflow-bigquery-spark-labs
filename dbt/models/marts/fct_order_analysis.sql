{{
    config(
        materialized = "table",
        partition_by = {
            "field": "month",
            "data_type": "date",
            "granularity": "month",
        },
        cluster_by = ["channel", "customer_id"],
    )
}}

with order_totals as (
    select
        order_id,
        sum(line_total) as order_value
    from {{ ref('stg_order_items') }}
    group by order_id
),

orders_with_value as (
    select
        date_trunc(orders.order_date, month) as month,
        orders.channel,
        orders.order_id,
        orders.customer_id,
        customers.customer_type,
        pets.pets,
        order_totals.order_value
    from {{ ref('stg_orders') }} as orders
    inner join order_totals
        using (order_id)
    left join {{ ref('stg_customers') }} as customers
        using (customer_id)
    left join {{ ref('int_customer_pets') }} as pets
        using (customer_id)
)

select
    month,
    channel,
    order_id,
    customer_id,
    customer_type,
    pets,
    order_value,
    count(*) over (partition by month, channel) as order_count,
    sum(order_value) over (partition by month, channel) as total_order_value,
    safe_divide(
        sum(order_value) over (partition by month, channel),
        count(*) over (partition by month, channel)
    ) as average_order_value
from orders_with_value
