import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from pipeline import analyse, forecast_next_30, generate_costs, generate_resources, quality_checks  # noqa: E402


def test_generation_deterministic():
    assert generate_costs().equals(generate_costs())
    assert generate_resources().equals(generate_resources())


def test_ninety_days_and_positive():
    costs = generate_costs()
    assert costs["day"].nunique() == 90
    assert (costs["cost"] > 0).all()


def test_waste_savings_bounded():
    res = generate_resources()
    assert (res["est_monthly_saving"] <= res["monthly_cost"]).all()
    assert (res.loc[res["status"] == "healthy", "est_monthly_saving"] == 0).all()
    assert (res.loc[res["status"] == "idle", "est_monthly_saving"]
            == res.loc[res["status"] == "idle", "monthly_cost"]).all()


def test_forecast_grows_with_trend():
    forecast, slope = forecast_next_30([100 + i for i in range(90)])
    assert slope == 1.0
    assert forecast > 30 * 189  # above last-30-days level: trend continues


def test_quality_checks_pass():
    assert all(quality_checks(generate_costs(), generate_resources()).values())
    metrics, _ = analyse(generate_costs(), generate_resources())
    assert metrics["top_service"] == "Compute"
    assert 0 < metrics["saving_pct_of_monthly"] < 30
