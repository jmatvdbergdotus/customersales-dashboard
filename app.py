from datetime import timedelta
from pathlib import Path

import altair as alt
import duckdb
import streamlit as st

data_path = Path(__file__).resolve().with_name("customer_sales.parquet")

st.title("CustomerSales fact sheet")
st.header("How did sales change month by month?")

if not data_path.is_file():
    st.error("Place customer_sales.parquet in the same folder as app.py.")
    st.stop()

with duckdb.connect() as connection:
    first_date, last_date = connection.execute(
        """
        SELECT CAST(MIN(sale_date) AS DATE), CAST(MAX(sale_date) AS DATE)
        FROM read_parquet(?)
        """,
        [str(data_path)],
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

query = """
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
        query,
        [str(data_path), start_date, end_date + timedelta(days=1)],
    ).df()

if monthly_sales.empty:
    st.info("No order lines were found in the selected period.")
    st.stop()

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