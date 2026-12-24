import os
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl | Unit Economics & Experiment Dashboard",
    page_icon="🦉",
    layout="wide",
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "cleaned"
STORE_NIGHT_COST = 2300.0


@st.cache_data
def load_data():
    deliv = pd.read_parquet(DATA_DIR / "delivered_orders.parquet")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    audit = pd.read_csv(DATA_DIR / "m1_data_quality_audit.csv")
    ue_hour = pd.read_csv(DATA_DIR / "m2_unit_economics_hour_band.csv")
    ue_city = pd.read_csv(DATA_DIR / "m2_unit_economics_city_night.csv")
    exp_sum = pd.read_csv(DATA_DIR / "m4_experiment_summary.csv")
    novelty = pd.read_csv(DATA_DIR / "m4_weekly_novelty.csv")
    spillover = pd.read_csv(DATA_DIR / "bonus1_daytime_spillover.csv")
    forecast = pd.read_csv(DATA_DIR / "bonus2_4week_forecast.csv")

    # Allocate ₹2,300/store-night across night orders per (store_id, order_date)
    night_mask = deliv["since_launch"] & deliv["is_night"]
    sn_counts = (
        deliv.loc[night_mask]
        .groupby(["store_id", "order_date"])
        .size()
        .rename("sn_orders")
        .reset_index()
    )
    deliv = deliv.merge(sn_counts, on=["store_id", "order_date"], how="left")
    deliv["alloc_store_cost"] = np.where(
        night_mask, STORE_NIGHT_COST / deliv["sn_orders"], 0.0
    )
    deliv["cm_full"] = deliv["cm_variable"] - deliv["alloc_store_cost"]
    deliv["period"] = np.where(deliv["is_night"], "Night (00:00-04:00)", "Day (04:00-24:00)")
    return deliv, stores, exp, audit, ue_hour, ue_city, exp_sum, novelty, spillover, forecast


deliv, stores, exp, audit, ue_hour, ue_city, exp_sum, novelty, spillover, forecast = load_data()

# ---------------- SIDEBAR FILTERS ----------------
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Filter KPIs & drill-downs across cities, hours, weeks, and experiment arms.")

scope = st.sidebar.radio(
    "Time Window",
    ["Since Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)"],
    index=0,
)
period_choice = st.sidebar.radio(
    "Day / Night Split",
    ["All Orders", "Night Only (00:00–04:00)", "Day Only"],
    index=0,
)

all_cities = sorted(deliv["city"].unique().tolist())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

hour_order = [
    "00:00-01:00 (Night)",
    "01:00-02:00 (Night)",
    "02:00-03:00 (Night)",
    "03:00-04:00 (Night)",
    "04:00-06:00 (Early)",
    "06:00-22:00 (Day)",
    "22:00-24:00 (Late Eve)",
]
avail_hours = [h for h in hour_order if h in deliv["hour_band"].unique()]
sel_hours = st.sidebar.multiselect("Hour Band", avail_hours, default=avail_hours)

min_wk = 9 if scope.startswith("Since") else 1
sel_weeks = st.sidebar.slider("Week Range", min_value=min_wk, max_value=16, value=(min_wk, 16))

all_groups = sorted(deliv["experiment_group"].dropna().unique().tolist())
sel_groups = st.sidebar.multiselect("Experiment Group", all_groups, default=all_groups)

# Apply filters
fdf = deliv[
    (deliv["week_num"].between(sel_weeks[0], sel_weeks[1]))
    & (deliv["city"].isin(sel_cities))
    & (deliv["hour_band"].isin(sel_hours))
    & (deliv["experiment_group"].isin(sel_groups))
].copy()

if scope.startswith("Since"):
    fdf = fdf[fdf["since_launch"]]
if period_choice == "Night Only (00:00–04:00)":
    fdf = fdf[fdf["is_night"]]
elif period_choice == "Day Only":
    fdf = fdf[~fdf["is_night"]]

# ---------------- HEADER & EXECUTIVE KPI ROW ----------------
st.title("Zippto Night Owl: Late-Night Delivery Economics & Experiment Readout")
st.markdown(
    "**Executive Verdict:** End free night delivery (restore ₹25 fee), keep **Bengaluru & Mumbai** open for **00:00–02:00 IST**, "
    "and pause/consolidate **Hyderabad, Gurugram, and 02:00–04:00 IST**."
)

if fdf.empty:
    st.warning("No orders match the current sidebar filter combination. Please broaden your selection.")
    st.stop()

total_orders = len(fdf)
gross_gmv = fdf["gmv"].sum()
net_gmv = fdf["net_gmv"].sum()
aov = fdf["gmv"].mean()
cm_full_avg = fdf["cm_full"].mean()
cm_var_avg = fdf["cm_variable"].mean()
on_time_pct = fdf["on_time"].mean() * 100
cust_orders = fdf.groupby("customer_id").size()
repeat_rate = (cust_orders >= 2).mean() * 100
refund_rate = (fdf["refund_amount"].sum() / gross_gmv * 100) if gross_gmv > 0 else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Net GMV", f"₹{net_gmv / 1e7:.2f} Cr", f"Gross: ₹{gross_gmv / 1e7:.2f} Cr", delta_color="off")
c3.metric("AOV (GMV)", f"₹{aov:,.2f}")
c4.metric(
    "Margin / Order (Full)",
    f"₹{cm_full_avg:,.2f}",
    f"Var CM: ₹{cm_var_avg:,.2f}",
    delta_color="normal" if cm_full_avg >= 0 else "inverse",
)
c5.metric("Repeat Rate (≥2 ord)", f"{repeat_rate:.2f}%")
c6.metric("On-Time %", f"{on_time_pct:.2f}%", f"Refunds: {refund_rate:.2f}%", delta_color="off")

st.divider()

# ---------------- MAIN TABS ----------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Overview & Drill-Down",
    "💰 Unit Economics (M2)",
    "🧪 A/B Test & Novelty (M4)",
    "🔮 Spillover & Forecast",
    "💬 Ask the Data",
])

# === TAB 1: OVERVIEW & DRILL-DOWN ===
with tab1:
    col_l, col_r = st.columns(2)

    wk_city = (
        fdf.groupby(["week_num", "city"], as_index=False)
        .agg(orders=("order_id", "count"), cm_full=("cm_full", "mean"))
    )
    fig_wk = px.line(
        wk_city, x="week_num", y="orders", color="city", markers=True,
        title="Weekly Delivered Orders by City (Filtered)",
        labels={"week_num": "Week Number", "orders": "Delivered Orders"},
    )
    col_l.plotly_chart(fig_wk, use_container_width=True)

    city_kpi = (
        fdf.groupby("city", as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv_cr=("net_gmv", lambda s: s.sum() / 1e7),
            aov=("gmv", "mean"),
            on_time_pct=("on_time", lambda s: s.mean() * 100),
            cm_var=("cm_variable", "mean"),
            cm_full=("cm_full", "mean"),
        )
        .sort_values("cm_full", ascending=False)
    )
    fig_city = px.bar(
        city_kpi, x="city", y="cm_full", color="cm_full",
        color_continuous_scale="RdYlGn", text_auto=".2f",
        title="Full Contribution Margin per Order by City (Filtered)",
        labels={"cm_full": "Full CM / Order (₹)", "city": "City"},
    )
    fig_city.add_hline(y=0, line_dash="dash", line_color="black")
    col_r.plotly_chart(fig_city, use_container_width=True)

    # Interactive City -> Store Drill-Down
    st.subheader("Store-Level Drill-Down")
    drill_city = st.selectbox("Select a City to inspect individual Dark Stores", ["All Selected Cities"] + sel_cities)
    drill_df = fdf if drill_city == "All Selected Cities" else fdf[fdf["city"] == drill_city]

    store_tbl = (
        drill_df.groupby(["city", "store_id", "night_enabled"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv_inr=("net_gmv", "sum"),
            aov_inr=("gmv", "mean"),
            on_time_pct=("on_time", lambda s: s.mean() * 100),
            cm_var_inr=("cm_variable", "mean"),
            store_cost_per_ord=("alloc_store_cost", "mean"),
            cm_full_inr=("cm_full", "mean"),
        )
        .sort_values(["city", "cm_full_inr"], ascending=[True, False])
    )
    st.dataframe(
        store_tbl.style.format({
            "orders": "{:,}",
            "net_gmv_inr": "₹{:,.0f}",
            "aov_inr": "₹{:,.2f}",
            "on_time_pct": "{:.2f}%",
            "cm_var_inr": "₹{:,.2f}",
            "store_cost_per_ord": "₹{:,.2f}",
            "cm_full_inr": "₹{:,.2f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

# === TAB 2: UNIT ECONOMICS (M2) ===
with tab2:
    st.subheader("Per-Order Contribution Margin Waterfall (Post-Launch Night vs Day)")
    post_all = deliv[deliv["since_launch"]]
    wf_mode = st.radio("Choose Waterfall View", ["Night Orders (00:00–04:00)", "Day Orders"], horizontal=True)
    wf_sub = post_all[post_all["is_night"]] if wf_mode.startswith("Night") else post_all[~post_all["is_night"]]

    avg_gmv = wf_sub["gmv"].mean()
    avg_disc = wf_sub["discount"].mean()
    net_rev_goods = 0.22 * (avg_gmv - avg_disc)
    avg_del = wf_sub["delivery_fee"].mean()
    avg_rider = wf_sub["rider_cost_per_order"].mean()
    avg_pkg = wf_sub["packaging_cost"].mean()
    avg_store = wf_sub["alloc_store_cost"].mean()
    final_cm = net_rev_goods + avg_del - avg_rider - avg_pkg - avg_store

    fig_wf = go.Figure(go.Waterfall(
        orientation="v",
        measure=["relative", "relative", "relative", "relative", "relative", "total"],
        x=["Goods Margin<br>22%×(GMV−Disc)", "Delivery Fee", "Rider Cost", "Packaging", "Night Store Cost", "Full CM / Order"],
        y=[net_rev_goods, avg_del, -avg_rider, -avg_pkg, -avg_store, final_cm],
        text=[f"+₹{net_rev_goods:.2f}", f"+₹{avg_del:.2f}", f"-₹{avg_rider:.2f}", f"-₹{avg_pkg:.2f}", f"-₹{avg_store:.2f}", f"₹{final_cm:.2f}"],
        textposition="outside",
        increasing={"marker": {"color": "#2E7D32"}},
        decreasing={"marker": {"color": "#C62828"}},
        totals={"marker": {"color": "#1565C0" if final_cm >= 0 else "#B71C1C"}},
    ))
    fig_wf.update_layout(title=f"Unit Economics Build-Up — {wf_mode}", yaxis_title="INR per Order")
    st.plotly_chart(fig_wf, use_container_width=True)

    c_ue1, c_ue2 = st.columns(2)
    fig_ue_city = px.bar(
        ue_city.melt(
            id_vars="city",
            value_vars=["cm_full_actual", "cm_full_if_25_fee_only"],
            var_name="Scenario",
            value_name="CM per Night Order (₹)",
        ).replace({
            "cm_full_actual": "Actual (50% Free Delivery)",
            "cm_full_if_25_fee_only": "Counterfactual (₹25 Fee for All)",
        }),
        x="city", y="CM per Night Order (₹)", color="Scenario", barmode="group", text_auto=".1f",
        title="Night CM / Order by City: Actual vs Restoring ₹25 Fee",
    )
    fig_ue_city.add_hline(y=0, line_dash="dash", line_color="black")
    c_ue1.plotly_chart(fig_ue_city, use_container_width=True)

    night_hrs = ue_hour[ue_hour["sort_hour"] < 4]
    fig_ue_hr = px.bar(
        night_hrs, x="hour_band", y="cm_full_equal_hr", text_auto=".1f",
        color="cm_full_equal_hr", color_continuous_scale="RdYlGn",
        title="Night CM / Order by Hour (Equal ₹575/Store-Hour Allocation)",
        labels={"cm_full_equal_hr": "Full CM / Order (₹)", "hour_band": "Hour Band"},
    )
    fig_ue_hr.add_hline(y=0, line_dash="dash", line_color="black")
    c_ue2.plotly_chart(fig_ue_hr, use_container_width=True)

    with st.expander("View Full Unit Economics Tables (City & Hour Band) + Data Quality Audit (M1)"):
        st.markdown("**City Night Economics**")
        st.dataframe(ue_city, use_container_width=True, hide_index=True)
        st.markdown("**Hour Band Economics**")
        st.dataframe(ue_hour.drop(columns=["sort_hour"]), use_container_width=True, hide_index=True)
        st.markdown("**M1 Data Quality Audit Waterfall**")
        st.dataframe(audit, use_container_width=True, hide_index=True)

# === TAB 3: EXPERIMENT READOUT & NOVELTY (M4) ===
with tab3:
    st.subheader("Free Delivery vs Control — Randomization & Causal Readout")
    st.success(
        "**Randomization Verified:** SRM Check PASSED (21,098 Free Delivery vs 20,902 Control; χ² = 0.91, p = 0.339). "
        "Pre-launch orders (p = 0.826), GMV (p = 0.534), and city split (p = 0.493) are balanced across arms."
    )

    fig_nov = go.Figure()
    fig_nov.add_trace(go.Scatter(
        x=novelty["post_week"],
        y=novelty["lift_pct"],
        error_y=dict(type="data", array=novelty["lift_ci_95"], visible=True),
        mode="lines+markers+text",
        text=novelty["lift_pct"].map(lambda v: "0.0%" if abs(v) < 0.05 else f"{v:+.1f}%"),
        textposition="top right",
        name="Relative Lift % (±95% CI)",
    ))
    fig_nov.add_hline(y=0, line_dash="dash", line_color="red")
    fig_nov.update_layout(
        title="Novelty Decay: Free-Delivery Lift Drops from +36.6% (Week 1) to 0.0% (Week 8)",
        xaxis_title="Post-Launch Week (1 = Week 9, 8 = Week 16)",
        yaxis_title="Lift in Night Orders / Assigned User (%)",
    )
    st.plotly_chart(fig_nov, use_container_width=True)

    st.markdown("**Experiment Metrics Summary (ITT User-Level & Night Order-Level)**")
    st.dataframe(exp_sum, use_container_width=True, hide_index=True)
    st.caption(
        "Note: Variable CM/user (-₹12.48) represents the true marginal cash burn of free delivery (~₹2.63 lakh over 8 weeks on the treatment arm); "
        "Full CM/user (-₹19.17) also reflects more fixed store cost allocated to the higher-volume treatment group."
    )

# === TAB 4: SPILLOVER & FORECAST ===
with tab4:
    st.subheader("4-Week Night Demand Forecast vs City Break-Even (~1,042 Orders/Week)")
    fig_fc = px.line(
        forecast, x="post_week", y="orders", color="city", line_dash="type", markers=True,
        title="Actual (Weeks 1–8) & Holt Damped Forecast (Weeks 9–12) vs Break-Even at ₹25 Fee",
        labels={"post_week": "Post-Launch Week", "orders": "Weekly Night Orders"},
    )
    fig_fc.add_hline(
        y=1041.6, line_dash="dot", line_color="black",
        annotation_text="City Break-Even (~1,042 orders/wk)", annotation_position="bottom left",
    )
    st.plotly_chart(fig_fc, use_container_width=True)

    st.subheader("Daytime Spillover Check (Do Night Users Order More During the Day?)")
    st.info(
        "**Finding: No daytime habit spillover.** Night adopters showed a slight non-significant dip in daytime orders "
        "(DiD = −0.053 orders/user, p = 0.089), and the causal ITT daytime order lift was also non-significant (+0.039, p = 0.125)."
    )
    st.dataframe(spillover, use_container_width=True, hide_index=True)

# === TAB 5: ASK THE DATA CHAT ===
with tab5:
    st.subheader("💬 Ask the Data (Natural Language → DuckDB SQL)")
    st.caption("Ask any question about Zippto Night Owl's cleaned orders, unit economics, or experiment results.")

    @st.cache_resource
    def get_duckdb_conn():
        con = duckdb.connect(database=":memory:")
        con.register("delivered_orders", deliv)
        con.register("stores", stores)
        con.register("experiment_assignment", exp)
        con.register("city_night_economics", ue_city)
        con.register("experiment_summary", exp_sum)
        con.register("weekly_novelty", novelty)
        return con

    con = get_duckdb_conn()

    PRESETS = {
        "Which city has the worst night contribution margin?": (
            "SELECT city, night_orders, orders_per_store_night, cm_variable_actual, "
            "store_cost_per_order, cm_full_actual, cm_full_if_25_fee_only "
            "FROM city_night_economics ORDER BY cm_full_actual ASC;"
        ),
        "Compare night vs day AOV, on-time %, and refund rate since launch": (
            "SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, "
            "COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov_inr, "
            "ROUND(100.0 * AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct, "
            "ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct "
            "FROM delivered_orders WHERE since_launch = TRUE GROUP BY 1;"
        ),
        "Show weekly free-delivery lift vs control": (
            "SELECT post_week, week_num, free_orders, ctrl_orders, free_per_user, ctrl_per_user, lift_pct, p_value "
            "FROM weekly_novelty ORDER BY post_week;"
        ),
        "What is Net GMV by city since launch?": (
            "SELECT city, COUNT(*) AS orders, ROUND(SUM(gmv), 2) AS gross_gmv_inr, "
            "ROUND(SUM(refund_amount), 2) AS refunded_inr, ROUND(SUM(net_gmv), 2) AS net_gmv_inr "
            "FROM delivered_orders WHERE since_launch = TRUE GROUP BY city ORDER BY net_gmv_inr DESC;"
        ),
        "Top 5 dark stores by night order volume since launch": (
            "SELECT store_id, city, COUNT(*) AS night_orders, ROUND(AVG(cm_full), 2) AS avg_full_cm_inr "
            "FROM delivered_orders WHERE since_launch = TRUE AND is_night = TRUE "
            "GROUP BY store_id, city ORDER BY night_orders DESC LIMIT 5;"
        ),
    }

    st.markdown("**Quick Questions:**")
    q_cols = st.columns(len(PRESETS))
    clicked_q = None
    for idx, q_text in enumerate(PRESETS.keys()):
        if q_cols[idx].button(q_text, use_container_width=True):
            clicked_q = q_text

    user_q = st.chat_input("Ask a question (e.g., 'What is the refund rate by city at night?')")
    active_q = clicked_q or user_q

    def is_safe_select(sql_str: str) -> bool:
        s = sql_str.strip().rstrip(";")
        if not re.match(r"^(SELECT|WITH)\b", s, flags=re.IGNORECASE):
            return False
        blocked = r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|COPY|ATTACH|DETACH|PRAGMA|EXPORT)\b"
        return not re.search(blocked, s, flags=re.IGNORECASE)

    def generate_sql_with_gemini(question: str):
        api_key = None
        try:
            api_key = st.secrets.get("GEMINI_API_KEY", None)
        except Exception:
            api_key = None
        api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            return None, "No GEMINI_API_KEY found in environment/secrets (using built-in query matcher)."

        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            schema_prompt = f"""
You are a DuckDB SQL assistant for the Zippto Night Owl dataset.
Return ONLY a single valid read-only DuckDB SQL query (no markdown fences, no commentary).

Tables available:
1. delivered_orders (316,981 rows, cleaned delivered orders):
   order_id, customer_id, store_id, rider_id, city ('Bengaluru','Mumbai','Gurugram','Hyderabad'),
   created_at_ist, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes,
   refund_amount, net_gmv, hour (0-23), order_date, is_night (BOOL, 00:00-04:00 IST),
   since_launch (BOOL, >= 2026-09-28), week_num (1-16), on_time (BOOL), hour_band,
   night_enabled (BOOL), rider_cost_per_order, experiment_group ('free_delivery','control'),
   net_revenue, packaging_cost, cm_variable, alloc_store_cost, cm_full
2. stores: store_id, city, night_enabled
3. experiment_assignment: customer_id, experiment_group, assigned_at
4. city_night_economics: city, night_orders, orders_per_store_night, avg_gmv, avg_net_revenue,
   cm_variable_actual, store_cost_per_order, cm_full_actual, cm_full_if_25_fee_only, breakeven_orders_per_store_night
5. experiment_summary: Level, Metric, Free_Delivery, Control, Abs_Lift, CI_95_Low, CI_95_High, Rel_Lift_Pct, p_value, Significant_5pct
6. weekly_novelty: post_week, week_num, free_orders, ctrl_orders, free_per_user, ctrl_per_user, lift_pct, lift_ci_95, p_value

Rules:
- Unless the user asks for all 16 weeks, filter WHERE since_launch = TRUE for post-launch metrics.
- Limit large outputs to at most 50 rows.
User question: {question}
"""
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=schema_prompt)
            raw_sql = resp.text.strip()
            raw_sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", raw_sql, flags=re.IGNORECASE | re.DOTALL).strip()
            return raw_sql, None
        except Exception as e:
            return None, f"LLM call unavailable ({e})."

    def fallback_sql(question: str):
        ql = question.lower()
        if "novelty" in ql or ("week" in ql and "lift" in ql):
            return PRESETS["Show weekly free-delivery lift vs control"]
        if "store" in ql:
            return PRESETS["Top 5 dark stores by night order volume since launch"]
        if "gmv" in ql and "city" in ql:
            return PRESETS["What is Net GMV by city since launch?"]
        if "margin" in ql or "worst" in ql or "profit" in ql:
            return PRESETS["Which city has the worst night contribution margin?"]
        if "refund" in ql or "on-time" in ql or "aov" in ql:
            return PRESETS["Compare night vs day AOV, on-time %, and refund rate since launch"]
        if "promo" in ql or "discount" in ql:
            return (
                "SELECT COALESCE(promo_code, 'No Promo') AS promo_code, COUNT(*) AS orders, "
                "ROUND(AVG(gmv), 2) AS avg_gmv, ROUND(AVG(discount), 2) AS avg_discount, "
                "ROUND(AVG(cm_full), 2) AS avg_full_cm_inr "
                "FROM delivered_orders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1 ORDER BY orders DESC;"
            )
        return PRESETS["Compare night vs day AOV, on-time %, and refund rate since launch"]

    if active_q:
        st.chat_message("user").write(active_q)
        with st.chat_message("assistant"):
            if active_q in PRESETS:
                sql_query, info_note = PRESETS[active_q], None
            else:
                sql_query, info_note = generate_sql_with_gemini(active_q)
                if not sql_query:
                    sql_query = fallback_sql(active_q)

            if info_note:
                st.caption(info_note)

            if not is_safe_select(sql_query):
                st.error("Blocked non-read-only SQL query for safety.")
            else:
                try:
                    res_df = con.execute(sql_query).df()
                    st.dataframe(res_df, use_container_width=True, hide_index=True)
                    with st.expander("View Generated DuckDB SQL"):
                        st.code(sql_query, language="sql")
                except Exception as e:
                    st.error(f"Query execution error: {e}")
                    st.code(sql_query, language="sql")