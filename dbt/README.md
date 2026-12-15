# Cymbal Pets AOV dbt project

This project stages BigQuery `orders` and `order_items` tables and federates
customer type and pet profiles from Cloud SQL through a BigQuery connection.
`dbt_aov.fct_order_analysis` has one row per order with customer and pet
attributes plus that order's monthly channel AOV. The companion
`dbt_aov.fct_monthly_channel_aov` preserves the monthly/channel reporting grain.
AOV is the sum of discounted line-item totals divided by the number of orders
with item rows. The source tables do not specify a currency, so monetary
measures retain the source price units.

## Run

From this directory, authenticate with Google Cloud Application Default
Credentials, then run:

```bash
./.venv/bin/dbt build --project-dir . --profiles-dir .
```

BigQuery source staging remains views. Cloud SQL staging is materialized into
BigQuery tables when `dbt build` runs, then the partitioned marts are refreshed.
Schedule `dbt build` in the desired orchestrator for recurring updates.

## Models and tests

- `stg_orders` keeps the order identifier, date, and channel.
- `stg_order_items` keeps the order identifier and converts line price from
  `FLOAT64` to `NUMERIC` before aggregation.
- `stg_customers` and `stg_pet_profiles` use `EXTERNAL_QUERY` to project only
  customer type and pet-profile fields from the Cloud SQL database.
- `int_customer_pets` aggregates pet profiles into a stable, ordered array per
  customer so multiple pets do not multiply order rows.
- `fct_order_analysis` has one row per valued order, including `customer_type`,
  a `pets` array with dietary needs, and monthly channel AOV measures.
- `fct_monthly_channel_aov` provides the original one-row-per-month/channel
  reporting output.
- Generic tests enforce non-null and unique `order_id` values in the enriched
  fact as well as source key tests.
- dbt unit tests verify the enriched order fact and monthly AOV aggregation.

## Source profiling and cleaning

Dataplex profile scans ran in `us-central1` after the required service identity
was provisioned:

- Orders scan: `data-profile-7d9fc944` (sampled 511,411 rows); `order_id`,
  `order_date`, and `order_type` had no nulls, and `order_id` had a distinct
  ratio of 1.0. Optional `customer_id`, city, store, and promo-code fields had
  null ratios of approximately 31%, 61%, 63%, and 96%; the models preserve
  source nulls and omit fields irrelevant to AOV.
- Order-items scan: `data-profile-241d73b9` (sampled 50,000 rows); required
  fields had no nulls, prices ranged from 1.19 to 149.96, and quantities from
  1 to 4. `order_id` repeats at line-item grain as expected.
- Customer/pet federation checks: 92,100 customer rows and 7,667 pet rows;
  customer and pet identifiers were unique, and no pet row lacked a customer
  identifier.
- Enriched-fact profile `data-profile-ec67ebdf`: sampled 1,000,000 orders.
  `order_id` had a distinct ratio of 1.0. `customer_id` and `customer_type`
  were null on 32.02% of sampled rows, matching the optional source customer ID;
  no other scalar output fields had nulls. `order_value` ranged from 1.29 to
  1,674.83 and `average_order_value` from 109.00 to 111.20 in that sample.
- Pet-field profile `data-profile-d336316a`: sampled 57,083 nested pet rows.
  The seven pet fields had no nulls in the sample; age ranged from 1 to 10 and
  weight from 1 to 20. Repeated pet IDs in the order-grain fact are expected
  because a customer's profile accompanies each of their orders.

The BigQuery source scans are based on Dataplex samples; Cloud SQL sources are
validated using federated query counts and dbt key tests because they are not
BigQuery tables or GCS objects eligible for these Dataplex scans. The order
uniqueness test checks the complete enriched fact when `dbt build` runs.

The post-build Dataplex profiles use temporary, one-hour-expiring samples. The
full fact contains 1,970,000 orders and has no duplicate order IDs. Orders with
no customer ID retain null customer fields; orders for customers without pet
records retain an empty pet array.
