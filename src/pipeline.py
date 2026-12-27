"""Cloud Cost Intelligence (FinOps) MVP (synthetic data, seed 42).

Generates 90 days of cloud billing by service/team/environment plus a
resource inventory, then finds waste (idle, oversized, untagged),
estimates savings, and forecasts next-30-day spend with a linear trend.
Outputs: output/dashboard.html, output/data_quality_report.md,
output/daily_costs.csv, output/waste.csv, SQLite output/finops.db.
"""
import os
import random
import sqlite3
from datetime import date, timedelta

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICES = {"Compute": 42000, "Storage": 9000, "Database": 26000,
            "Networking": 7000, "AI/ML": 18000, "Analytics": 12000}  # base ₹/day
TEAMS = ["data-platform", "growth", "core-app", "ml"]
ENVS = ["prod", "staging", "dev"]


def generate_costs(days=90, seed=42):
    rng = random.Random(seed)
    start = date(2026, 10, 1)
    rows = []
    for d in range(days):
        growth = 1 + d * 0.004  # ~0.4%/day spend growth trend to forecast
        for service, base in SERVICES.items():
            for team in TEAMS:
                env = rng.choice(ENVS)
                share = rng.uniform(0.05, 0.35)
                cost = base * share * growth * rng.uniform(0.85, 1.15)
                if env == "dev" and d % 7 in (5, 6):
                    cost *= 0.4  # dev mostly off at weekends
                rows.append(dict(day=start + timedelta(days=d), service=service,
                                 team=team, environment=env, cost=round(cost, 2)))
    return pd.DataFrame(rows)


def generate_resources(n=400, seed=42):
    rng = random.Random(seed + 7)
    rows = []
    for i in range(n):
        kind = rng.choices(["healthy", "idle", "oversized", "untagged"],
                           weights=[0.62, 0.14, 0.14, 0.10])[0]
        monthly = round(rng.uniform(400, 6000), 2)
        utilisation = {"healthy": rng.uniform(35, 90), "idle": rng.uniform(0, 4),
                       "oversized": rng.uniform(5, 20), "untagged": rng.uniform(10, 70)}[kind]
        saving = {"healthy": 0, "idle": monthly, "oversized": monthly * 0.5,
                  "untagged": monthly * 0.15}[kind]
        rows.append(dict(resource_id=f"res-{i:04d}", service=rng.choice(list(SERVICES)),
                         team=rng.choice(TEAMS), status=kind,
                         utilisation_pct=round(utilisation, 1),
                         monthly_cost=monthly, est_monthly_saving=round(saving, 2)))
    return pd.DataFrame(rows)


def forecast_next_30(daily):
    """Least-squares linear trend on daily totals; returns forecast total."""
    x = list(range(len(daily)))
    y = list(daily)
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    intercept = my - slope * mx
    return round(sum(intercept + slope * (n + i) for i in range(30)), 2), round(slope, 2)


def analyse(costs, resources):
    daily = costs.groupby("day")["cost"].sum()
    forecast, slope = forecast_next_30(daily)
    waste = resources[resources["status"] != "healthy"]
    metrics = dict(
        days=int(costs["day"].nunique()),
        total_spend_90d=round(float(costs["cost"].sum()), 2),
        avg_daily_spend=round(float(daily.mean()), 2),
        top_service=str(costs.groupby("service")["cost"].sum().idxmax()),
        top_team=str(costs.groupby("team")["cost"].sum().idxmax()),
        resources=len(resources),
        waste_resources=len(waste),
        idle=int((resources["status"] == "idle").sum()),
        oversized=int((resources["status"] == "oversized").sum()),
        untagged=int((resources["status"] == "untagged").sum()),
        est_monthly_saving=round(float(resources["est_monthly_saving"].sum()), 2),
        forecast_next_30d=forecast,
        daily_trend_slope=slope,
    )
    metrics["saving_pct_of_monthly"] = round(
        metrics["est_monthly_saving"] / (metrics["avg_daily_spend"] * 30) * 100, 1)
    return metrics, daily


def quality_checks(costs, resources):
    return {
        "no null costs": bool(costs["cost"].notna().all()),
        "positive costs": bool((costs["cost"] > 0).all()),
        "90 days present": costs["day"].nunique() == 90,
        "savings never exceed cost": bool((resources["est_monthly_saving"] <= resources["monthly_cost"]).all()),
        "healthy resources have zero saving": bool(
            (resources.loc[resources["status"] == "healthy", "est_monthly_saving"] == 0).all()),
    }


def main():
    costs, resources = generate_costs(), generate_resources()
    metrics, daily = analyse(costs, resources)
    checks = quality_checks(costs, resources)
    out = os.path.join(ROOT, "output")
    os.makedirs(out, exist_ok=True)
    daily.rename("cost").to_csv(os.path.join(out, "daily_costs.csv"))
    resources[resources["status"] != "healthy"].to_csv(os.path.join(out, "waste.csv"), index=False)
    con = sqlite3.connect(os.path.join(out, "finops.db"))
    costs.to_sql("daily_costs", con, if_exists="replace", index=False)
    resources.to_sql("resources", con, if_exists="replace", index=False)
    con.close()
    report = "# Data quality report\n\n" + "\n".join(
        f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks.items()) + "\n"
    open(os.path.join(out, "data_quality_report.md"), "w").write(report)
    by_service = costs.groupby("service")["cost"].sum().sort_values(ascending=False).round(0)
    html = f"""<html><head><title>Cloud Cost FinOps</title></head>
<body style="font-family:sans-serif;max-width:900px;margin:2rem auto">
<h1>Cloud Cost Intelligence (FinOps)</h1>
<p>Synthetic data (seed 42). 90-day spend: ₹{metrics['total_spend_90d']:,.0f} ·
Avg/day: ₹{metrics['avg_daily_spend']:,.0f} · Top service: <b>{metrics['top_service']}</b> ·
Top team: <b>{metrics['top_team']}</b></p>
<p>Waste: {metrics['waste_resources']}/{metrics['resources']} resources
(idle {metrics['idle']}, oversized {metrics['oversized']}, untagged {metrics['untagged']}) ·
Estimated saving: ₹{metrics['est_monthly_saving']:,.0f}/month ({metrics['saving_pct_of_monthly']}% of monthly spend)</p>
<p>Forecast next 30 days: ₹{metrics['forecast_next_30d']:,.0f} (trend +₹{metrics['daily_trend_slope']:,.0f}/day)</p>
<h2>Spend by service (90 days)</h2>{by_service.to_frame().to_html()}
</body></html>"""
    open(os.path.join(out, "dashboard.html"), "w").write(html)
    print(metrics)
    print("checks:", checks)
    return metrics


if __name__ == "__main__":
    main()
