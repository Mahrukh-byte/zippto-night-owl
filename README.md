# Zippto Night Owl — Unit Economics & Free-Delivery Experiment Readout

**Live Dashboard:** [Open Interactive Streamlit App](https://zippto-night-owl-awy4ntzrsgvwx3ihzt8tvq.streamlit.app/)  
**Executive Summary:** [1-Page CFO Memo (PDF)](report/zippto_night_owl_cfo_memo.pdf)

---

## Business Problem
Zippto launched **Night Owl (12:00 AM–4:00 AM IST)** across 16 dark stores in Bengaluru, Mumbai, Gurugram, and Hyderabad, paired with a 50/50 free-delivery experiment across 42,000 users (vs. the standard ₹25 fee). After 8 weeks, late-night orders were losing money while Growth argued that free delivery was building a long-term habit and lifting daytime ordering.

This project audits the raw order logs, builds full per-order unit economics, evaluates the A/B test and weekly novelty decay, checks for daytime spillover, forecasts 4-week demand against city break-even thresholds, and ships a self-serve dashboard for leadership.

---

## Executive Recommendation
**Restructure Night Owl rather than shutting it down:**
1. **End free night delivery immediately** and restore the ₹25 delivery fee for all users.
2. **Keep Bengaluru and Mumbai open from 00:00–02:00 IST**, where order density covers fixed dark-store overhead.
3. **Pause or consolidate Gurugram, Hyderabad, and the 02:00–04:00 IST window**, where low late-night volume drives steep per-order losses.

---

## Key Findings (Post-Launch Weeks 9–16 · 56 Nights)

| Area | Result | Takeaway |
| :--- | :--- | :--- |
| **Data Audit** | 340,249 raw rows → **316,981** delivered orders (29,343 night; 144,383 post-launch day) | Removed duplicate `order_id`s and test accounts; standardized city names and mixed UTC/IST timestamps |
| **Night vs. Day Margin** | **−₹21.52** / night order vs. **+₹97.17** / day order | ₹2,300/store-night fixed cost (₹70.23/order) wipes out the ₹48.71 variable margin |
| **City Night CM (₹25 Fee Restored)** | Bengaluru **+₹7.38** · Mumbai **−₹1.41** · Hyderabad **−₹43.79** · Gurugram **−₹46.93** | Only Bengaluru and Mumbai reach viable density; Gurugram and Hyderabad sit ~40% below break-even |
| **Hour-Band CM (₹575/Store-Hr)** | 12–1 AM **+₹6.90** · 1–2 AM **−₹10.38** · 2–3 AM **−₹48.22** · 3–4 AM **−₹124.64** | 00:00–02:00 drives 72% of night demand and turns profitable once the ₹25 fee returns |
| **Randomization Check** | 21,098 Free vs. 20,902 Control (SRM `p = 0.339`; pre-launch orders `p = 0.826`) | Clean 50/50 split with balanced pre-launch orders, GMV, and city mix |
| **Free-Delivery Impact** | Orders/user **+14.85%** (`p < 0.0001`); Variable CM/user **−₹12.48** (~₹2.63 lakh burn) | Night conversion (`p = 0.377`) and AOV (`p = 0.707`) showed no significant lift |
| **Novelty Decay** | **+36.57%** lift in Post-Week 1 → **0.0% (−0.03%)** by Post-Week 8 (`p = 0.994`) | Free delivery created a short-term hype spike, not a lasting habit |
| **Daytime Spillover** | Night vs. Non-Night DiD: −0.053 day orders/user (`p = 0.089`) | No evidence that night buyers order more during the day |
| **4-Week Demand Forecast** | Bengaluru ~1,166/wk · Mumbai ~1,076/wk · Gurugram ~621/wk · Hyderabad ~589/wk | Only Bengaluru and Mumbai hold above the ~1,042 orders/wk city break-even line |

---

## Dashboard Features
Built with **Streamlit, Plotly, and DuckDB** ([Launch Live App](https://zippto-night-owl-awy4ntzrsgvwx3ihzt8tvq.streamlit.app/)):
* **Overview & Store Drill-Down:** Interactive filters by time window, day/night split, city, hour band, week range, and experiment arm, plus store-level margin tables.
* **Unit Economics:** Per-order contribution margin waterfall (night vs. day), actual vs. ₹25-fee city counterfactuals, and hourly margin breakdown.
* **A/B Test & Novelty:** Randomization checks, weekly lift decay curve with 95% confidence intervals, and full ITT/order-level experiment table.
* **Spillover & Forecast:** 4-week Holt damped demand forecast vs. break-even line and daytime spillover DiD readout.
* **Ask the Data:** Natural-language-to-DuckDB SQL chat with preset executive queries and read-only SQL inspection.

---

## Project Structure

```text
zippto-night-owl/
├── app/
│   └── streamlit_app.py                  # 5-tab interactive dashboard + DuckDB SQL chat
├── data/
│   └── cleaned/                          # Cleaned Parquet & summary CSV files used by the app
├── notebooks/
│   ├── 01_data_audit_and_cleaning.ipynb  # Data quality audit, deduplication, UTC->IST fixes
│   ├── 02_unit_economics_and_12q.ipynb   # Unit economics modeling & 12 business questions
│   └── 03_experiment_and_bonus.ipynb     # SRM, ITT A/B readout, novelty decay, DiD, 4-wk forecast
├── report/
│   └── zippto_night_owl_cfo_memo.pdf     # 1-page executive CFO memo
├── sql/
│   └── 12_questions.sql                  # Reproducible DuckDB SQL queries
├── requirements.txt
└── README.md