{{
    config(
        materialized = "table",
    )
}}

select
    pet_id,
    customer_id,
    pet_name,
    pet_type,
    age,
    weight,
    activity_level,
    dietary_needs
from external_query(
    '{{ var("cloudsql_connection") }}',
    'SELECT pet_id, customer_id, pet_name, pet_type, age, weight, activity_level, dietary_needs FROM pet_profiles'
)
