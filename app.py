import os
from calendar import month_name, monthrange
from datetime import date, timedelta

import altair as alt
import duckdb
import streamlit as st

script_dir = os.path.dirname(os.path.abspath(__file__))
data_path = os.path.join(script_dir, "customer_sales.parquet")

date_format = "%d/%m/%Y"
month_format = "%B %Y"
euro_format = "$,.2f"
dutch_number_locale = {
    "decimal": ",",
    "thousands": ".",
    "grouping": [3],
    "currency": ["€ ", ""],
}

st.title("CustomerSales fact sheet")
st.caption("Total sales is the value of orders placed during the selected period, based on the order date.")

if not os.path.isfile(data_path):
    st.error("Place customer_sales.parquet in the same folder as app.py.")
    st.stop()

with duckdb.connect() as connection:
    date_summary = connection.execute(
        """
        SELECT
            CAST(MIN(sale_date) AS DATE),
            CAST(MAX(sale_date) AS DATE),
            COUNT(DISTINCT COALESCE(NULLIF(TRIM(segment), ''), 'Unclassified'))
        FROM read_parquet(?)
        """,
        [data_path],
    ).fetchone()

if date_summary is None:
    raise RuntimeError("DuckDB did not return a sales date summary.")

first_date, last_date, category_count = date_summary

if first_date is None:
    st.info("The sales extract contains no records.")
    st.stop()

year_column, start_column, end_column = st.columns(3)
years = list(range(first_date.year, last_date.year + 1))
selected_year = year_column.selectbox(
    "Year", [None, *years], format_func=lambda year: "All years" if year is None else str(year)
)

if selected_year is None:
    start_column.selectbox("Start month", ["All months"], disabled=True)
    end_column.selectbox("End month", ["All months"], disabled=True)
    start_date = first_date.replace(day=1)
    end_month = last_date.replace(day=1)
else:
    first_month = first_date.month if selected_year == first_date.year else 1
    last_month = last_date.month if selected_year == last_date.year else 12
    months = list(range(first_month, last_month + 1))
    start_month = start_column.selectbox(
        "Start month", months, format_func=lambda month: month_name[month]
    )
    selected_end_month = end_column.selectbox(
        "End month",
        months,
        index=len(months) - 1,
        format_func=lambda month: month_name[month],
    )

    if start_month > selected_end_month:
        st.error("The start month must be on or before the end month.")
        st.stop()

    start_date = date(selected_year, start_month, 1)
    end_month = date(selected_year, selected_end_month, 1)

last_day = monthrange(end_month.year, end_month.month)[1]
end_date = end_month.replace(day=last_day)
end_exclusive = end_date + timedelta(days=1)

st.caption(f"Selected period: {start_date:{date_format}} to {end_date:{date_format}}")
st.header("Q1. How did sales change month by month?")

monthly_query = """
SELECT
    CAST(date_trunc('month', sale_date) AS DATE) AS sales_month,
    COUNT(*) AS order_lines,
    SUM(sales_amount) AS total_sales
FROM read_parquet(?)
WHERE sale_date >= ?
  AND sale_date < ?
GROUP BY 1
ORDER BY 1
"""

with duckdb.connect() as connection:
    monthly_sales = connection.execute(
        monthly_query,
        [data_path, start_date, end_exclusive],
    ).df()

if monthly_sales.empty:
    st.info("No order lines were found in the selected period.")
else:
    # Keep labels on calendar month starts even when a month has no orders.
    first_month_index = start_date.year * 12 + start_date.month - 1
    last_month_index = end_date.year * 12 + end_date.month - 1
    month_count = last_month_index - first_month_index + 1
    if month_count <= 12:
        label_interval = 1
    elif month_count <= 24:
        label_interval = 3
    else:
        label_interval = 6

    month_ticks = [
        alt.DateTime(year=index // 12, month=index % 12 + 1, date=1)
        for index in range(first_month_index, last_month_index + 1, label_interval)
    ]
    chart = (
        alt.Chart(monthly_sales)
        .mark_line(point=True)
        .encode(
            x=alt.X(
                "sales_month:T",
                title="Month",
                axis=alt.Axis(
                    format="%b %y",
                    values=month_ticks,
                    labelOverlap="greedy",
                    labelFlush=True,
                    labelPadding=8,
                ),
            ),
            y=alt.Y("total_sales:Q", title="Total sales", axis=alt.Axis(format=euro_format)),
            tooltip=[
                alt.Tooltip("sales_month:T", title="Month", format=month_format),
                alt.Tooltip("total_sales:Q", title="Total sales", format=euro_format),
                alt.Tooltip("order_lines:Q", title="Order lines", format=",d"),
            ],
        )
        .configure(locale={"number": dutch_number_locale})
    )

    st.altair_chart(chart)
    monthly_table = monthly_sales.assign(
        year=monthly_sales["sales_month"].dt.year,
        month=monthly_sales["sales_month"].dt.strftime("%B"),
    )[["year", "month", "order_lines", "total_sales"]]
    st.dataframe(
        monthly_table.style.format(
            {"total_sales": "€ {:,.2f}"},
            decimal=",",
            thousands=".",
        ),
        hide_index=True,
        column_config={
            "year": st.column_config.NumberColumn("Year", format="%d"),
            "month": "Month",
            "order_lines": "Order lines",
            "total_sales": "Total sales",
        },
    )

st.header("Q2. Which product categories generated the most sales?")
top_n = st.number_input(
    "Top N product categories",
    min_value=1,
    max_value=category_count,
    value=min(3, category_count),
    step=1,
)

category_query = """
WITH sales_by_category AS (
    SELECT
        COALESCE(NULLIF(TRIM(segment), ''), 'Unclassified') AS category,
        SUM(sales_amount) AS total_sales
    FROM read_parquet(?)
    WHERE sale_date >= ?
      AND sale_date < ?
    GROUP BY category
)
SELECT category, total_sales
FROM sales_by_category
ORDER BY total_sales DESC, category ASC
LIMIT ?
"""

with duckdb.connect() as connection:
    category_sales = connection.execute(
        category_query,
        [data_path, start_date, end_exclusive, top_n],
    ).df()

if category_sales.empty:
    st.info("No product category sales were found in the selected period.")
else:
    category_chart = (
        alt.Chart(category_sales)
        .mark_bar()
        .encode(
            x=alt.X("total_sales:Q", title="Total sales", axis=alt.Axis(format=euro_format)),
            y=alt.Y(
                "category:N",
                title="Product category",
                sort=category_sales["category"].tolist(),
            ),
            tooltip=[
                alt.Tooltip("category:N", title="Product category"),
                alt.Tooltip("total_sales:Q", title="Total sales", format=euro_format),
            ],
        )
        .configure(locale={"number": dutch_number_locale})
    )
    st.altair_chart(category_chart)
    st.dataframe(
        category_sales.style.format(
            {"total_sales": "€ {:,.2f}"}, decimal=",", thousands="."
        ),
        hide_index=True,
        column_config={
            "category": "Product category",
            "total_sales": "Total sales",
        },
    )
