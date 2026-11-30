from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# --- CONFIG ---
MARGIN_TARGET = 24.0   # profit margin target (%)
RATING_TARGET = 4.2    # customer rating benchmark (out of 5)

st.set_page_config(page_title="Egypt Retail BI", layout="wide")
st.title("📊 Egypt Retail Executive BI Dashboard")


# --- LOAD DATA WITH CACHING ---
@st.cache_data
def load_data():
    data_path = Path(__file__).parent / "data" / "egypt_retail_sales.csv"
    return pd.read_csv(data_path)


df = load_data()

# --- SIDEBAR FILTERS (OLAP Slice & Dice) ---
st.sidebar.header("🎛️ OLAP Filters")

selected_years = st.sidebar.multiselect(
    "Select Year", options=sorted(df["Year"].unique()), default=sorted(df["Year"].unique())
)
selected_branches = st.sidebar.multiselect(
    "Select Branch", options=sorted(df["Branch"].unique()), default=sorted(df["Branch"].unique())
)
selected_categories = st.sidebar.multiselect(
    "Select Category", options=sorted(df["Category"].unique()), default=sorted(df["Category"].unique())
)
selected_channels = st.sidebar.multiselect(
    "Select Channel", options=sorted(df["Channel"].unique()), default=sorted(df["Channel"].unique())
)

filtered_df = df[
    (df["Year"].isin(selected_years))
    & (df["Branch"].isin(selected_branches))
    & (df["Category"].isin(selected_categories))
    & (df["Channel"].isin(selected_channels))
]

# --- EMPTY-STATE PROTECTION ---
if filtered_df.empty:
    st.warning("⚠️ No data matches your current filter selection. Please select at least one option in each filter.")
    st.stop()

st.write(f"Showing **{len(filtered_df):,}** records out of **{len(df):,}** total.")


# --- YoY DELTA (same months in the previous year for a fair comparison) ---
def yoy_delta(column):
    years = sorted(filtered_df["Year"].unique())
    if len(years) < 2:
        return None
    latest, previous = years[-1], years[-2]
    months = filtered_df.loc[filtered_df["Year"] == latest, "YearMonth"].str[5:7].unique()
    month_col = filtered_df["YearMonth"].str[5:7]
    cur = filtered_df.loc[(filtered_df["Year"] == latest) & month_col.isin(months), column].sum()
    prev = filtered_df.loc[(filtered_df["Year"] == previous) & month_col.isin(months), column].sum()
    if prev == 0:
        return None
    return f"{(cur / prev - 1) * 100:+.1f}% vs {previous}"


# --- ROLL-UP: HEADLINE KPIs ---
total_rev = filtered_df["Revenue_EGP"].sum()
total_prof = filtered_df["Profit_EGP"].sum()
total_orders = filtered_df["Orders"].sum()
profit_margin = (total_prof / total_rev * 100) if total_rev > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Revenue", f"EGP {total_rev:,.0f}", delta=yoy_delta("Revenue_EGP"))
col2.metric("Total Profit", f"EGP {total_prof:,.0f}", delta=yoy_delta("Profit_EGP"))
col3.metric(
    "Profit Margin",
    f"{profit_margin:.1f}%",
    delta=f"{profit_margin - MARGIN_TARGET:+.1f} pts vs {MARGIN_TARGET:.0f}% target",
)
col4.metric("Total Orders", f"{total_orders:,}", delta=yoy_delta("Orders"))

# --- AUTOMATED INSIGHT ENGINE ---
st.subheader("💡 Automated Executive Insights")
branch_perf = filtered_df.groupby("Branch", as_index=False).agg(
    Revenue=("Revenue_EGP", "sum"),
    Profit=("Profit_EGP", "sum"),
    Avg_Rating=("Rating", "mean"),
)
branch_perf["Margin"] = branch_perf["Profit"] / branch_perf["Revenue"] * 100

top_branch = branch_perf.sort_values("Revenue", ascending=False).iloc[0]
low_rating_branches = branch_perf[branch_perf["Avg_Rating"] < RATING_TARGET]

ins_col1, ins_col2 = st.columns(2)
with ins_col1:
    st.success(
        f"🏆 **Top Performer:** **{top_branch['Branch']}** leads with "
        f"**EGP {top_branch['Revenue']:,.0f}** revenue & **{top_branch['Margin']:.1f}%** profit margin."
    )
with ins_col2:
    if not low_rating_branches.empty:
        worst = low_rating_branches.sort_values("Avg_Rating").iloc[0]
        st.warning(
            f"⚠️ **Action Needed:** **{worst['Branch']}** customer rating is "
            f"**{worst['Avg_Rating']:.2f} / 5.0**, below the {RATING_TARGET:.1f} benchmark "
            f"(Margin: {worst['Margin']:.1f}%). Investigate service quality!"
        )
    else:
        st.info(f"✅ **Healthy Operations:** All selected branches exceed the {RATING_TARGET:.2f} customer rating benchmark!")

# --- VISUAL 1 & VISUAL 2 ---
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.subheader("📊 Category Scale vs. Margin %")
    cat = (
        filtered_df.groupby("Category", as_index=False)
        .agg(Revenue=("Revenue_EGP", "sum"), Profit=("Profit_EGP", "sum"))
        .sort_values("Revenue")
    )
    cat["Margin"] = (cat["Profit"] / cat["Revenue"] * 100).fillna(0)

    fig_bar = px.bar(
        cat, x="Revenue", y="Category", orientation="h",
        color="Margin", color_continuous_scale="Tealgrn",
        text_auto=".3s", template="plotly_dark",
        labels={"Revenue": "Revenue (EGP)", "Margin": "Margin %"},
    )
    st.plotly_chart(fig_bar, width="stretch")

with chart_col2:
    st.subheader("📈 Monthly Revenue vs. Margin %")
    monthly = (
        filtered_df.groupby("YearMonth", as_index=False)
        .agg(Revenue=("Revenue_EGP", "sum"), Profit=("Profit_EGP", "sum"))
        .sort_values("YearMonth")
    )
    monthly["Margin_Pct"] = (monthly["Profit"] / monthly["Revenue"] * 100).fillna(0)

    fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
    fig_dual.add_trace(
        go.Bar(x=monthly["YearMonth"], y=monthly["Revenue"],
               name="Revenue (EGP)", marker_color="#3B82F6", opacity=0.85),
        secondary_y=False,
    )
    fig_dual.add_trace(
        go.Scatter(x=monthly["YearMonth"], y=monthly["Margin_Pct"],
                   name="Margin %", mode="lines+markers",
                   line=dict(color="#10B981", width=3)),
        secondary_y=True,
    )
    fig_dual.update_xaxes(title_text="Month")
    fig_dual.update_yaxes(title_text="Revenue (EGP)", secondary_y=False)
    fig_dual.update_yaxes(title_text="Margin %", secondary_y=True)
    fig_dual.update_layout(hovermode="x unified", template="plotly_dark")
    st.plotly_chart(fig_dual, width="stretch")

# --- VISUAL 3: 4D BUBBLE SCATTER + OLS TRENDLINE ---
st.subheader("🎯 Marketing ROI: Ad Spend vs. Revenue (Bubble = Net Profit)")
roas_df = filtered_df.groupby(["Branch", "Category"], as_index=False).agg(
    Marketing_Spend_EGP=("Marketing_Spend_EGP", "sum"),
    Revenue_EGP=("Revenue_EGP", "sum"),
    Profit_EGP=("Profit_EGP", "sum"),
)
roas_df["Profit_Size"] = roas_df["Profit_EGP"].clip(lower=1)

fig_scatter = px.scatter(
    roas_df, x="Marketing_Spend_EGP", y="Revenue_EGP",
    size="Profit_Size", color="Category", hover_name="Branch",
    trendline="ols", trendline_scope="overall",
    template="plotly_dark",
    labels={"Marketing_Spend_EGP": "Marketing Spend (EGP)", "Revenue_EGP": "Revenue (EGP)"},
)
st.plotly_chart(fig_scatter, width="stretch")

# --- EXECUTIVE SCORECARD ---
st.subheader("🏆 Executive Branch Scorecard")
trend_series = (
    filtered_df.sort_values("YearMonth")
    .groupby(["Branch", "YearMonth"])["Revenue_EGP"]
    .sum()
    .groupby("Branch")
    .apply(list)
    .reset_index(name="Monthly_Trend")
)
scorecard = branch_perf.merge(trend_series, on="Branch").sort_values("Revenue", ascending=False)
scorecard["Revenue_M"] = scorecard["Revenue"] / 1_000_000

st.dataframe(
    scorecard[["Branch", "Revenue_M", "Margin", "Avg_Rating", "Monthly_Trend"]],
    width="stretch",
    hide_index=True,
    column_config={
        "Branch": st.column_config.TextColumn("Branch"),
        "Revenue_M": st.column_config.ProgressColumn(
            "Revenue (EGP M)", format="EGP %.2fM", min_value=0,
            max_value=float(scorecard["Revenue_M"].max() * 1.1),
        ),
        "Margin": st.column_config.NumberColumn("Profit Margin", format="%.1f%%"),
        "Avg_Rating": st.column_config.NumberColumn("CSAT Rating", format="⭐ %.2f"),
        "Monthly_Trend": st.column_config.LineChartColumn("Monthly Trend"),
    },
)

csv_data = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="⬇️ Download Filtered Data (CSV)",
    data=csv_data,
    file_name="filtered_egypt_retail_sales.csv",
    mime="text/csv",
)

# --- PIVOT TABLE & DRILL-DOWN ---
st.subheader("🔄 Branch × Channel Revenue Matrix")
pivot_view = filtered_df.pivot_table(
    values="Revenue_EGP", index="Branch", columns="Channel", aggfunc="sum", fill_value=0
)
st.dataframe(pivot_view.style.format("EGP {:,.0f}"), width="stretch")

with st.expander("🔎 Drill-Down: View Raw Transaction Records (ROLAP View)"):
    st.dataframe(filtered_df, width="stretch")