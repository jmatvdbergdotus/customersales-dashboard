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
            COUNT(DISTINCT COALESCE(NULLIF(TRIM(segment), ''), 'Unclassified')),
            COUNT(DISTINCT customer_id),
            COUNT(DISTINCT COALESCE(NULLIF(TRIM(customer_city), ''), 'Unknown city'))
        FROM read_parquet(?)
        """,
        [data_path],
    ).fetchone()

if date_summary is None:
    raise RuntimeError("DuckDB did not return a sales date summary.")

first_date, last_date, category_count, customer_count, city_count = date_summary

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

def format_euros(amount):
    """Show a number with Dutch separators and the euro symbol."""
    sign = "−" if amount < 0 else ""
    return sign + "€ " + f"{abs(amount):,.2f}".translate(str.maketrans(",.", ".,"))


st.header("Q3. How concentrated are sales among our top customers?")
customer_limit = max(1, customer_count)
top_customer_count = st.number_input(
    "Top N customers",
    min_value=1,
    max_value=customer_limit,
    value=min(3, customer_limit),
    step=1,
    disabled=customer_count == 0,
)

customer_query = """
WITH period_sales AS (
    SELECT customer_id, sales_amount
    FROM read_parquet(?)
    WHERE sale_date >= ?
      AND sale_date < ?
),
top_customers AS (
    SELECT customer_id, SUM(sales_amount) AS customer_sales
    FROM period_sales
    WHERE customer_id IS NOT NULL
    GROUP BY customer_id
    ORDER BY customer_sales DESC, customer_id ASC
    LIMIT ?
),
overall AS (
    SELECT COUNT(*) AS order_lines, SUM(sales_amount) AS overall_sales
    FROM period_sales
)
SELECT
    top_customers.customer_id,
    top_customers.customer_sales,
    SUM(top_customers.customer_sales) OVER () AS top_sales,
    overall.overall_sales,
    overall.order_lines
FROM overall
LEFT JOIN top_customers ON TRUE
ORDER BY customer_sales DESC, customer_id ASC
"""

with duckdb.connect() as connection:
    customer_results = connection.execute(
        customer_query,
        [data_path, start_date, end_exclusive, top_customer_count],
    ).df()

if customer_results["order_lines"].iloc[0] == 0:
    st.info("No order lines were found in the selected period.")
else:
    ranked_customers = customer_results.loc[
        customer_results["customer_id"].notna(), ["customer_id", "customer_sales"]
    ]
    overall_sales = customer_results["overall_sales"].iloc[0]
    top_sales = 0 if ranked_customers.empty else customer_results["top_sales"].iloc[0]

    top_metric, total_metric, share_metric = st.columns(3)
    top_metric.metric("Top customers' sales", format_euros(top_sales))
    total_metric.metric("Total sales in period", format_euros(overall_sales))

    if ranked_customers.empty:
        share_metric.metric("Share of total sales", "Unavailable")
        st.info("No customer IDs are available for the selected period.")
    else:
        if overall_sales == 0:
            share_metric.metric("Share of total sales", "Unavailable")
            st.info("The share is unavailable because total sales in the period are zero.")
        else:
            share = f"{top_sales / overall_sales:.2%}".replace(".", ",")
            share_metric.metric("Share of total sales", share)

        st.dataframe(
            ranked_customers.style.format(
                {"customer_sales": "€ {:,.2f}"}, decimal=",", thousands="."
            ),
            hide_index=True,
            column_config={
                "customer_id": st.column_config.NumberColumn("Customer ID", format="%d"),
                "customer_sales": "Total sales",
            },
        )

comparison_query = """
WITH periods AS (
    SELECT *
    FROM (VALUES
        ('current', CAST(? AS DATE), CAST(? AS DATE)),
        ('prior', CAST(? AS DATE), CAST(? AS DATE))
    ) AS windows(period, start_date, end_exclusive)
)
SELECT windows.period, SUM(sales.sales_amount) AS recorded_sales
FROM periods AS windows
LEFT JOIN read_parquet(?) AS sales
    ON sales.sale_date >= windows.start_date
   AND sales.sale_date < windows.end_exclusive
GROUP BY windows.period
"""


def show_sales_comparison(current_start, current_end, prior_start, prior_end):
    st.caption(
        "Recorded sales only — coverage unverified. "
        f"Current period: {current_start:{date_format}} to {current_end:{date_format}}. "
        f"Prior period: {prior_start:{date_format}} to {prior_end:{date_format}}."
    )

    with duckdb.connect() as connection:
        totals = dict(
            connection.execute(
                comparison_query,
                [
                    current_start,
                    current_end + timedelta(days=1),
                    prior_start,
                    prior_end + timedelta(days=1),
                    data_path,
                ],
            ).fetchall()
        )

    current_sales = totals["current"]
    prior_sales = totals["prior"]
    amount_change = None
    percentage_change = None

    if current_sales is None or prior_sales is None:
        st.info("A comparison is unavailable because at least one period has no recorded sales rows.")
    else:
        amount_change = current_sales - prior_sales
        if prior_sales == 0:
            st.info("Percentage change is unavailable because prior sales are zero.")
        else:
            percentage_change = f"{amount_change / prior_sales:.2%}".replace(".", ",")

    current_metric, prior_metric, amount_metric, percent_metric = st.columns(4)
    current_metric.metric(
        "Current period sales",
        "Unavailable" if current_sales is None else format_euros(current_sales),
    )
    prior_metric.metric(
        "Prior period sales",
        "Unavailable" if prior_sales is None else format_euros(prior_sales),
    )
    amount_metric.metric(
        "Amount change",
        "Unavailable" if amount_change is None else format_euros(amount_change),
    )
    percent_metric.metric(
        "Percentage change",
        "Unavailable" if percentage_change is None else percentage_change,
    )


comparison_years = years[1:]

st.header("Q4. How did sales in one year compare with the previous year?")
if comparison_years:
    reporting_year = st.selectbox(
        "Reporting year", comparison_years, index=len(comparison_years) - 1
    )
    show_sales_comparison(
        date(reporting_year, 1, 1),
        date(reporting_year, 12, 31),
        date(reporting_year - 1, 1, 1),
        date(reporting_year - 1, 12, 31),
    )
else:
    st.info("The extract needs order dates from at least two calendar years for a comparison.")

st.header("Q5. How do year-to-date sales compare with the same period last year?")
if comparison_years:
    as_of_date = st.date_input(
        "As-of date",
        value=last_date,
        min_value=date(comparison_years[0], 1, 1),
        max_value=last_date,
        format="DD/MM/YYYY",
    )
    prior_year = as_of_date.year - 1
    prior_day = min(as_of_date.day, monthrange(prior_year, as_of_date.month)[1])
    show_sales_comparison(
        date(as_of_date.year, 1, 1),
        as_of_date,
        date(prior_year, 1, 1),
        date(prior_year, as_of_date.month, prior_day),
    )
else:
    st.info("The extract needs order dates from at least two calendar years for a comparison.")

st.header("Q6. Which customer cities generated the most sales?")
st.caption("City is the customer's recorded city.")
top_city_count = st.number_input(
    "Top N customer cities",
    min_value=1,
    max_value=city_count,
    value=min(3, city_count),
    step=1,
)

city_query = """
WITH sales_by_city AS (
    SELECT
        COALESCE(NULLIF(TRIM(customer_city), ''), 'Unknown city') AS city,
        SUM(sales_amount) AS city_sales
    FROM read_parquet(?)
    WHERE sale_date >= ?
      AND sale_date < ?
    GROUP BY city
)
SELECT city, city_sales
FROM sales_by_city
ORDER BY city_sales DESC, city ASC
LIMIT ?
"""

with duckdb.connect() as connection:
    city_sales = connection.execute(
        city_query,
        [data_path, start_date, end_exclusive, top_city_count],
    ).df()

if city_sales.empty:
    st.info("No customer city sales were found in the selected period.")
else:
    city_chart = (
        alt.Chart(city_sales)
        .mark_bar()
        .encode(
            x=alt.X("city_sales:Q", title="Total sales", axis=alt.Axis(format=euro_format)),
            y=alt.Y("city:N", title="Customer city", sort=city_sales["city"].tolist()),
            tooltip=[
                alt.Tooltip("city:N", title="Customer city"),
                alt.Tooltip("city_sales:Q", title="Total sales", format=euro_format),
            ],
        )
        .configure(locale={"number": dutch_number_locale})
    )
    st.altair_chart(city_chart)
    st.dataframe(
        city_sales.style.format(
            {"city_sales": "€ {:,.2f}"}, decimal=",", thousands="."
        ),
        hide_index=True,
        column_config={"city": "Customer city", "city_sales": "Total sales"},
    )
