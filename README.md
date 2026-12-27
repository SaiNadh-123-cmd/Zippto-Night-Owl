# 🦉 Zippto Night Owl — Executive Analytics Dashboard

An interactive, dark-obsidian glassmorphic **Streamlit** analytics application, **PostgreSQL** analysis suite, and verification notebook for the **Zippto Night Owl** (`00:00–04:00 IST`) late-night quick-commerce expansion & free-delivery experiment.

- **Live Streamlit Dashboard:** [zippto-night-owl-c5yv9av6egszdg6eugpf9u.streamlit.app](https://zippto-night-owl-c5yv9av6egszdg6eugpf9u.streamlit.app/)
- **PostgreSQL Analysis Script:** [`sql/zippto_night_owl_analysis.sql`](sql/zippto_night_owl_analysis.sql)
- **Verification Notebook:** [`notebooks/analysis_verification.ipynb`](notebooks/analysis_verification.ipynb)
- **Project Report:** [`Zippto Night Owl Project Report (1).docx`](Zippto%20Night%20Owl%20Project%20Report%20(1).docx)

> **CFO Decision — MODIFY:** End free night delivery and fix **Hyderabad** (`-₹52.14`/order) and **Gurugram** (`-₹50.65`/order) unit economics before any further expansion.

---

## 📁 Repository Structure

```text
Zippto-Night-Owl/
├── app.py                                   # Multi-page Streamlit dashboard (Dark Obsidian theme)
├── data_pipeline.py                         # Cached data cleaning & DAX-equivalent metric engine
├── sql/
│   └── zippto_night_owl_analysis.sql        # PostgreSQL cleaning views (s, k) & Q1–Q12 queries
├── notebooks/
│   └── analysis_verification.ipynb          # Reproducible DQ audit, waterfall & experiment readout
├── .streamlit/
│   └── config.toml                          # Streamlit dark theme configuration
├── Zippto Night Owl Project Report (1).docx # Executive project report
├── Zippto_Night_Owl.pbit                    # Power BI template (schema & measures)
├── requirements.txt                         # Python dependencies
└── README.md
```

---

## ✅ 12-Question Answer Summary (Verified Baseline)

| Q# | Business / Audit Question | Verified Answer |
| :--- | :--- | :--- |
| **Q1** | Delivered orders after cleaning | `316,981` |
| **Q2** | Net GMV by city since launch (ranked) | `Bengaluru ₹32,123,772 > Mumbai ₹29,164,027 > Gurugram ₹17,017,373 > Hyderabad ₹16,815,853` |
| **Q3** | Night share of orders since launch | `16.89%` |
| **Q4** | AOV night vs. day (since launch) | `Night ₹475.08 \| Day ₹575.30` |
| **Q5** | On-time % night vs. day (since launch) | `Night 80.31% \| Day 66.58%` |
| **Q6** | Contribution margin per order night vs. day | `Night -₹21.52 \| Day +₹97.17` |
| **Q7** | Most negative city per night order | `Hyderabad (-₹52.14)` |
| **Q8** | Night repeat rate (since launch) | `85.72%` |
| **Q9** | Refund rate night vs. day (since launch) | `Night 2.72% \| Day 1.81%` |
| **Q10** | Duplicate rows removed | `3,702` |
| **Q11** | Raw UTC timestamp rows converted to IST | `102,224` |
| **Q12** | Night orders per assigned user (Free vs. Control, Lift) | `Free 0.7467 \| Control 0.6501 \| Lift +14.85%` |

---

## 🧭 Multi-Page Dashboard Structure

1. **Executive Overview**: 7-card KPI banner, dynamic CFO decision callout, Net GMV by city, Night CM per order (crimson highlight for negative/worst), City Ranking table, and Weekly Orders / CM per order trends (`28 Sep 2026` launch marker).
2. **Unit Economics**: Per-order contribution margin waterfall (`GMV → Discounts → Goods Cost → Delivery Fee → Rider Cost → Packaging → Night Store Cost → CM`) and `City × Hour Band` CM heatmap.
3. **Experiment Readout**: `free_delivery` vs. `control` performance cards, side-by-side conversion/frequency/CM comparison table, weekly lift % novelty check, and city randomisation balance.
4. **12 Questions & Audit**: Dynamic answers to all 12 core business questions alongside the 8-step Data Quality Audit (`340,249` raw rows → `316,981` clean delivered orders).
5. **Store Detail**: Searchable store-level performance table with conditional progress bars and store-specific weekly trend charts.

---

## 🚀 Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```
