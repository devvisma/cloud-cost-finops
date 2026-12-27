# Cloud Cost Intelligence (FinOps)

**Status:** MVP built and running (Day 3, 27 Dec 2026). Project 6 of 10 data projects. Synthetic data (seed 42) — no real cloud bill.

Analyse cloud billing to find waste and forecast spend: 90 days of cost by
service/team/environment, a 400-resource inventory flagged idle / oversized /
untagged, estimated savings, and a next-30-day forecast.

## Architecture
```
generate_costs()      -> 90 days × 6 services × 4 teams (growth trend + dev-weekend dip)
generate_resources()  -> 400 resources with utilisation + waste status
analyse()             -> spend totals, top service/team, waste counts, savings
forecast_next_30()    -> least-squares linear trend on daily totals
quality_checks()      -> output/data_quality_report.md (5 checks)
main()                -> output/dashboard.html, daily_costs.csv, waste.csv, finops.db
```

## Results (synthetic, seed 42)
- 90-day spend **₹89,58,540** · avg ₹99,539/day · top service **Compute**, top team **growth**
- Waste: **168/400 resources** (52 idle, 66 oversized, 50 untagged)
- Estimated saving **₹2,91,248/month** (9.8% of monthly spend):
  idle = full cost, oversized = 50% (right-size), untagged = 15% (governance)
- Forecast next 30 days **₹36,37,462** (trend +₹362/day)
- Data-quality checks: 5/5 PASS

## Run it
```bash
pip install pandas pytest
python src/pipeline.py
pytest -q
open output/dashboard.html
```

## Design decisions
- Savings rules are explicit and conservative, and a test asserts savings
  never exceed a resource's cost and healthy resources save exactly 0.
- Forecast is a transparent least-squares trend (no black box); the slope is
  reported alongside so the assumption is visible.
- SQLite now for portability; tables are plain SQL, ready for PostgreSQL.

## 60-second interview explanation
"I generated 90 days of synthetic cloud billing across six services and four
teams, with a growth trend and a dev-weekend dip, plus 400 resources with
utilisation. The pipeline totals spend, identifies Compute and the growth
team as the biggest drivers, flags 168 wasteful resources — idle, oversized,
untagged — and estimates ₹2.9 lakh a month in savings with explicit rules per
category. A least-squares trend forecasts the next 30 days at ₹36.4 lakh.
Tests check savings are bounded and the forecast follows the trend."

## Roadmap
- [x] Billing + waste + forecast pipeline, dashboard, quality checks, tests
- [ ] Real cloud billing export (AWS CUR / GCP billing) or public dataset
- [ ] Anomaly alerts on daily spend; unit-cost metrics (cost per user/order)
- [ ] Streamlit/Power BI dashboard; Airflow schedule, Docker, GitHub Actions CI

## Honesty note
Scaffolded with AI assistance; built and explained incrementally by visma rai.
Data is synthetic and labelled as such; metrics above are from the seed-42 run.
