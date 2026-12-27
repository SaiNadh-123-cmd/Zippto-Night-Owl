from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
LAUNCH_DATE = pd.Timestamp("2026-09-28")

HOUR_BAND_ORDER = [
    "00-04 Night",
    "04-06 Early",
    "06-12 Morning",
    "12-18 Afternoon",
    "18-22 Evening",
    "22-24 Late",
]

CITY_CLEAN_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def _hour_band(h: int) -> str:
    if h < 4:
        return "00-04 Night"
    if h < 6:
        return "04-06 Early"
    if h < 12:
        return "06-12 Morning"
    if h < 18:
        return "12-18 Afternoon"
    if h < 22:
        return "18-22 Evening"
    return "22-24 Late"


def format_inr(value: float, compact: bool = False) -> str:
    """Format INR currency cleanly (compact K / M / Cr or exact)."""
    if pd.isna(value):
        return "₹0"
    sign = "-" if value < 0 else ""
    v = abs(float(value))
    if compact:
        if v >= 1e7:
            return f"{sign}₹{v / 1e7:.2f} Cr"
        if v >= 1e6:
            return f"{sign}₹{v / 1e6:.2f}M"
        if v >= 1e3:
            return f"{sign}₹{v / 1e3:.2f}K"
        return f"{sign}₹{v:,.2f}"
    return f"{sign}₹{v:,.2f}"


def format_count(value: float, compact: bool = False) -> str:
    if pd.isna(value):
        return "0"
    v = float(value)
    if compact:
        if abs(v) >= 1e6:
            return f"{v / 1e6:.2f}M"
        if abs(v) >= 1e3:
            return f"{v / 1e3:.2f}K"
    return f"{int(round(v)):,}"


def load_all_data() -> dict[str, pd.DataFrame]:
    """Load and clean all datasets using exact Power BI M-query logic."""
    with open(BASE_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cs = json.load(f)

    gross_margin = float(cs["gross_margin_on_goods"])
    pkg_cost = float(cs["packaging_cost_per_order"])
    night_store_cost_val = float(cs["night_store_cost_per_store_per_night_inr"])

    rider_cost_df = pd.read_csv(BASE_DIR / "cost_rider_by_hour.csv")
    stores_df = pd.read_csv(BASE_DIR / "stores.csv")
    stores_df["night_enabled"] = stores_df["night_enabled"].astype(str).str.lower() == "true"

    customers_df = pd.read_csv(BASE_DIR / "customers.csv")
    exp_df = pd.read_csv(BASE_DIR / "experiment_assignment.csv")
    exp_df = exp_df.merge(customers_df[["customer_id", "city"]], on="customer_id", how="left")

    raw = pd.read_csv(BASE_DIR / "orders.csv", low_memory=False)
    raw_count = len(raw)

    # UTC -> IST (+05:30 for rows ending in Z)
    raw["is_raw_utc"] = raw["created_at"].astype(str).str.endswith("Z")
    dt_str = (
        raw["created_at"]
        .astype(str)
        .str.replace("T", " ", regex=False)
        .str.replace("Z", "", regex=False)
    )
    raw["created_at_ist"] = pd.to_datetime(dt_str, format="%Y-%m-%d %H:%M:%S")
    raw.loc[raw["is_raw_utc"], "created_at_ist"] += pd.Timedelta(hours=5, minutes=30)

    raw["city_clean"] = raw["city"].astype(str).str.strip().str.lower().map(CITY_CLEAN_MAP)
    utc_count = int(raw["is_raw_utc"].sum())
    city_fixed_count = int((raw["city"] != raw["city_clean"]).sum())

    deduped = raw.drop_duplicates(subset=["order_id"], keep="first").copy()
    dup_removed = raw_count - len(deduped)

    non_test = deduped[
        (deduped["is_test"].astype(str).str.lower() != "true")
        & (deduped["customer_id"] != "C_TEST_QA")
    ].copy()
    test_dropped = len(deduped) - len(non_test)

    refunds = non_test[non_test["status"] == "REFUNDED"].copy()
    cancelled_count = int((non_test["status"] == "CANCELLED").sum())
    refunds["parent_id"] = refunds["order_id"].astype(str).str.split("-R").str[0]
    ref_sum = (
        refunds.groupby("parent_id", as_index=False)["gmv"]
        .sum()
        .rename(columns={"gmv": "refund_amount"})
    )
    ref_sum["refund_amount"] = -ref_sum["refund_amount"]

    orders = non_test[non_test["status"] == "DELIVERED"].copy()
    orders = orders.merge(ref_sum, left_on="order_id", right_on="parent_id", how="left")
    orders["refund_amount"] = orders["refund_amount"].fillna(0.0)
    orders["net_gmv"] = orders["gmv"] - orders["refund_amount"]

    orders["hour_ist"] = orders["created_at_ist"].dt.hour
    orders["order_date"] = orders["created_at_ist"].dt.normalize()
    orders["day_night"] = np.where(orders["hour_ist"] < 4, "Night", "Day")
    orders["period"] = np.where(orders["created_at_ist"] >= LAUNCH_DATE, "Since Launch", "Pre-Launch")
    orders["on_time"] = (orders["delivered_minutes"] <= orders["promised_minutes"]).astype(int)

    orders = orders.merge(
        rider_cost_df, left_on="hour_ist", right_on="hour", how="left"
    ).rename(columns={"rider_cost_per_order": "rider_cost"})

    orders["net_revenue"] = gross_margin * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["goods_cost"] = (1.0 - gross_margin) * (orders["gmv"] - orders["discount"])
    orders["packaging_cost"] = pkg_cost
    orders["week_start"] = orders["order_date"] - pd.to_timedelta(
        orders["order_date"].dt.dayofweek, unit="D"
    )
    orders["hour_band"] = orders["hour_ist"].map(_hour_band)

    # Canonical store city & experiment group
    orders = orders.drop(columns=["city", "parent_id", "hour"], errors="ignore")
    orders = orders.merge(stores_df[["store_id", "city", "night_enabled"]], on="store_id", how="left")
    orders = orders.merge(exp_df[["customer_id", "experiment_group"]], on="customer_id", how="left")

    # StoreNights table: every night-enabled store x every date from launch to max order_date
    last_date = orders["order_date"].max()
    nights = pd.date_range(LAUNCH_DATE, last_date, freq="D")
    night_stores = stores_df[stores_df["night_enabled"]][["store_id", "city"]].copy()
    store_nights = (
        night_stores.assign(_k=1)
        .merge(pd.DataFrame({"date": nights, "_k": 1}), on="_k")
        .drop(columns=["_k"])
    )
    store_nights["night_cost"] = night_store_cost_val
    store_nights["week_start"] = store_nights["date"] - pd.to_timedelta(
        store_nights["date"].dt.dayofweek, unit="D"
    )

    dq_audit = pd.DataFrame(
        [
            {"step": 1, "check": "Raw order rows", "rows": raw_count},
            {"step": 2, "check": "UTC rows converted to IST", "rows": utc_count},
            {"step": 3, "check": "City spellings fixed (raw rows)", "rows": city_fixed_count},
            {"step": 4, "check": "Duplicate rows removed", "rows": dup_removed},
            {"step": 5, "check": "Test rows dropped", "rows": test_dropped},
            {"step": 6, "check": "Refund rows netted", "rows": len(refunds)},
            {"step": 7, "check": "Cancelled rows excluded", "rows": cancelled_count},
            {"step": 8, "check": "Clean delivered orders", "rows": len(orders)},
        ]
    )

    return {
        "orders": orders,
        "stores": stores_df,
        "experiment": exp_df,
        "store_nights": store_nights,
        "dq_audit": dq_audit,
        "cost_sheet": cs,
    }


def apply_filters(
    orders: pd.DataFrame,
    store_nights: pd.DataFrame,
    exp_df: pd.DataFrame,
    cities: Iterable[str],
    day_nights: Iterable[str],
    hour_bands: Iterable[str],
    weeks: Iterable[pd.Timestamp],
    exp_groups: Iterable[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Filter orders, store_nights, and experiment_assignment consistently.
    Also returns orders_no_exp (filtered by everything except experiment_group) for Night Store Cost allocation.
    """
    mask_ord = pd.Series(True, index=orders.index)
    mask_sn = pd.Series(True, index=store_nights.index)
    mask_exp = pd.Series(True, index=exp_df.index)

    cities = list(cities)
    day_nights = list(day_nights)
    hour_bands = list(hour_bands)
    weeks = list(weeks)
    exp_groups = list(exp_groups)

    if cities:
        mask_ord &= orders["city"].isin(cities)
        mask_sn &= store_nights["city"].isin(cities)
        mask_exp &= exp_df["city"].isin(cities)

    if day_nights:
        mask_ord &= orders["day_night"].isin(day_nights)

    if hour_bands:
        mask_ord &= orders["hour_band"].isin(hour_bands)

    if weeks:
        mask_ord &= orders["week_start"].isin(weeks)
        mask_sn &= store_nights["week_start"].isin(weeks)

    orders_no_exp = orders.loc[mask_ord]

    if exp_groups:
        mask_ord &= orders["experiment_group"].isin(exp_groups)
        mask_exp &= exp_df["experiment_group"].isin(exp_groups)

    return (
        orders.loc[mask_ord],
        store_nights.loc[mask_sn],
        exp_df.loc[mask_exp],
        orders_no_exp,
    )


def compute_night_store_cost(
    orders_sub: pd.DataFrame,
    store_nights_sub: pd.DataFrame,
    orders_no_exp_sub: pd.DataFrame | None = None,
    group_by_col: str | None = None,
) -> float | pd.Series:
    """Replicate DAX [Night Store Cost] with experiment_group allocation."""
    if orders_sub.empty:
        return 0.0 if group_by_col is None else pd.Series(dtype=float)

    has_night = (orders_sub["day_night"] == "Night").any()
    if not has_night:
        if group_by_col is None:
            return 0.0
        return pd.Series(0.0, index=orders_sub[group_by_col].dropna().unique())

    if group_by_col is None:
        base = float(store_nights_sub["night_cost"].sum())
        if orders_no_exp_sub is not None and len(orders_no_exp_sub) != len(orders_sub):
            n_sub = int((orders_sub["day_night"] == "Night").sum())
            n_all = int((orders_no_exp_sub["day_night"] == "Night").sum())
            share = (n_sub / n_all) if n_all > 0 else 0.0
            return base * share
        return base

    # Grouped calculation
    if group_by_col in ("city", "store_id", "week_start"):
        base_series = store_nights_sub.groupby(group_by_col)["night_cost"].sum()
        if orders_no_exp_sub is not None and len(orders_no_exp_sub) != len(orders_sub):
            n_sub = orders_sub[orders_sub["day_night"] == "Night"].groupby(group_by_col).size()
            n_all = orders_no_exp_sub[orders_no_exp_sub["day_night"] == "Night"].groupby(group_by_col).size()
            share = (n_sub / n_all).fillna(0.0)
            return base_series.reindex(share.index, fill_value=0.0) * share
        return base_series

    if group_by_col == "experiment_group":
        base = float(store_nights_sub["night_cost"].sum())
        night_all = orders_no_exp_sub if orders_no_exp_sub is not None else orders_sub
        n_all = int((night_all["day_night"] == "Night").sum())
        n_grp = orders_sub[orders_sub["day_night"] == "Night"].groupby("experiment_group").size()
        return (n_grp / n_all) * base if n_all > 0 else n_grp * 0.0

    return pd.Series(0.0, index=orders_sub[group_by_col].dropna().unique())


def compute_cm_metrics(
    orders_sub: pd.DataFrame,
    store_nights_sub: pd.DataFrame,
    orders_no_exp_sub: pd.DataFrame | None = None,
) -> dict[str, float]:
    """Compute core KPIs for a given slice."""
    n = len(orders_sub)
    if n == 0:
        return {
            "delivered_orders": 0,
            "gmv": 0.0,
            "refunds": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "on_time_pct": 0.0,
            "refund_rate_pct": 0.0,
            "net_revenue": 0.0,
            "rider_cost": 0.0,
            "packaging_cost": 0.0,
            "night_store_cost": 0.0,
            "contribution_margin": 0.0,
            "cm_per_order": 0.0,
        }

    gmv = float(orders_sub["gmv"].sum())
    refunds = float(orders_sub["refund_amount"].sum())
    net_gmv = gmv - refunds
    net_rev = float(orders_sub["net_revenue"].sum())
    rider_cost = float(orders_sub["rider_cost"].sum())
    pkg_cost = float(orders_sub["packaging_cost"].sum())
    ns_cost = float(compute_night_store_cost(orders_sub, store_nights_sub, orders_no_exp_sub))
    cm = net_rev - rider_cost - pkg_cost - ns_cost

    return {
        "delivered_orders": n,
        "gmv": gmv,
        "refunds": refunds,
        "net_gmv": net_gmv,
        "aov": gmv / n,
        "on_time_pct": float(orders_sub["on_time"].mean()),
        "refund_rate_pct": (refunds / gmv) if gmv > 0 else 0.0,
        "net_revenue": net_rev,
        "rider_cost": rider_cost,
        "packaging_cost": pkg_cost,
        "night_store_cost": ns_cost,
        "contribution_margin": cm,
        "cm_per_order": cm / n,
    }


# ---------------------------------------------------------------------------
# Lightweight Pre-Aggregated Loader & Metrics (for <150 MB Cloud RAM)
# ---------------------------------------------------------------------------
AGG_DIR = BASE_DIR / "data_agg"


def load_agg_data() -> dict[str, pd.DataFrame]:
    """Load pre-aggregated Parquet/JSON files with downcasted dtypes."""
    cube = pd.read_parquet(AGG_DIR / "agg_kpi_cube.parquet")
    for c in ["store_id", "city", "period", "day_night", "hour_band", "experiment_group"]:
        cube[c] = cube[c].astype("category")
    cube["delivered_orders"] = cube["delivered_orders"].astype("int32")
    cube["on_time_sum"] = cube["on_time_sum"].astype("int32")
    for c in [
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
        cube[c] = cube[c].astype("float32")

    sn = pd.read_parquet(AGG_DIR / "agg_store_nights.parquet")
    sn["store_id"] = sn["store_id"].astype("category")
    sn["city"] = sn["city"].astype("category")
    sn["night_cost"] = sn["night_cost"].astype("float32")

    exp_users = pd.read_parquet(AGG_DIR / "agg_exp_users.parquet")
    exp_users["city"] = exp_users["city"].astype("category")
    exp_users["experiment_group"] = exp_users["experiment_group"].astype("category")
    exp_users["assigned_users"] = exp_users["assigned_users"].astype("int32")

    nc = pd.read_parquet(AGG_DIR / "agg_night_customers.parquet")
    for c in ["city", "hour_band", "experiment_group"]:
        nc[c] = nc[c].astype("category")
    nc["night_orders"] = nc["night_orders"].astype("int16")

    stores = pd.read_parquet(AGG_DIR / "agg_stores.parquet")
    stores["store_id"] = stores["store_id"].astype("category")
    stores["city"] = stores["city"].astype("category")

    dq_audit = pd.read_json(AGG_DIR / "agg_audit.json")

    return {
        "cube": cube,
        "store_nights": sn,
        "exp_users": exp_users,
        "night_customers": nc,
        "stores": stores,
        "dq_audit": dq_audit,
    }


def apply_agg_filters(
    cube: pd.DataFrame,
    sn: pd.DataFrame,
    exp_users: pd.DataFrame,
    nc: pd.DataFrame,
    cities: Iterable[str],
    day_nights: Iterable[str],
    hour_bands: Iterable[str],
    weeks: Iterable[pd.Timestamp],
    exp_groups: Iterable[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Filter pre-aggregated tables consistently."""
    m_c = pd.Series(True, index=cube.index)
    m_sn = pd.Series(True, index=sn.index)
    m_eu = pd.Series(True, index=exp_users.index)
    m_nc = pd.Series(True, index=nc.index)

    cities = list(cities)
    day_nights = list(day_nights)
    hour_bands = list(hour_bands)
    weeks = list(weeks)
    exp_groups = list(exp_groups)

    if cities:
        m_c &= cube["city"].isin(cities)
        m_sn &= sn["city"].isin(cities)
        m_eu &= exp_users["city"].isin(cities)
        m_nc &= nc["city"].isin(cities)

    if day_nights:
        m_c &= cube["day_night"].isin(day_nights)
        if "Night" not in day_nights:
            m_nc &= False

    if hour_bands:
        m_c &= cube["hour_band"].isin(hour_bands)
        m_nc &= nc["hour_band"].isin(hour_bands)

    if weeks:
        m_c &= cube["week_start"].isin(weeks)
        m_sn &= sn["week_start"].isin(weeks)
        m_nc &= nc["week_start"].isin(weeks)

    cube_no_exp = cube.loc[m_c]

    if exp_groups:
        m_c &= cube["experiment_group"].isin(exp_groups)
        m_eu &= exp_users["experiment_group"].isin(exp_groups)
        m_nc &= nc["experiment_group"].isin(exp_groups)

    return (
        cube.loc[m_c],
        sn.loc[m_sn],
        exp_users.loc[m_eu],
        nc.loc[m_nc],
        cube_no_exp,
    )


def compute_agg_night_store_cost(
    cube_sub: pd.DataFrame,
    sn_sub: pd.DataFrame,
    cube_no_exp_sub: pd.DataFrame | None = None,
) -> float:
    """Replicate DAX [Night Store Cost] on pre-aggregated cube."""
    if cube_sub.empty or not (cube_sub["day_night"] == "Night").any():
        return 0.0
    base = float(sn_sub["night_cost"].sum())
    if cube_no_exp_sub is not None and len(cube_no_exp_sub) != len(cube_sub):
        n_sub = int(cube_sub.loc[cube_sub["day_night"] == "Night", "delivered_orders"].sum())
        n_all = int(cube_no_exp_sub.loc[cube_no_exp_sub["day_night"] == "Night", "delivered_orders"].sum())
        return base * (n_sub / n_all) if n_all > 0 else 0.0
    return base


def compute_agg_cm_metrics(
    cube_sub: pd.DataFrame,
    sn_sub: pd.DataFrame,
    cube_no_exp_sub: pd.DataFrame | None = None,
) -> dict[str, float]:
    """Compute core KPIs from a filtered slice of agg_kpi_cube."""
    n = int(cube_sub["delivered_orders"].sum()) if not cube_sub.empty else 0
    if n == 0:
        return {
            "delivered_orders": 0,
            "gmv": 0.0,
            "refunds": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "on_time_pct": 0.0,
            "refund_rate_pct": 0.0,
            "net_revenue": 0.0,
            "rider_cost": 0.0,
            "packaging_cost": 0.0,
            "night_store_cost": 0.0,
            "contribution_margin": 0.0,
            "cm_per_order": 0.0,
        }

    gmv = float(cube_sub["gmv"].sum())
    refunds = float(cube_sub["refund_amount"].sum())
    net_gmv = gmv - refunds
    net_rev = float(cube_sub["net_revenue"].sum())
    rider_cost = float(cube_sub["rider_cost"].sum())
    pkg_cost = float(cube_sub["packaging_cost"].sum())
    ns_cost = compute_agg_night_store_cost(cube_sub, sn_sub, cube_no_exp_sub)
    cm = net_rev - rider_cost - pkg_cost - ns_cost

    return {
        "delivered_orders": n,
        "gmv": gmv,
        "refunds": refunds,
        "net_gmv": net_gmv,
        "aov": gmv / n,
        "on_time_pct": float(cube_sub["on_time_sum"].sum()) / n,
        "refund_rate_pct": (refunds / gmv) if gmv > 0 else 0.0,
        "net_revenue": net_rev,
        "rider_cost": rider_cost,
        "packaging_cost": pkg_cost,
        "night_store_cost": ns_cost,
        "contribution_margin": cm,
        "cm_per_order": cm / n,
    }
