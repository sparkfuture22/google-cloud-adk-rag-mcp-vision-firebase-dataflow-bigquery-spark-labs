# Executive Summary: January AOV and B2B Promotion

## Main findings

January 2025 average order value (AOV) was **$102.74**, down **6.75%** from
the weighted August–December 2024 AOV of **$110.18**. Against December alone,
AOV declined **6.69%** to $102.74. However, January revenue increased **2.76%**
month over month, from $12.14M to $12.48M, as order volume rose **10.12%**
from 110,274 to 121,439 orders. The AOV decrease therefore reflects a larger
number of lower-value orders, not a decline in total January sales.

The order mix explains much of the change:

- B2B-Wholesale contributed **25,000 orders** (20.6% of January orders) at an
  AOV of **$75.72**.
- Online and Offline AOVs were **$109.97** and **$109.38**.
- The combined non-B2B AOV was **$109.74**. If January's B2B orders had matched
  that AOV, holding the observed order counts constant, blended January AOV
  would also have been $109.74—about **$7.00 (6.8%) higher** than observed.
- All **100** matched B2B customers signed up in January; they generated
  25,000 orders (250 each in the data).

## Promotion and margin impact

`BIGORDER25` appeared on **22,977 of 25,000** January B2B orders (**91.9%**).
The campaign file specifies a 25% discount. Those coded orders generated
**$1,742,505.11** in recorded net sales at an AOV of **$75.84**. Since the
order-item prices already include discounts, applying the campaign's stated
25% to the recorded net amount implies approximately **$580,835** of
price reductions versus full price (estimated full-price value: **$2,323,340**).

This is an estimated **sales discount**, not a measured margin loss. The
available order tables contain discounted selling prices but no product cost,
fulfillment cost, or contribution-margin fields. The promotion's actual margin
impact cannot be calculated from these data alone.

## Next-quarter run-rate scenario

This is a **steady-state scenario, not a statistical forecast**. It assumes
each of the next three months matches January's volume and revenue for Online
and Offline, and repeats January's B2B run-rate of 25,000 orders per month at
the observed B2B AOV of $75.72. Under these assumptions:

| Scenario measure | Three-month projection |
| --- | ---: |
| Orders | 364,317 |
| Net sales in recorded price units | $37.43M |
| Blended monthly AOV | $102.74 |

The projected blended AOV is **$7.00 (6.4%) below** the January non-B2B
baseline AOV of $109.74. The source mart contains B2B-Wholesale orders in
January but none in February, so it does not yet show a continuing B2B
run-rate. The projection should be treated as conditional on the program
actually continuing.

## BigQuery AI.FORECAST: 90-day daily AOV

BigQuery `AI.FORECAST` (TimesFM) generated 90 daily AOV predictions with
95% prediction intervals. The historical series contains 777 daily
observations from **Jan 2, 2023 through Feb 16, 2025**. Consequently the
generated forecast covers **Feb 17–May 17, 2025**; it is a backdated forecast
from the last available observation, **not a current 90-day outlook as of
October 2026**.

| Measure | Forecast |
| --- | ---: |
| Mean daily AOV point prediction across 90 forecast days | $110.25 |
| Average of daily 95% lower prediction bounds | $106.31 |
| Average of daily 95% upper prediction bounds | $114.64 |
| First forecast day (Feb 17, 2025) | $110.50 (95% interval: $106.33–$115.13) |
| Last forecast day (May 17, 2025) | $110.25 (95% interval: $106.30–$114.61) |

The interval averages summarize the daily bounds; they are **not** a 95%
prediction interval for the 90-day average. The 90 rows, including each
day's point forecast, bounds, confidence level, and status, are stored in
`qwiklabs-gcp-03-8a56a34861cf.dbt_aov.aov_daily_forecast_90d`.

### Holdout evaluation and limitations

For a chronological backtest, the last 90 observed days were held out from
the preceding history and scored with `AI.EVALUATE`:

| Metric | Holdout result |
| --- | ---: |
| MAE | $3.44 per day |
| RMSE | $4.66 per day |
| MAPE | 3.30% |
| MASE | 1.57 |

MASE above 1 indicates this holdout error exceeded a naïve benchmark, so the
model is not clearly outperforming that baseline on this series. Along with
the stale source data and the January-only B2B activity, this forecast should
not be used to make current operating decisions. Refresh the source data,
re-run the backtest, and include channel-specific series once the program has
enough history before treating an outlook as current.

## Recommendation

Do not use AOV alone to decide whether to continue the campaign. Track
contribution margin per order and customer cohort retention alongside AOV.
Before extending a blanket 25% offer, add item cost and fulfillment cost data
to the analysis, then test a targeted or tiered bulk offer against a
holdout group. Keep the campaign only if incremental repeat-business margin
and customer value exceed the discount and servicing costs; otherwise narrow
eligibility or raise the minimum order threshold.

## Method and limitations

AOV is calculated from discounted line-item totals divided by order count.
Monthly figures are weighted by order count. The promotion savings estimate
assumes coded order totals represent 75% of full-price value. The projection
holds January non-B2B activity and B2B AOV constant; it does not extrapolate
customer acquisition growth. Prices are shown in the source's recorded units;
the source does not identify a currency. The analysis covers data through
February 2025, and B2B orders are only present in January.
