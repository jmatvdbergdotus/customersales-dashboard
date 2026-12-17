import os
from datetime import timedelta

import altair as alt
import duckdb
import streamlit as st

script_dir = os.path.dirname(os.path.abspath(__file__))
data_path = os.path.join(script_dir, "customer_sales.parquet")

st.title("CustomerSales fact sheet")

if not os.path.isfile(data_path):
    st.error("Place customer_sales.parquet in the same folder as app.py.")
    st.stop()

with duckdb.connect() as connection:
    first_date, last_date, category_count = connection.execute(
        """
        SELECT
            CAST(MIN(sale_date) AS DATE),
            CAST(MAX(sale_date) AS DATE),
            COUNT(DISTINCT COALESCE(NULLIF(TRIM(segment), ''), 'Unclassified'))
        FROM read_parquet(?)
        """,
        [data_path],
    ).fetchone()

if first_date is None:
    st.info("The sales extract contains no records.")
    st.stop()

left, right = st.columns(2)

start_date = left.date_input(
    "Start date", value=first_date, min_value=first_date, max_value=last_date
)
end_date = right.date_input(
    "End date", value=last_date, min_value=first_date, max_value=last_date
)

if start_date > end_date:
    st.error("The start date must be on or before the end date.")
    st.stop()

st.caption(f"Selected period: {start_date:%d %b %Y} to {end_date:%d %b %Y}")
st.header("How did sales change month by month?")

end_exclusive = end_date + timedelta(days=1)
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
    chart = (
        alt.Chart(monthly_sales)
        .mark_line(point=True)
        .encode(
            x=alt.X("sales_month:T", title="Month", axis=alt.Axis(format="%b %Y")),
            y=alt.Y("total_sales:Q", title="Sales"),
            tooltip=[
                alt.Tooltip("sales_month:T", title="Month", format="%b %Y"),
                alt.Tooltip("total_sales:Q", title="Sales", format=",.2f"),
                alt.Tooltip("order_lines:Q", title="Order lines", format=",d"),
            ],
        )
    )

    st.altair_chart(chart)
    st.dataframe(monthly_sales, hide_index=True)

st.header("Which product categories generated the most sales?")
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
            x=alt.X("total_sales:Q", title="Total sales"),
            y=alt.Y(
                "category:N",
                title="Product category",
                sort=category_sales["category"].tolist(),
            ),
            tooltip=[
                alt.Tooltip("category:N", title="Product category"),
                alt.Tooltip("total_sales:Q", title="Total sales", format=",.2f"),
            ],
        )
    )
    st.altair_chart(category_chart)
    st.dataframe(
        category_sales,
        hide_index=True,
        column_config={
            "category": "Product category",
            "total_sales": st.column_config.NumberColumn(
                "Total sales", format="%.2f"
            ),
        },
    )
