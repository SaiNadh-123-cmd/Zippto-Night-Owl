"""Offline pre-aggregation script for Zippto Night Owl.

Reads raw CSV/JSON datasets once and writes compact Parquet/JSON aggregates
under `data_agg/` so `app.py` runs in <150 MB RAM on Streamlit Community Cloud.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from data_pipeline import load_all_data

BASE_DIR = Path(__file__).resolve().parent
AGG_DIR = BASE_DIR / "data_agg"


def main() -> None:
    AGG_DIR.mkdir(exist_ok=True)
    data = load_all_data()
    orders: pd.DataFrame = data["orders"]
    stores: pd.DataFrame = data["stores"]
    exp: pd.DataFrame = data["experiment"]
    store_nights: pd.DataFrame = data["store_nights"]
    dq_audit: pd.DataFrame = data["dq_audit"]

    # 1. Core KPI & Store Cube (all metrics needed for Pages 1, 2, 3, 4, 5)
    cube_dims = [
        "store_id",
        "city",
        "period",
        "day_night",
        "hour_band",
        "week_start",
        "experiment_group",
    ]
    orders["delivered_orders"] = 1
    agg_cube = (
        orders.groupby(cube_dims, dropna=False, as_index=False)
        .agg(
            delivered_orders=("delivered_orders", "sum"),
            on_time_sum=("on_time", "sum"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            goods_cost=("goods_cost", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
        )
    )
    agg_cube["delivered_orders"] = agg_cube["delivered_orders"].astype("int32")
    agg_cube["on_time_sum"] = agg_cube["on_time_sum"].astype("int32")
    for col in [
        "gmv",
        "discount",
        "delivery_fee",
        "refund_amount",
        "net_gmv",
        "net_revenue",
        "goods_cost",
        "rider_cost",
        "packaging_cost",
    ]:
        agg_cube[col] = agg_cube[col].astype("float64")
    agg_cube.to_parquet(AGG_DIR / "agg_kpi_cube.parquet", index=False)

    # 2. Store Nights (aggregated by store_id, city, week_start)
    agg_sn = (
        store_nights.groupby(["store_id", "city", "week_start"], as_index=False)
        .agg(night_cost=("night_cost", "sum"))
    )
    agg_sn.to_parquet(AGG_DIR / "agg_store_nights.parquet", index=False)

    # 3. Assigned Experiment Users by City x Experiment Group
    agg_exp_users = (
        exp.groupby(["city", "experiment_group"], as_index=False)["customer_id"]
        .nunique()
        .rename(columns={"customer_id": "assigned_users"})
    )
    agg_exp_users["assigned_users"] = agg_exp_users["assigned_users"].astype("int32")
    agg_exp_users.to_parquet(AGG_DIR / "agg_exp_users.parquet", index=False)

    # 4. Night Customers Since Launch (for exact dynamic Night Repeat % & Converters)
    sl_night = orders[(orders["period"] == "Since Launch") & (orders["day_night"] == "Night")].copy()
    agg_nc = (
        sl_night.groupby(["customer_id", "city", "hour_band", "week_start", "experiment_group"], as_index=False)
        .size()
        .rename(columns={"size": "night_orders"})
    )
    agg_nc["night_orders"] = agg_nc["night_orders"].astype("int16")
    agg_nc.to_parquet(AGG_DIR / "agg_night_customers.parquet", index=False)

    # 5. Stores metadata
    stores.to_parquet(AGG_DIR / "agg_stores.parquet", index=False)

    # 6. DQ Audit JSON
    dq_audit.to_json(AGG_DIR / "agg_audit.json", orient="records", indent=2)

    for p in sorted(AGG_DIR.iterdir()):
        print(f"{p.name}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
