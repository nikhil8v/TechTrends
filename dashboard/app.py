"""The public dashboard. It only reads trend_daily and pipeline_runs."""

import sys
from datetime import UTC, date, datetime
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from tech_trends.settings import DEMO_WAREHOUSE_FILE
from tech_trends.warehouse import DuckDBWarehouse, WarehouseError, open_warehouse

MAXIMUM_AGE_DAYS = 3
ALL_CATEGORIES = "All categories"
TABLE_HEIGHT = 425  # about 11 rows, so the chart is not far below the table
LINE_COLOUR = {"light": "#257de0", "dark": "#338ced"}

IS_DEMO = "--demo" in sys.argv


@st.cache_data(ttl="1h", show_spinner="Loading")
def read(sql_file: str, parameters: dict[str, Any] | None = None) -> pd.DataFrame:
    """Run a query and keep the result for an hour."""
    # Keep a local file open only while reading, so the pipeline can write at other times.
    opened = (
        DuckDBWarehouse(DEMO_WAREHOUSE_FILE, read_only=True)
        if IS_DEMO
        else open_warehouse(read_only=True)
    )
    with opened as warehouse:
        return pd.DataFrame(warehouse.run_file(sql_file, parameters))


def show_freshness(newest_day: date) -> None:
    updated_at = read("dashboard_last_update")["finished_at"].iloc[0]
    st.caption(
        f"Last updated {updated_at:%d %B %Y, %H:%M} UTC. Includes stars up to {newest_day:%d %B %Y}."
    )
    age = (datetime.now(UTC).date() - newest_day).days
    if IS_DEMO:
        st.info("Demo: a small saved sample. Totals are lower than the real ones.")
    elif age > MAXIMUM_AGE_DAYS:
        st.warning(f"This data is {age} days old, so recent changes are missing.")


def show_ranking(rows: pd.DataFrame, name_heading: str) -> None:
    """Show a table that is already sorted by momentum."""
    has_momentum = rows["momentum"].notna()
    table = pd.DataFrame(
        {
            "Rank": has_momentum.cumsum().where(has_momentum).astype("Int64"),
            name_heading: rows["name"],
            "Momentum": rows["momentum"].astype(float),
            "Last 28 days": rows["stars_28d"],
            "28 days before": rows["stars_prev_28d"],
        }
    )
    st.dataframe(
        table,
        hide_index=True,
        height=TABLE_HEIGHT,
        column_config={
            "Rank": st.column_config.NumberColumn(width=50),
            "Momentum": st.column_config.NumberColumn(format="%.2f×", width=85),
            "Last 28 days": st.column_config.NumberColumn(format="localized"),
            "28 days before": st.column_config.NumberColumn(format="localized"),
        },
    )
    if not has_momentum.all():
        st.caption("No rank means fewer than 50 stars in the earlier 28 days.")


def show_daily_chart(kind: str, names: list[str]) -> None:
    name = st.selectbox(f"Daily stars for this {kind}", names, key=f"{kind}_name")
    history = read("dashboard_history", {"kind": kind, "name": name})
    history["trend_date"] = pd.to_datetime(history["trend_date"])
    chart = (
        alt.Chart(history, height=280)
        .mark_line(strokeWidth=2, color=LINE_COLOUR[st.context.theme.type or "light"])
        .encode(
            x=alt.X("trend_date:T", title=None, axis=alt.Axis(format="%b %Y", labelOverlap=True)),
            y=alt.Y("stars_added:Q", title="Stars added a day"),
            tooltip=[
                alt.Tooltip("trend_date:T", title="Date", format="%d %b %Y"),
                alt.Tooltip("stars_added:Q", title="Stars added", format=","),
            ],
        )
    )
    # An invisible point on every day makes the tooltip easy to reach.
    st.altair_chart(chart + chart.mark_point(size=200, opacity=0), width="stretch")


def show_explanation() -> None:
    st.subheader("How momentum works")
    st.markdown(
        "**Momentum = stars gained in the last 28 complete days ÷ stars gained in the "
        "28 days before.** Above 1 means interest is speeding up. Below 1 means it is "
        "slowing down. A language's stars are the total for its 100 most-starred "
        "repositories."
    )
    st.subheader("Limits")
    st.markdown(
        "- Stars show interest, not use.\n"
        "- The list is made of today's top repositories, so it favours past winners.\n"
        "- One very popular repository can change the result for a whole language.\n"
        "- Some top repositories are link collections, not software."
    )


def main() -> None:
    st.set_page_config(page_title="GitHub tech trends", page_icon="📈")
    st.title("GitHub tech trends")
    st.write("Which programming languages and developer tools are gaining GitHub stars fastest?")

    try:
        rankings = read("dashboard_rankings")
    except WarehouseError:
        st.error("The results can't be read. If the pipeline is running, wait and reload the page.")
        rankings = None
    if rankings is None or rankings.empty:
        st.info("There are no results yet. Run `make demo` or `make backfill` first.")
        return

    show_freshness(pd.Timestamp(rankings["trend_date"].iloc[0]).date())
    languages_tab, tools_tab = st.tabs(["Languages", "Tools"])

    with languages_tab:
        languages = rankings[rankings["kind"] == "language"]
        show_ranking(languages, "Language")
        show_daily_chart("language", languages["name"].to_list())

    with tools_tab:
        tools = rankings[rankings["kind"] == "tool"]
        categories = [ALL_CATEGORIES, *sorted(tools["tool_category"].unique())]
        category = st.selectbox("Category", categories)
        if category != ALL_CATEGORIES:
            tools = tools[tools["tool_category"] == category]
        show_ranking(tools, "Tool")
        show_daily_chart("tool", tools["name"].to_list())

    show_explanation()


main()
