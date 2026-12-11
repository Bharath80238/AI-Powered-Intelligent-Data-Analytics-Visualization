from datetime import datetime, timedelta
from typing import Dict, List

import numpy as np
import pandas as pd


SAMPLE_CATALOG: List[Dict[str, str]] = [
    {
        "key": "retail_sales",
        "name": "Sample: Retail Sales & Store Performance",
        "description": "Demonstration dataset of multi-region retail store sales, discounts, profit margins, and product categories.",
        "filename": "sample_retail_sales.csv",
    },
    {
        "key": "ecommerce_transactions",
        "name": "Sample: E-Commerce Transactions",
        "description": "Demonstration online order funnel, payment methods, shipping duration, and customer return behavior.",
        "filename": "sample_ecommerce_transactions.csv",
    },
    {
        "key": "employee_analytics",
        "name": "Sample: Employee Workforce Analytics",
        "description": "Demonstration HR metrics covering department, tenure, compensation, performance score, and attrition.",
        "filename": "sample_employee_analytics.csv",
    },
    {
        "key": "customer_behavior",
        "name": "Sample: Customer Behavior & Churn",
        "description": "Demonstration subscription usage, support tickets, NPS score, monthly spend, and churn outcome.",
        "filename": "sample_customer_behavior.csv",
    },
    {
        "key": "financial_transactions",
        "name": "Sample: Financial Ledger Transactions",
        "description": "Demonstration corporate expense & revenue transactions with intentional outliers and quality issues for testing.",
        "filename": "sample_financial_transactions.csv",
    },
    {
        "key": "healthcare_synthetic",
        "name": "Sample: Healthcare Patient Outcomes (Synthetic)",
        "description": "Synthetic clinical visit metrics (age, BMI, blood pressure, glucose, readmission risk) for analytical testing.",
        "filename": "sample_healthcare_synthetic.csv",
    },
    {
        "key": "student_performance",
        "name": "Sample: Student Academic Performance",
        "description": "Demonstration student study hours, attendance rate, test prep, and math/reading/writing exam scores.",
        "filename": "sample_student_performance.csv",
    },
    {
        "key": "time_series_demand",
        "name": "Sample: Daily Energy & Demand Time-Series",
        "description": "Demonstration 24-month daily demand series with seasonality, trend growth, and temperature drivers.",
        "filename": "sample_time_series_demand.csv",
    },
]


def build_sample_dataframe(key: str) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    base_date = datetime(2024, 1, 1)

    if key == "retail_sales":
        n = 360
        regions = ["North", "South", "East", "West"]
        cats = ["Electronics", "Furniture", "Office Supplies", "Apparel"]
        dates = [base_date + timedelta(days=int(i * 1.5)) for i in range(n)]
        cat = rng.choice(cats, size=n, p=[0.32, 0.24, 0.26, 0.18])
        units = rng.integers(1, 25, size=n)
        price = np.where(cat == "Electronics", rng.uniform(180, 900, n), np.where(cat == "Furniture", rng.uniform(120, 650, n), rng.uniform(15, 140, n)))
        discount = np.round(rng.choice([0.0, 0.05, 0.10, 0.15, 0.25], size=n, p=[0.4, 0.25, 0.2, 0.1, 0.05]), 2)
        revenue = np.round(units * price * (1 - discount), 2)
        profit = np.round(revenue * (0.28 - discount * 0.6 + rng.normal(0, 0.04, n)), 2)
        df = pd.DataFrame({
            "order_id": [f"ORD-{1000+i}" for i in range(n)],
            "order_date": [d.strftime("%Y-%m-%d") for d in dates],
            "region": rng.choice(regions, size=n),
            "category": cat,
            "units_sold": units,
            "unit_price": np.round(price, 2),
            "discount_pct": discount,
            "revenue": revenue,
            "profit": profit,
        })
        # Inject mild realistic quality quirks
        df.loc[5, "region"] = " north "
        df.loc[12, "profit"] = np.nan
        df.loc[18, "revenue"] = revenue[18] * 4.5
        return df

    if key == "ecommerce_transactions":
        n = 320
        channels = ["Organic Search", "Paid Social", "Email", "Direct", "Referral"]
        payments = ["Credit Card", "PayPal", "Apple Pay", "Bank Transfer"]
        dates = [base_date + timedelta(days=int(i * 1.2)) for i in range(n)]
        order_val = np.round(rng.lognormal(mean=4.4, sigma=0.6, size=n), 2)
        ship_days = rng.integers(1, 10, size=n)
        returned = np.where((ship_days > 7) | (rng.random(n) < 0.08), "Yes", "No")
        return pd.DataFrame({
            "transaction_id": [f"TX-{5000+i}" for i in range(n)],
            "order_date": [d.strftime("%Y-%m-%d") for d in dates],
            "channel": rng.choice(channels, size=n),
            "payment_method": rng.choice(payments, size=n),
            "items_count": rng.integers(1, 8, size=n),
            "order_value": order_val,
            "shipping_days": ship_days,
            "returned": returned,
        })

    if key == "employee_analytics":
        n = 280
        depts = ["Engineering", "Sales", "Marketing", "Operations", "Finance"]
        dept = rng.choice(depts, size=n, p=[0.35, 0.25, 0.15, 0.15, 0.10])
        tenure = np.round(rng.uniform(0.3, 14.0, size=n), 1)
        salary = np.round(52000 + tenure * 3800 + np.where(dept == "Engineering", 24000, np.where(dept == "Finance", 12000, 0)) + rng.normal(0, 6500, n), 0)
        perf = np.round(np.clip(rng.normal(3.7, 0.65, size=n), 1.0, 5.0), 2)
        attrition = np.where((perf < 2.8) | ((salary < 65000) & (tenure > 3)) | (rng.random(n) < 0.07), "Yes", "No")
        return pd.DataFrame({
            "employee_id": [f"EMP-{200+i}" for i in range(n)],
            "department": dept,
            "tenure_years": tenure,
            "annual_salary": salary,
            "performance_score": perf,
            "remote_days_per_week": rng.integers(0, 6, size=n),
            "attrition": attrition,
        })

    if key == "customer_behavior":
        n = 350
        plans = ["Starter", "Growth", "Enterprise"]
        plan = rng.choice(plans, size=n, p=[0.45, 0.35, 0.20])
        mrr = np.where(plan == "Starter", 49, np.where(plan == "Growth", 199, 699)) + rng.normal(0, 15, n)
        logins = np.where(plan == "Enterprise", rng.integers(18, 60, n), rng.integers(2, 35, n))
        tickets = rng.poisson(1.8, size=n)
        nps = np.clip(np.round(8.5 - tickets * 0.9 + logins * 0.05 + rng.normal(0, 1.2, n), 1), 0, 10)
        churned = np.where((tickets >= 4) | (logins <= 5), "Churned", "Active")
        return pd.DataFrame({
            "customer_id": [f"CUST-{3000+i}" for i in range(n)],
            "plan_tier": plan,
            "monthly_spend": np.round(np.clip(mrr, 19, 1200), 2),
            "monthly_logins": logins,
            "support_tickets": tickets,
            "nps_score": nps,
            "status": churned,
        })

    if key == "financial_transactions":
        n = 300
        dates = [base_date + timedelta(days=int(i * 1.1)) for i in range(n)]
        acct = rng.choice(["Cloud Infra", "Payroll", "Marketing", "Travel", "Software", "Client Revenue"], size=n)
        amt = np.round(rng.normal(2400, 900, size=n), 2)
        amt = np.where(acct == "Client Revenue", np.abs(amt) * 2.5, np.abs(amt))
        df = pd.DataFrame({
            "ledger_id": [f"LED-{8000+i}" for i in range(n)],
            "posting_date": [d.strftime("%Y-%m-%d") for d in dates],
            "account_category": acct,
            "cost_center": rng.choice(["US-East", "US-West", "EU-Central", "APAC"], size=n),
            "amount_usd": amt,
            "approved": rng.choice(["Approved", "Pending"], size=n, p=[0.9, 0.1]),
        })
        df.loc[10, "amount_usd"] = 48500.0
        df.loc[55, "amount_usd"] = -1200.0
        df.loc[90, "cost_center"] = None
        return pd.concat([df, df.iloc[[3, 4]]], ignore_index=True)

    if key == "healthcare_synthetic":
        n = 300
        age = rng.integers(21, 82, size=n)
        bmi = np.round(np.clip(rng.normal(27.5, 5.2, size=n), 17.0, 46.0), 1)
        bp = np.round(95 + age * 0.48 + bmi * 0.6 + rng.normal(0, 10, n), 0)
        glucose = np.round(78 + bmi * 1.1 + age * 0.25 + rng.normal(0, 14, n), 1)
        risk = np.where((bp > 145) | (glucose > 140), "High", np.where((bp > 128) | (glucose > 115), "Moderate", "Low"))
        return pd.DataFrame({
            "patient_id": [f"PAT-{100+i}" for i in range(n)],
            "age": age,
            "bmi": bmi,
            "systolic_bp": bp,
            "fasting_glucose": glucose,
            "hospital_visits_yr": rng.poisson(1.4, size=n),
            "risk_tier": risk,
        })

    if key == "student_performance":
        n = 260
        prep = rng.choice(["Completed", "None"], size=n, p=[0.42, 0.58])
        study_hrs = np.round(np.clip(rng.normal(11, 4.2, size=n), 1, 25), 1)
        attendance = np.round(np.clip(rng.normal(86, 9, size=n), 50, 100), 1)
        math = np.round(np.clip(38 + study_hrs * 2.1 + attendance * 0.28 + np.where(prep == "Completed", 7, 0) + rng.normal(0, 6, n), 20, 100), 1)
        reading = np.round(np.clip(42 + study_hrs * 1.7 + attendance * 0.30 + np.where(prep == "Completed", 6, 0) + rng.normal(0, 6, n), 20, 100), 1)
        return pd.DataFrame({
            "student_id": [f"STU-{400+i}" for i in range(n)],
            "program_track": rng.choice(["STEM", "Humanities", "Business", "Arts"], size=n),
            "test_prep": prep,
            "weekly_study_hours": study_hrs,
            "attendance_pct": attendance,
            "math_score": math,
            "reading_score": reading,
        })

    if key == "time_series_demand":
        n = 365
        dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(n)]
        day_idx = np.arange(n)
        seasonal = 180 * np.sin(2 * np.pi * day_idx / 30.0) + 95 * np.cos(2 * np.pi * day_idx / 7.0)
        trend = 1200 + day_idx * 1.85
        temp = 18 + 11 * np.sin(2 * np.pi * (day_idx - 80) / 365.0) + rng.normal(0, 2.2, n)
        demand = np.round(trend + seasonal + temp * 8.5 + rng.normal(0, 45, n), 1)
        return pd.DataFrame({
            "date": [d.strftime("%Y-%m-%d") for d in dates],
            "day_of_week": [d.strftime("%A") for d in dates],
            "avg_temp_c": np.round(temp, 1),
            "energy_demand_mwh": demand,
            "peak_load_mw": np.round(demand * 0.068 + rng.normal(0, 3, n), 1),
        })

    raise ValueError(f"Unknown sample dataset key: {key}")
