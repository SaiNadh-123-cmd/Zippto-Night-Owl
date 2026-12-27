from __future__ import annotations

import gc

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data_pipeline import (
    HOUR_BAND_ORDER,
    LAUNCH_DATE,
    apply_agg_filters,
    compute_agg_cm_metrics,
    compute_agg_night_store_cost,
    format_count,
    format_inr,
    load_agg_data,
)

# ---------------------------------------------------------------------------
# Page Config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Zippto Night Owl | Executive Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom Dark Obsidian Glassmorphic CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: radial-gradient(circle at 12% 8%, rgba(34, 211, 238, 0.08), transparent 35%),
                radial-gradient(circle at 88% 15%, rgba(168, 85, 247, 0.08), transparent 38%),
                #0B0F19;
    color: #E2E8F0;
}

section[data-testid="stSidebar"] {
    background: rgba(15, 20, 34, 0.92);
    backdrop-filter: blur(14px);
    border-right: 1px solid rgba(51, 65, 85, 0.65);
}

.hero-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 1rem 1.35rem;
    margin-bottom: 1.1rem;
    background: linear-gradient(135deg, rgba(20, 24, 39, 0.88), rgba(15, 23, 42, 0.78));
    border: 1px solid rgba(51, 65, 85, 0.8);
    border-radius: 14px;
    backdrop-filter: blur(12px);
    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
}
.hero-title {
    font-size: 1.45rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    background: linear-gradient(90deg, #E2E8F0 0%, #22D3EE 65%, #A855F7 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
}
.hero-subtitle {
    font-size: 0.82rem;
    color: #94A3B8;
    margin-top: 0.2rem;
}
.hero-badge {
    font-size: 0.75rem;
    font-weight: 600;
    color: #22D3EE;
    background: rgba(34, 211, 238, 0.1);
    border: 1px solid rgba(34, 211, 238, 0.35);
    padding: 0.35rem 0.75rem;
    border-radius: 999px;
}

.kpi-card {
    background: rgba(20, 24, 39, 0.78);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(51, 65, 85, 0.75);
    border-radius: 12px;
    padding: 0.9rem 1rem;
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.28);
    min-height: 98px;
}
.kpi-card:hover {
    transform: translateY(-2px);
    border-color: rgba(34, 211, 238, 0.55);
    box-shadow: 0 8px 26px rgba(34, 211, 238, 0.12);
}
.kpi-label {
    font-size: 0.73rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94A3B8;
    margin-bottom: 0.35rem;
}
.kpi-value {
    font-size: 1.48rem;
    font-weight: 800;
    color: #F8FAFC;
    line-height: 1.15;
}
.kpi-value.pos { color: #10B981; }
.kpi-value.neg { color: #FF5C6C; }
.kpi-value.cyan { color: #22D3EE; }
.kpi-sub {
    font-size: 0.72rem;
    color: #64748B;
    margin-top: 0.25rem;
}

.cfo-callout {
    background: linear-gradient(90deg, rgba(255, 92, 108, 0.14) 0%, rgba(20, 24, 39, 0.88) 55%, rgba(168, 85, 247, 0.12) 100%);
    border: 1px solid rgba(255, 92, 108, 0.45);
    border-left: 4px solid #FF5C6C;
    border-radius: 12px;
    padding: 0.95rem 1.2rem;
    margin: 0.85rem 0 1.15rem 0;
    backdrop-filter: blur(10px);
}
.cfo-callout-title {
    font-size: 0.82rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #FF5C6C;
    margin-bottom: 0.25rem;
}
.cfo-callout-body {
    font-size: 0.94rem;
    color: #E2E8F0;
    line-height: 1.45;
}

.section-title {
    font-size: 0.98rem;
    font-weight: 700;
    color: #E2E8F0;
    margin: 0.4rem 0 0.5rem 0;
    letter-spacing: -0.01em;
}

div[data-testid="stPlotlyChart"] {
    background: rgba(20, 24, 39, 0.65);
    border: 1px solid rgba(51, 65, 85, 0.7);
    border-radius: 12px;
    padding: 0.55rem 0.55rem 0.25rem 0.55rem;
}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Memory-Safe Cached Data Loading (<150 MB RAM)
# ---------------------------------------------------------------------------
@st.cache_data(max_entries=1, ttl=None, show_spinner="Loading Zippto Night Owl analytics...")
def get_data() -> dict[str, pd.DataFrame]:
    return load_agg_data()


data = get_data()
cube_all = data["cube"]
stores_all = data["stores"]
exp_users_all = data["exp_users"]
sn_all = data["store_nights"]
nc_all = data["night_customers"]
dq_audit_df = data["dq_audit"]

COLORS = {
    "cyan": "#22D3EE",
    "purple": "#A855F7",
    "amber": "#F59E0B",
    "green": "#10B981",
    "red": "#FF5C6C",
    "blue": "#60A5FA",
    "slate": "#94A3B8",
    "grid": "rgba(51, 65, 85, 0.45)",
}


def render_kpi(label: str, value: str, sub: str = "", tone: str = "") -> str:
    cls = f"kpi-value {tone}".strip()
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    return (
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="{cls}">{value}</div>'
        f"{sub_html}"
        f"</div>"
    )


def apply_plotly_theme(fig: go.Figure, title: str = "", height: int = 340) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#E2E8F0", family="Inter")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#CBD5E1", family="Inter", size=12),
        height=height,
        margin=dict(l=16, r=16, t=44 if title else 20, b=16),
        xaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
        yaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
        legend=dict(
            bgcolor="rgba(15, 23, 42, 0.65)",
            bordercolor="rgba(51, 65, 85, 0.6)",
            borderwidth=1,
        ),
        hoverlabel=dict(bgcolor="#141827", bordercolor="#22D3EE", font_color="#F8FAFC"),
    )
    return fig


# ---------------------------------------------------------------------------
# Sidebar: Navigation & Global Filters
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🦉 Zippto Night Owl")
    st.caption("00:00–04:00 IST Expansion Analytics")

    page = st.radio(
        "Navigation",
        [
            "Executive Overview",
            "Unit Economics",
            "Experiment Readout",
            "12 Questions & Audit",
            "Store Detail",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("#### Global Filters")

    city_opts = sorted(stores_all["city"].dropna().unique().tolist())
    dn_opts = ["Day", "Night"]
    hb_opts = [b for b in HOUR_BAND_ORDER if b in cube_all["hour_band"].cat.categories]
    week_opts = sorted(cube_all["week_start"].dropna().unique().tolist())
    week_labels = {w: pd.Timestamp(w).strftime("%d %b %Y") for w in week_opts}
    exp_opts = sorted(exp_users_all["experiment_group"].dropna().unique().tolist())

    if st.button("↺ Reset Filters", width="stretch"):
        for k in ["f_city", "f_dn", "f_hb", "f_week", "f_exp"]:
            if k in st.session_state:
                st.session_state[k] = []
        st.rerun()

    sel_cities = st.multiselect("City", options=city_opts, key="f_city", placeholder="All cities")
    sel_dn = st.multiselect("Day / Night", options=dn_opts, key="f_dn", placeholder="All (Day & Night)")
    sel_hb = st.multiselect("Hour Band", options=hb_opts, key="f_hb", placeholder="All hour bands")
    sel_weeks = st.multiselect(
        "Week Starting",
        options=week_opts,
        format_func=lambda w: week_labels[w],
        key="f_week",
        placeholder="All weeks",
    )
    sel_exp = st.multiselect(
        "Experiment Group", options=exp_opts, key="f_exp", placeholder="All groups"
    )

    st.divider()
    st.caption("Launch Date: **28 Sep 2026** | Currency: **₹ (INR)**")

# Apply filters globally on lightweight aggregates
cube_f, sn_f, exp_users_f, nc_f, cube_no_exp_f = apply_agg_filters(
    cube_all,
    sn_all,
    exp_users_all,
    nc_all,
    sel_cities,
    sel_dn,
    sel_hb,
    sel_weeks,
    sel_exp,
)

active_filter_count = sum(bool(x) for x in [sel_cities, sel_dn, sel_hb, sel_weeks, sel_exp])
filter_badge = f"{active_filter_count} Active Filter(s)" if active_filter_count else "Full Baseline View"

st.markdown(
    f"""
<div class="hero-header">
  <div>
    <div class="hero-title">Zippto Night Owl — {page}</div>
    <div class="hero-subtitle">Quick-Commerce Late-Night (00:00–04:00 IST) Expansion &amp; Experiment Readout</div>
  </div>
  <div class="hero-badge">{filter_badge}</div>
</div>
""",
    unsafe_allow_html=True,
)

if cube_f.empty or int(cube_f["delivered_orders"].sum()) == 0:
    st.warning("No delivered orders match the selected filter combination. Click **Reset Filters** in the sidebar.")
    st.stop()

# Common Since-Launch slices
sl_f = cube_f[cube_f["period"] == "Since Launch"]
sl_no_exp_f = cube_no_exp_f[cube_no_exp_f["period"] == "Since Launch"]
sl_night = sl_f[sl_f["day_night"] == "Night"]
sl_night_no_exp = sl_no_exp_f[sl_no_exp_f["day_night"] == "Night"]
sl_day = sl_f[sl_f["day_night"] == "Day"]

# ===========================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ===========================================================================
if page == "Executive Overview":
    m_all = compute_agg_cm_metrics(cube_f, sn_f, cube_no_exp_f)
    m_night = compute_agg_cm_metrics(sl_night, sn_f, sl_night_no_exp)
    m_day = compute_agg_cm_metrics(sl_day, sn_f.iloc[0:0], None)

    sl_orders_n = int(sl_f["delivered_orders"].sum())
    sl_night_orders_n = int(sl_night["delivered_orders"].sum())
    night_share = (sl_night_orders_n / sl_orders_n) if sl_orders_n > 0 else 0.0

    if not nc_f.empty:
        cust_counts = nc_f.groupby("customer_id", observed=True)["night_orders"].sum()
        night_repeat = float((cust_counts >= 2).sum() / len(cust_counts)) if len(cust_counts) > 0 else 0.0
    else:
        night_repeat = 0.0

    cols = st.columns(7)
    kpis = [
        ("Delivered Orders", format_count(m_all["delivered_orders"], compact=True), f"{m_all['delivered_orders']:,} total", "cyan"),
        ("Net GMV (₹)", format_inr(m_all["net_gmv"], compact=True), f"AOV {format_inr(m_all['aov'])}", ""),
        ("Night Share", f"{night_share:.2%}", "Since launch", "cyan"),
        (
            "Night CM / Order",
            format_inr(m_night["cm_per_order"]),
            f"{sl_night_orders_n:,} night orders",
            "neg" if m_night["cm_per_order"] < 0 else "pos",
        ),
        (
            "Day CM / Order",
            format_inr(m_day["cm_per_order"]),
            f"{int(sl_day['delivered_orders'].sum()):,} day orders",
            "pos" if m_day["cm_per_order"] >= 0 else "neg",
        ),
        ("On Time %", f"{m_all['on_time_pct']:.2%}", "≤ promised mins", ""),
        ("Night Repeat %", f"{night_repeat:.2%}", "2+ night orders", "pos"),
    ]
    for col, (lbl, val, sub, tone) in zip(cols, kpis):
        col.markdown(render_kpi(lbl, val, sub, tone), unsafe_allow_html=True)

    st.markdown(
        f"""
<div class="cfo-callout">
  <div class="cfo-callout-title">Executive Verdict — CFO Decision: MODIFY</div>
  <div class="cfo-callout-body">
    End free night delivery and fix <b>Hyderabad</b> and <b>Gurugram</b> before any expansion.
    In the current selection, Night CM/order is <b>{format_inr(m_night['cm_per_order'])}</b> since launch
    versus Day CM/order of <b>{format_inr(m_day['cm_per_order'])}</b>.
  </div>
</div>
""",
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns([1.15, 1.15, 1.0])

    city_sl_gmv = (
        sl_f.groupby("city", observed=True, as_index=False)["net_gmv"]
        .sum()
        .sort_values("net_gmv", ascending=True)
    )

    city_night_rows = []
    for city_name in sorted(cube_f["city"].dropna().unique()):
        c_ord = sl_night[sl_night["city"] == city_name]
        c_ord_no_exp = sl_night_no_exp[sl_night_no_exp["city"] == city_name]
        c_sn = sn_f[sn_f["city"] == city_name]
        cm_m = compute_agg_cm_metrics(c_ord, c_sn, c_ord_no_exp)
        gmv_sl = float(sl_f.loc[sl_f["city"] == city_name, "net_gmv"].sum())
        city_night_rows.append(
            {
                "City": city_name,
                "Net GMV Since Launch": gmv_sl,
                "Night Orders": cm_m["delivered_orders"],
                "CM per Order (Night)": cm_m["cm_per_order"],
            }
        )
    city_df = pd.DataFrame(city_night_rows)

    with c1:
        fig_gmv = px.bar(
            city_sl_gmv,
            x="net_gmv",
            y="city",
            orientation="h",
            text=city_sl_gmv["net_gmv"].map(lambda v: format_inr(v, compact=True)),
            color_discrete_sequence=[COLORS["cyan"]],
        )
        fig_gmv.update_traces(textposition="outside", cliponaxis=False)
        fig_gmv.update_layout(xaxis_title="Net GMV (₹)", yaxis_title="")
        st.plotly_chart(
            apply_plotly_theme(fig_gmv, "Net GMV by city since launch", height=330),
            width="stretch",
        )

    with c2:
        city_cm_plot = city_df.sort_values("CM per Order (Night)", ascending=True)
        worst_val = city_cm_plot["CM per Order (Night)"].min() if not city_cm_plot.empty else 0
        bar_colors = [
            COLORS["red"] if (v < 0 or v == worst_val) else COLORS["purple"]
            for v in city_cm_plot["CM per Order (Night)"]
        ]
        fig_cm = go.Figure(
            go.Bar(
                x=city_cm_plot["CM per Order (Night)"],
                y=city_cm_plot["City"],
                orientation="h",
                marker_color=bar_colors,
                text=city_cm_plot["CM per Order (Night)"].map(lambda v: format_inr(v)),
                textposition="outside",
                cliponaxis=False,
            )
        )
        fig_cm.add_vline(x=0, line_dash="dash", line_color="#64748B")
        fig_cm.update_layout(xaxis_title="Night CM / Order (₹)", yaxis_title="")
        st.plotly_chart(
            apply_plotly_theme(fig_cm, "Night CM per order (red = negative / worst)", height=330),
            width="stretch",
        )

    with c3:
        st.markdown('<div class="section-title">City Ranking (Since Launch)</div>', unsafe_allow_html=True)
        rank_df = city_df.sort_values("Net GMV Since Launch", ascending=False).copy()
        total_row = pd.DataFrame(
            [
                {
                    "City": "Total",
                    "Net GMV Since Launch": rank_df["Net GMV Since Launch"].sum(),
                    "Night Orders": rank_df["Night Orders"].sum(),
                    "CM per Order (Night)": m_night["cm_per_order"],
                }
            ]
        )
        rank_display = pd.concat([rank_df, total_row], ignore_index=True)
        st.dataframe(
            rank_display[["City", "Net GMV Since Launch", "CM per Order (Night)"]],
            width="stretch",
            hide_index=True,
            height=290,
            column_config={
                "Net GMV Since Launch": st.column_config.NumberColumn(format="₹%,.0f"),
                "CM per Order (Night)": st.column_config.NumberColumn(format="₹%.2f"),
            },
        )

    w1, w2 = st.columns(2)
    weekly_rows = []
    for wk, grp in cube_f.groupby("week_start", observed=True):
        wk_sn = sn_f[sn_f["week_start"] == wk]
        wk_no_exp = cube_no_exp_f[cube_no_exp_f["week_start"] == wk]
        m_w = compute_agg_cm_metrics(grp, wk_sn, wk_no_exp)
        weekly_rows.append(
            {
                "week_start": wk,
                "Delivered Orders": m_w["delivered_orders"],
                "CM per Order": m_w["cm_per_order"],
            }
        )
    weekly_df = pd.DataFrame(weekly_rows).sort_values("week_start")

    with w1:
        fig_wo = px.area(
            weekly_df,
            x="week_start",
            y="Delivered Orders",
            markers=True,
            color_discrete_sequence=[COLORS["cyan"]],
        )
        fig_wo.update_traces(fillcolor="rgba(34, 211, 238, 0.14)")
        fig_wo.add_vline(
            x=LAUNCH_DATE.timestamp() * 1000,
            line_dash="dash",
            line_color=COLORS["amber"],
            annotation_text="Launch: 28 Sep",
            annotation_position="top right",
            annotation_font_color=COLORS["amber"],
        )
        fig_wo.update_layout(xaxis_title="Week", yaxis_title="Delivered Orders")
        st.plotly_chart(
            apply_plotly_theme(fig_wo, "Weekly orders (launch: 28 Sep)", height=340),
            width="stretch",
        )

    with w2:
        fig_wcm = px.line(
            weekly_df,
            x="week_start",
            y="CM per Order",
            markers=True,
            color_discrete_sequence=[COLORS["purple"]],
        )
        fig_wcm.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_wcm.add_vline(
            x=LAUNCH_DATE.timestamp() * 1000,
            line_dash="dash",
            line_color=COLORS["amber"],
            annotation_text="Launch: 28 Sep",
            annotation_position="top right",
            annotation_font_color=COLORS["amber"],
        )
        fig_wcm.update_layout(xaxis_title="Week", yaxis_title="CM / Order (₹)")
        st.plotly_chart(
            apply_plotly_theme(fig_wcm, "Weekly CM per order", height=340),
            width="stretch",
        )

# ===========================================================================
# PAGE 2: UNIT ECONOMICS
# ===========================================================================
elif page == "Unit Economics":
    ue_mode = st.radio(
        "Waterfall Scope (Since Launch)",
        ["Night (00:00–04:00)", "Day (04:00–24:00)", "All Filtered"],
        horizontal=True,
    )

    if ue_mode.startswith("Night"):
        wf_ord, wf_no_exp, wf_sn = sl_night, sl_night_no_exp, sn_f
    elif ue_mode.startswith("Day"):
        wf_ord, wf_no_exp, wf_sn = sl_day, None, sn_f.iloc[0:0]
    else:
        wf_ord, wf_no_exp, wf_sn = sl_f, sl_no_exp_f, sn_f

    n_wf = int(wf_ord["delivered_orders"].sum()) if not wf_ord.empty else 0
    if n_wf == 0:
        st.info("No orders in the selected scope for Unit Economics.")
    else:
        aov_v = float(wf_ord["gmv"].sum()) / n_wf
        disc_v = -float(wf_ord["discount"].sum()) / n_wf
        goods_v = -float(wf_ord["goods_cost"].sum()) / n_wf
        del_fee_v = float(wf_ord["delivery_fee"].sum()) / n_wf
        rider_v = -float(wf_ord["rider_cost"].sum()) / n_wf
        pkg_v = -float(wf_ord["packaging_cost"].sum()) / n_wf
        ns_total = compute_agg_night_store_cost(wf_ord, wf_sn, wf_no_exp)
        ns_v = -ns_total / n_wf
        cm_v = aov_v + disc_v + goods_v + del_fee_v + rider_v + pkg_v + ns_v

        uc1, uc2, uc3, uc4, uc5 = st.columns(5)
        uc1.markdown(render_kpi("AOV", format_inr(aov_v), f"{n_wf:,} orders"), unsafe_allow_html=True)
        uc2.markdown(render_kpi("Net Revenue / Order", format_inr(aov_v + disc_v + goods_v + del_fee_v), "22% margin + del fee", "cyan"), unsafe_allow_html=True)
        uc3.markdown(render_kpi("Rider Cost / Order", format_inr(abs(rider_v)), "Hourly rate card"), unsafe_allow_html=True)
        uc4.markdown(render_kpi("Night Store / Order", format_inr(abs(ns_v)), "₹2,300/store/night"), unsafe_allow_html=True)
        uc5.markdown(
            render_kpi("Contribution Margin", format_inr(cm_v), "Per order", "pos" if cm_v >= 0 else "neg"),
            unsafe_allow_html=True,
        )

        steps = ["GMV", "Discounts", "Goods cost", "Delivery fee", "Rider cost", "Packaging", "Night store", "CM / Order"]
        vals = [aov_v, disc_v, goods_v, del_fee_v, rider_v, pkg_v, ns_v, cm_v]
        measures = ["relative", "relative", "relative", "relative", "relative", "relative", "relative", "total"]

        fig_wf = go.Figure(
            go.Waterfall(
                name="Unit Economics",
                orientation="v",
                measure=measures,
                x=steps,
                y=vals,
                text=[format_inr(v) for v in vals],
                textposition="outside",
                connector={"line": {"color": "rgba(148, 163, 184, 0.4)"}},
                increasing={"marker": {"color": COLORS["green"]}},
                decreasing={"marker": {"color": COLORS["red"]}},
                totals={"marker": {"color": COLORS["cyan"] if cm_v >= 0 else COLORS["red"]}},
            )
        )
        fig_wf.update_layout(yaxis_title="₹ per Order")
        st.plotly_chart(
            apply_plotly_theme(fig_wf, f"Per-order waterfall since launch — {ue_mode}", height=400),
            width="stretch",
        )

    st.markdown('<div class="section-title">CM per Order: City × Hour Band</div>', unsafe_allow_html=True)
    pivot_rows = []
    for city_name in sorted(cube_f["city"].dropna().unique()):
        for hb in HOUR_BAND_ORDER:
            sub = cube_f[(cube_f["city"] == city_name) & (cube_f["hour_band"] == hb)]
            if sub.empty or int(sub["delivered_orders"].sum()) == 0:
                continue
            sub_no_exp = cube_no_exp_f[(cube_no_exp_f["city"] == city_name) & (cube_no_exp_f["hour_band"] == hb)]
            c_sn = sn_f[sn_f["city"] == city_name]
            m = compute_agg_cm_metrics(sub, c_sn, sub_no_exp)
            pivot_rows.append({"City": city_name, "Hour Band": hb, "CM per Order": m["cm_per_order"]})

    if pivot_rows:
        piv_df = pd.DataFrame(pivot_rows).pivot(index="City", columns="Hour Band", values="CM per Order")
        piv_df = piv_df[[c for c in HOUR_BAND_ORDER if c in piv_df.columns]]
        fig_hm = px.imshow(
            piv_df,
            text_auto=".2f",
            color_continuous_scale=[[0.0, "#7F1D2D"], [0.45, "#FF5C6C"], [0.55, "#1E293B"], [1.0, "#10B981"]],
            color_continuous_midpoint=0,
            aspect="auto",
        )
        fig_hm.update_layout(xaxis_title="Hour Band (IST)", yaxis_title="")
        st.plotly_chart(
            apply_plotly_theme(fig_hm, "CM per Order Heatmap (₹): City × Hour Band", height=320),
            width="stretch",
        )

# ===========================================================================
# PAGE 3: EXPERIMENT READOUT
# ===========================================================================
elif page == "Experiment Readout":
    def _exp_stats(grp_name: str) -> dict[str, float]:
        assigned = int(exp_users_f.loc[exp_users_f["experiment_group"] == grp_name, "assigned_users"].sum())
        sub = sl_night[sl_night["experiment_group"] == grp_name]
        m = compute_agg_cm_metrics(sub, sn_f, sl_night_no_exp)
        converters = int(nc_f.loc[nc_f["experiment_group"] == grp_name, "customer_id"].nunique())
        n_ord = m["delivered_orders"]
        return {
            "group": grp_name,
            "assigned_users": assigned,
            "converters": converters,
            "conversion_pct": (converters / assigned) if assigned > 0 else 0.0,
            "frequency": (n_ord / converters) if converters > 0 else 0.0,
            "orders_per_user": (n_ord / assigned) if assigned > 0 else 0.0,
            "aov_night": m["aov"],
            "cm_per_order_night": m["cm_per_order"],
            "cm_per_user_night": (m["contribution_margin"] / assigned) if assigned > 0 else 0.0,
        }

    free_s = _exp_stats("free_delivery")
    ctrl_s = _exp_stats("control")
    lift = (
        (free_s["orders_per_user"] / ctrl_s["orders_per_user"] - 1.0)
        if ctrl_s["orders_per_user"] > 0
        else 0.0
    )

    ec = st.columns(5)
    ec[0].markdown(render_kpi("Orders / User: Free", f"{free_s['orders_per_user']:.4f}", f"{free_s['assigned_users']:,} users", "cyan"), unsafe_allow_html=True)
    ec[1].markdown(render_kpi("Orders / User: Control", f"{ctrl_s['orders_per_user']:.4f}", f"{ctrl_s['assigned_users']:,} users"), unsafe_allow_html=True)
    ec[2].markdown(render_kpi("Lift %", f"{lift:.2%}", "Free vs Control", "pos" if lift > 0 else "neg"), unsafe_allow_html=True)
    ec[3].markdown(
        render_kpi("CM / Order: Free (₹)", format_inr(free_s["cm_per_order_night"]), "Night since launch", "neg" if free_s["cm_per_order_night"] < 0 else "pos"),
        unsafe_allow_html=True,
    )
    ec[4].markdown(
        render_kpi("CM / Order: Control (₹)", format_inr(ctrl_s["cm_per_order_night"]), "Night since launch", "neg" if ctrl_s["cm_per_order_night"] < 0 else "pos"),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-title">Side-by-Side Experiment Table</div>', unsafe_allow_html=True)
    comp_df = pd.DataFrame([ctrl_s, free_s])
    comp_df.columns = [
        "Experiment Group",
        "Assigned Users",
        "Night Converters",
        "Conversion %",
        "Frequency",
        "Night Orders / User",
        "AOV (Night)",
        "CM / Order (Night)",
        "Night CM / User",
    ]
    st.dataframe(
        comp_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Assigned Users": st.column_config.NumberColumn(format="%d"),
            "Night Converters": st.column_config.NumberColumn(format="%d"),
            "Conversion %": st.column_config.NumberColumn(format="%.2f%%"),
            "Frequency": st.column_config.NumberColumn(format="%.2f"),
            "Night Orders / User": st.column_config.NumberColumn(format="%.4f"),
            "AOV (Night)": st.column_config.NumberColumn(format="₹%.2f"),
            "CM / Order (Night)": st.column_config.NumberColumn(format="₹%.2f"),
            "Night CM / User": st.column_config.NumberColumn(format="₹%.2f"),
        },
    )

    el1, el2 = st.columns(2)
    with el1:
        free_u = free_s["assigned_users"]
        ctrl_u = ctrl_s["assigned_users"]
        w_lift_rows = []
        for wk, grp in sl_night.groupby("week_start", observed=True):
            f_ord = int(grp.loc[grp["experiment_group"] == "free_delivery", "delivered_orders"].sum())
            c_ord = int(grp.loc[grp["experiment_group"] == "control", "delivered_orders"].sum())
            f_opu = f_ord / free_u if free_u > 0 else 0
            c_opu = c_ord / ctrl_u if ctrl_u > 0 else 0
            w_lift = (f_opu / c_opu - 1.0) if c_opu > 0 else 0.0
            w_lift_rows.append({"week_start": wk, "Lift %": w_lift * 100})
        if w_lift_rows:
            w_lift_df = pd.DataFrame(w_lift_rows).sort_values("week_start")
            fig_lift = px.line(
                w_lift_df, x="week_start", y="Lift %", markers=True, color_discrete_sequence=[COLORS["cyan"]]
            )
            fig_lift.add_hline(y=0, line_dash="dash", line_color="#64748B")
            fig_lift.update_layout(xaxis_title="Week", yaxis_title="Lift (%)")
            st.plotly_chart(
                apply_plotly_theme(fig_lift, "Weekly lift % (novelty check)", height=330),
                width="stretch",
            )

    with el2:
        bal_df = (
            exp_users_f.groupby(["city", "experiment_group"], observed=True, as_index=False)["assigned_users"]
            .sum()
            .rename(columns={"assigned_users": "Assigned Users"})
        )
        fig_bal = px.bar(
            bal_df,
            x="city",
            y="Assigned Users",
            color="experiment_group",
            barmode="group",
            color_discrete_map={"control": COLORS["purple"], "free_delivery": COLORS["cyan"]},
        )
        fig_bal.update_layout(xaxis_title="City", yaxis_title="Assigned Users")
        st.plotly_chart(
            apply_plotly_theme(fig_bal, "Randomisation balance by city", height=330),
            width="stretch",
        )

# ===========================================================================
# PAGE 4: 12 QUESTIONS & AUDIT
# ===========================================================================
elif page == "12 Questions & Audit":
    m_all = compute_agg_cm_metrics(cube_f, sn_f, cube_no_exp_f)
    m_night = compute_agg_cm_metrics(sl_night, sn_f, sl_night_no_exp)
    m_day = compute_agg_cm_metrics(sl_day, sn_f.iloc[0:0], None)

    sl_orders_n = int(sl_f["delivered_orders"].sum())
    sl_night_orders_n = int(sl_night["delivered_orders"].sum())
    night_share = (sl_night_orders_n / sl_orders_n) if sl_orders_n > 0 else 0.0

    if not nc_f.empty:
        cust_counts = nc_f.groupby("customer_id", observed=True)["night_orders"].sum()
        night_repeat = float((cust_counts >= 2).sum() / len(cust_counts)) if len(cust_counts) > 0 else 0.0
    else:
        night_repeat = 0.0

    city_gmv_str = " > ".join(
        f"{r['city']} {r['net_gmv']:,.0f}"
        for _, r in sl_f.groupby("city", observed=True, as_index=False)["net_gmv"]
        .sum()
        .sort_values("net_gmv", ascending=False)
        .iterrows()
    )

    worst_city_str = "N/A"
    if not sl_night.empty:
        c_cms = []
        for cn in sl_night["city"].dropna().unique():
            cm_v = compute_agg_cm_metrics(
                sl_night[sl_night["city"] == cn],
                sn_f[sn_f["city"] == cn],
                sl_night_no_exp[sl_night_no_exp["city"] == cn],
            )["cm_per_order"]
            c_cms.append((cn, cm_v))
        worst_c = min(c_cms, key=lambda x: x[1])
        worst_city_str = f"{worst_c[0]} ({format_inr(worst_c[1])})"

    free_u = int(exp_users_f.loc[exp_users_f["experiment_group"] == "free_delivery", "assigned_users"].sum())
    ctrl_u = int(exp_users_f.loc[exp_users_f["experiment_group"] == "control", "assigned_users"].sum())
    f_opu = int(sl_night.loc[sl_night["experiment_group"] == "free_delivery", "delivered_orders"].sum()) / free_u if free_u > 0 else 0
    c_opu = int(sl_night.loc[sl_night["experiment_group"] == "control", "delivered_orders"].sum()) / ctrl_u if ctrl_u > 0 else 0
    lift_v = (f_opu / c_opu - 1.0) if c_opu > 0 else 0.0

    dup_removed = int(dq_audit_df.loc[dq_audit_df["step"] == 4, "rows"].iloc[0])
    utc_rows = int(dq_audit_df.loc[dq_audit_df["step"] == 2, "rows"].iloc[0])

    q_rows = [
        (1, "Delivered orders after cleaning", f"{m_all['delivered_orders']:,}"),
        (2, "Net GMV by city since launch (ranked)", city_gmv_str),
        (3, "Night share of orders since launch", f"{night_share:.2%}"),
        (4, "AOV night vs day", f"Night {format_inr(m_night['aov'])} | Day {format_inr(m_day['aov'])}"),
        (5, "On-time % night vs day", f"Night {m_night['on_time_pct']:.2%} | Day {m_day['on_time_pct']:.2%}"),
        (6, "Contribution margin per order night vs day", f"Night {format_inr(m_night['cm_per_order'])} | Day {format_inr(m_day['cm_per_order'])}"),
        (7, "Most negative city per night order", worst_city_str),
        (8, "Night repeat rate", f"{night_repeat:.2%}"),
        (9, "Refund rate night vs day", f"Night {m_night['refund_rate_pct']:.2%} | Day {m_day['refund_rate_pct']:.2%}"),
        (10, "Duplicate rows removed", f"{dup_removed:,}"),
        (11, "Raw UTC rows", f"{utc_rows:,}"),
        (12, "Night orders per assigned user: free vs control, lift", f"Free {f_opu:.4f} | Control {c_opu:.4f} | Lift {lift_v:.2%}"),
    ]
    q_df = pd.DataFrame(q_rows, columns=["Q#", "Business Question", "Answer"])

    qa1, qa2 = st.columns([1.45, 1.0])
    with qa1:
        st.markdown('<div class="section-title">The 12 Business Questions</div>', unsafe_allow_html=True)
        st.dataframe(q_df, width="stretch", hide_index=True, height=460)

    with qa2:
        st.markdown('<div class="section-title">Data Quality Audit</div>', unsafe_allow_html=True)
        dq_c1, dq_c2 = st.columns(2)
        dq_c1.markdown(render_kpi("Duplicate Rows Removed", f"{dup_removed:,}", "Step 4 dedup", "amber"), unsafe_allow_html=True)
        dq_c2.markdown(render_kpi("Raw UTC Timestamp Rows", f"{utc_rows:,}", "Converted +05:30 IST", "cyan"), unsafe_allow_html=True)
        st.write("")
        st.dataframe(
            dq_audit_df,
            width="stretch",
            hide_index=True,
            height=330,
            column_config={"rows": st.column_config.NumberColumn("Rows", format="%d")},
        )

# ===========================================================================
# PAGE 5: STORE DETAIL
# ===========================================================================
elif page == "Store Detail":
    store_rows = []
    for _, st_row in stores_all.iterrows():
        sid = st_row["store_id"]
        s_ord = cube_f[cube_f["store_id"] == sid]
        if s_ord.empty or int(s_ord["delivered_orders"].sum()) == 0:
            continue
        s_sl_n = sl_night[sl_night["store_id"] == sid]
        s_sl_n_no_exp = sl_night_no_exp[sl_night_no_exp["store_id"] == sid]
        s_sl_d = sl_day[sl_day["store_id"] == sid]
        s_sn = sn_f[sn_f["store_id"] == sid]

        m_s = compute_agg_cm_metrics(s_ord, s_sn, cube_no_exp_f[cube_no_exp_f["store_id"] == sid])
        m_sn = compute_agg_cm_metrics(s_sl_n, s_sn, s_sl_n_no_exp)
        m_sd = compute_agg_cm_metrics(s_sl_d, s_sn.iloc[0:0], None)

        store_rows.append(
            {
                "City": st_row["city"],
                "Store ID": sid,
                "Night Enabled": bool(st_row["night_enabled"]),
                "Delivered Orders": m_s["delivered_orders"],
                "Net GMV": m_s["net_gmv"],
                "CM per Order (Night)": m_sn["cm_per_order"] if m_sn["delivered_orders"] > 0 else np.nan,
                "CM per Order (Day)": m_sd["cm_per_order"] if m_sd["delivered_orders"] > 0 else np.nan,
                "On-Time %": m_s["on_time_pct"],
            }
        )

    store_df = pd.DataFrame(store_rows)
    search_q = st.text_input("Search Store ID or City", placeholder="e.g. SHYD00 or Bengaluru")
    if search_q:
        q_low = search_q.strip().lower()
        store_df = store_df[
            store_df["Store ID"].str.lower().str.contains(q_low)
            | store_df["City"].str.lower().str.contains(q_low)
        ]

    st.dataframe(
        store_df.sort_values(["City", "Net GMV"], ascending=[True, False]),
        width="stretch",
        hide_index=True,
        height=380,
        column_config={
            "Delivered Orders": st.column_config.NumberColumn(format="%d"),
            "Net GMV": st.column_config.NumberColumn(format="₹%,.0f"),
            "CM per Order (Night)": st.column_config.NumberColumn(format="₹%.2f"),
            "CM per Order (Day)": st.column_config.NumberColumn(format="₹%.2f"),
            "On-Time %": st.column_config.ProgressColumn(format="%.1f%%", min_value=0.0, max_value=1.0),
        },
    )

    if not store_df.empty:
        sel_store = st.selectbox("Inspect Store Weekly Trend", options=store_df["Store ID"].tolist())
        st_ord = cube_f[cube_f["store_id"] == sel_store]
        st_sn = sn_f[sn_f["store_id"] == sel_store]
        st_no_exp = cube_no_exp_f[cube_no_exp_f["store_id"] == sel_store]

        w_st_rows = []
        for wk, grp in st_ord.groupby("week_start", observed=True):
            m_w = compute_agg_cm_metrics(grp, st_sn[st_sn["week_start"] == wk], st_no_exp[st_no_exp["week_start"] == wk])
            w_st_rows.append(
                {
                    "week_start": wk,
                    "Delivered Orders": m_w["delivered_orders"],
                    "CM per Order": m_w["cm_per_order"],
                }
            )
        w_st_df = pd.DataFrame(w_st_rows).sort_values("week_start")

        sc1, sc2 = st.columns(2)
        with sc1:
            fig_so = px.bar(w_st_df, x="week_start", y="Delivered Orders", color_discrete_sequence=[COLORS["cyan"]])
            st.plotly_chart(apply_plotly_theme(fig_so, f"{sel_store} — Weekly Orders", height=300), width="stretch")
        with sc2:
            fig_scm = px.line(w_st_df, x="week_start", y="CM per Order", markers=True, color_discrete_sequence=[COLORS["purple"]])
            fig_scm.add_hline(y=0, line_dash="dash", line_color="#64748B")
            st.plotly_chart(apply_plotly_theme(fig_scm, f"{sel_store} — Weekly CM / Order", height=300), width="stretch")

gc.collect()
