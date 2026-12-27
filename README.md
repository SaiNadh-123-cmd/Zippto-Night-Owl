# 🦉 Zippto Night Owl — Executive Analytics Dashboard

An interactive, dark-obsidian glassmorphic **Streamlit** analytics application that mirrors and elevates the **Zippto Night Owl** Power BI report (`00:00–04:00 IST` late-night quick-commerce expansion & free-delivery experiment).

---

## 📊 Verified Baseline KPIs (Full Data)

| Metric | Value |
| :--- | :--- |
| **Delivered Orders** | `316,981` (`316.98K`) |
| **Net GMV (₹)** | `₹176.26M` |
| **Night Order Share** | `16.89%` |
| **Night CM / Order (₹)** | `-₹21.52` |
| **Day CM / Order (₹)** | `₹97.17` |
| **On-Time %** | `67.82%` |
| **Night Repeat %** | `85.72%` |

> **CFO Decision — MODIFY:** End free night delivery and fix **Hyderabad** and **Gurugram** unit economics before any further expansion.

---

## 🧭 Multi-Page Structure

1. **Executive Overview**: 7-card KPI banner, dynamic CFO decision callout, Net GMV by city, Night CM per order (crimson highlight for negative/worst), City Ranking table, and Weekly Orders / CM per order trends (marking the `28 Sep 2026` launch).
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

## ☁️ Deploy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and connect your repository.
3. Set **Main file path** to `app.py` and click **Deploy**.
