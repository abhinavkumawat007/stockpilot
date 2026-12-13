# StockPilot · Intelligent inventory and demand forecasting

**Predict demand. Prevent stockouts. Optimize inventory.**

StockPilot is for retail owners, purchasing teams and inventory analysts who decide which products to buy, when to order and how much cash to commit. A single sales total cannot explain the risk of running out, excess stock or a delayed supplier.

## Decisions the product will support

| Question | Inputs required | Planned capability |
| --- | --- | --- |
| What can I sell today? | Product catalog, on-hand quantities, reservations and receipts | Inventory tracking and stockout alerts |
| How much will customers want? | Dated sales, availability, seasonality and known price or calendar events | Demand forecasts with prediction intervals |
| What should I order? | Forecasts, current stock, inbound orders, service targets and lead times | Replenishment suggestions with visible assumptions |
| What if delivery takes longer? | Alternative lead times and costs | A simulator for comparing scenarios |

## Release boundaries

The foundation includes account access, a protected overview and live API and database checks. The empty overview explains which data is missing. Account creation does not create a business workspace or import data. The navigation identifies planned modules.

Design system and landing work come next, followed by dashboard interactions, authorized inventory management, data preparation, forecasting and recommendations. The detailed [roadmap](../PLAN.md) tracks acceptance separately from implementation.

## Data principles

A future first study can use a subset of M5 sales, prices and calendar events. Sales measure fulfilled demand and can be constrained by availability. M5 does not establish stock balances, supplier performance or lead times. Obtain those inputs separately and explicitly label any synthetic scenario.

Start with seasonal naive forecasts and compare statistical methods and LightGBM on chronological rolling windows. Report error by horizon and product group with appropriate MAE, RMSE or WAPE and uncertainty. Document missing inputs and assumptions before making a recommendation. No training, forecasts, generated performance scores or purchasing actions are part of Phase 1.
