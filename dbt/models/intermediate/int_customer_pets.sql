{{
    config(
        materialized = "view",
    )
}}

select
    customer_id,
    array_agg(
        struct(
            pet_id,
            pet_name,
            pet_type,
            age,
            weight,
            activity_level,
            dietary_needs
        )
        order by pet_id
    ) as pets
from {{ ref('stg_pet_profiles') }}
group by customer_id
