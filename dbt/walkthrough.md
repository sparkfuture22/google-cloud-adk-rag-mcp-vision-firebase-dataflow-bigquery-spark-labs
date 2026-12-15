# AOV model walkthrough

## Profiling evidence

- Dataplex Data Profile Job ID: `data-profile-7d9fc944` (orders)
- Dataplex Data Profile Job ID: `data-profile-241d73b9` (order_items)
- Profile summary: The scans sampled 511,411 orders and 50,000 order-item
  records. Required source fields were non-null in the profiles. Orders had a
  sampled `order_id` distinct ratio of 1.0. Item `order_id` was non-unique, as
  expected for line-item records. Optional customer, address, store, and promo
  fields were frequently null; these source values are preserved.

Cloud SQL metadata was read using the Data Agent Kit. Federated checks returned
92,100 customers and 7,667 pet profiles, with no duplicate customer IDs,
duplicate pet IDs, or pet profiles without a customer ID. Cloud SQL tables
cannot be profiled directly by the BigQuery/GCS Dataplex scanner; dbt key tests
validate those source identifiers.

## Transformations

| Field | Description |
| --- | --- |
| **Destination schema considered** | `stg_orders.order_id`, `order_date`, `channel`, and `customer_id`; source `order_type` maps to `channel`. |
| **Issue Detected** | Enrichment needs the customer key while optional source fields include nulls. |
| **Transformation Applied** | Project `order_id`, `order_date`, `order_type`, and `customer_id`, aliasing `order_type` as `channel`; preserve nullable customer IDs. |
| **Benefit** | Keeps staging narrow and provides the key for the customer profile join. |

| Field | Description |
| --- | --- |
| **Destination schema considered** | `stg_order_items.order_id` and `line_total NUMERIC`. |
| **Issue Detected** | Source line price is `FLOAT64`, while numeric monetary aggregation benefits from fixed decimal arithmetic. |
| **Transformation Applied** | Cast `price` to `NUMERIC` and alias it as `line_total`; no source rows are filtered. |
| **Benefit** | Aggregates line values using fixed-decimal arithmetic and preserves failures for unexpected invalid values rather than silently nulling them. |

| Field | Description |
| --- | --- |
| **Destination schema considered** | `stg_customers.customer_id` and `customer_type`; `stg_pet_profiles` includes pet identity, type, age, weight, activity, and dietary needs. |
| **Issue Detected** | Cloud SQL is a separate source, and each customer can have multiple pet profiles. |
| **Transformation Applied** | Use BigQuery `EXTERNAL_QUERY` to project only recommendation-relevant fields; aggregate pet profiles into an ordered array per customer before joining orders. |
| **Benefit** | Enriches orders with dietary needs without including unrelated contact data or multiplying order rows. |

| Field | Description |
| --- | --- |
| **Destination schema considered** | `fct_order_analysis` at one row per valued order, with customer and pet data and monthly/channel AOV measures. |
| **Issue Detected** | Line-item and pet-profile rows both repeat, so joining raw rows would inflate values and break `order_id` uniqueness. |
| **Transformation Applied** | Aggregate line prices per order and pet profiles per customer before joining; calculate monthly channel AOV with window aggregates. Keep `fct_monthly_channel_aov` as a separate month/channel summary. |
| **Benefit** | Maintains a unique order key and recommendation context while preserving the monthly/channel report. |

## Quality review profiling evidence

- Post-transformation Dataplex Profile Job IDs:
  `data-profile-ec67ebdf` (1,000,000-row enriched order sample) and
  `data-profile-d336316a` (57,083 flattened pet rows); both temporary inputs
  were set to expire after one hour.
- Profile comparison summary: `order_id` had a distinct ratio of 1.0 in the
  enriched sample; the full-table uniqueness test passed. Customer ID and
  customer type were null on 32.02% of sampled orders, reflecting nullable
  source order customer IDs; the model does not filter or substitute these
  values. Other scalar fields in the enriched order sample had no nulls. All
  seven flattened pet fields had no nulls in their sample; age ranged from 1 to
  10 and weight from 1 to 20. No unexpected null increases or value range
  shifts were observed. Orders without pet rows have empty arrays.

## Verification plan

`dbt build` completed successfully: 29 of 29 steps passed, including unique
and non-null order key tests on both `stg_orders` and `fct_order_analysis`,
customer/pet key tests, and unit tests for enriched orders and monthly AOV.
Both marts were materialized. The post-build review used Dataplex profiles on
the temporary enriched-fact and flattened-pet samples described above.
