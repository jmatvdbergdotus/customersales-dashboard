# CustomerSales Dashboard Specification

**Version 1.0 · Proposed build specification and current-state assessment**

## 1. Assignment and decision

The sales manager needs to know whether sales are improving, where growth or decline is coming from, and which parts of the business deserve attention. A sales change is a signal to investigate. The data can show when sales changed and which categories or customers contributed to totals. It cannot establish why sales changed or measure profit.

The exploration assignment requires a Streamlit fact sheet with at least five management questions, interactive queries and widgets for every question, a year-over-year (YoY) question, a year-to-date (YTD) question, and independent validation of all results in Excel. Q1–Q5 come from the CustomerSales notebook. Q6 adds a geographic view by customer city. The assignment brief was supplied by the student.

## 2. What already exists

| Evidence reviewed | What it establishes | How it informs this build |
| --- | --- | --- |
| DataCamp certificates for Introduction to Python for Developers, Python Toolbox, and Intermediate Python for Developers | Three completed courses. Introduction to Data Visualization with Seaborn is in progress, as reported by the student. | Use familiar Python and practise one Seaborn plot in the notebook. Use Altair for the interactive app. |
| BasicDataTypesAssignment notebook | Practice with strings, numbers, `None`, collections and comprehensions. | Use simple data structures for widget choices and handle unavailable values explicitly. |
| ControlStructuresAssignment notebook | Practice with conditions, loops and exception handling, including invalid input. | Check dates and empty results. Keep input errors understandable. |
| DuckDB demo | Locates Parquet files with `os.path`, loads temporary tables, counts rows, joins customers to orders and order lines, and saves an Altair chart. | Reuse the pattern of checking rows before aggregating and keeping SQL and chart logic easy to explain. The city chart is a practice example. The dashboard's segment is a product category code. |
| CustomerSales notebook and local Excel workbook | SQL Server extraction through ODBC, pandas checks and Parquet export, a saved DuckDB table, a monthly query, and an Excel source and Pivot sheet. The student reported that monthly results matched Excel. | Use this as the Q1 starting point. Record the precise selections and Excel results before claiming formal acceptance. |
| Public [app.py](app.py) and [Parquet extract](customer_sales.parquet) | Q1 has separate year and month controls, a DuckDB query, an Altair line chart and a results table. Q2 uses the same month range, a Top N widget, and a horizontal bar chart with a matching table. The app reads Parquet directly. The notebook also demonstrates a persistent DuckDB file. | Keep Parquet as the public runtime input. Use DuckDB in both workflows. The published app displays Q1–Q6 in numerical order. Q4 and Q5 have their own date controls. See the acceptance checks for Excel validation status. |

Personal certificates, notebook outputs and local connection details stay in the student's coursework. This public repository contains the app, its approved extract and this specification.

## 3. Data and common rules

- **One row** represents one product on one order. The pair `order_id` and `product_id` identifies that line. The extraction starts from `orderline`, joins `custorder` for `sale_date` and `customer_id`, joins `product` for `segment`, and joins `customer` on `custorder.custno = customer.custno` for `customer_city`. City is the customer's recorded city. The city join keeps each order line, even when the customer city is unavailable. The enriched snapshot uses the city mapping from the coursework demo after all six original extract columns matched the demo order data in both directions. The public extract adds only `customer_city`.
- **Total sales** means the value of orders placed during the selected period. Sum `sales_amount` for order lines whose order date falls in that period. Payment timing is outside this measure. Display the supplied amounts in euros using Dutch (Netherlands) formatting. Confirm the discount and tax conventions before making more specific claims. Preserve the source amount, including any signed adjustments in a future extract. Sum exact values before formatting to two decimal places. `COUNT(*)` is a count of order lines.
- **Observed public snapshot.** DuckDB found 530 rows, 10 distinct customers, three category codes, six customer cities, and total sales of **126,780.20**. Order dates run from **6 January 2017 through 26 December 2019**. The checks found no duplicate order/product pair, missing date or amount, missing customer, city or category, or negative sale. These observations refer to this extract.
- **Year and month filters.** Q1–Q3 and Q6 share a Year dropdown. Choose a year to enable separate Start month and End month dropdowns for that year. All years includes the entire extract and disables the month controls. Selected months include every calendar day. SQL uses the first day of the following month as the exclusive upper bound. Show the effective date range. If the range is reversed or has no rows, show a clear message.
- **Display format.** Use Dutch euro formatting for sales in tables, chart axes, tooltips and future summary figures, for example **€ 49.886,05**. Use **dd/mm/yyyy** for exact dates, for example **06/01/2017**. Use separate **Year** and **Month** columns in the Q1 table, such as **2017** and **January**. Show the year and month names separately in the filters. The app still filters dates and sorts sales by their underlying values.
- **Coverage.** A first or last sale date says when orders occurred. It does not show when the source became complete or when extraction stopped. Record the extract's verified coverage separately. Apply this rule to annual and YTD comparisons.
- **Question headings.** Start each dashboard question heading with its requirement ID, such as **Q1.** or **Q2.**
- **Read-only app.** Streamlit uses DuckDB to query the included Parquet file and Altair for charts. Python builds the date windows and passes widget values as SQL parameters. Use the existing familiar `os.path` approach if editing path code. The app should work from a fresh clone using the README commands and show an actionable message for a missing file. The optional saved DuckDB file is a notebook learning exercise. The deployed dashboard needs no SQL Server connection.
- **Refresh.** Use the same snapshot for the app and Excel. When the data changes, record the new snapshot and rerun the checks. If the local DuckDB table is used for a cross-check, refresh it explicitly because `CREATE TABLE IF NOT EXISTS` leaves an existing table as it is.

## 4. Requirements for the six questions

| ID | Management question and widget | Calculation and visible result |
| --- | --- | --- |
| **Q1** | How did sales change month by month during a selected period? **Year, start month and end month.** | Sum sales and count lines for each selected calendar month. Show an Altair line chart and a table in chronological order with month names and years. Use short month and year labels on the chart axis (for example, Jan 17). Space labels every month for up to 12 months, every three months for 13–24 months, and every six months for longer periods. Show separate Year and Month columns in the table, and the full month and year on hover. If a month between results has no records, display a gap and explain it rather than implying an observed total. |
| **Q2** | Which segments generated the most sales in a selected period? **Shared year and month filters, Top N categories.** | Group sales by product category code, rank by sales descending, then by category code ascending when tied. Show a horizontal bar chart and matching table. Include blank or missing codes as an explicit unclassified category if they appear in a later extract. Return up to N categories. |
| **Q3** | How concentrated are sales among our top customers? **Shared year and month filters, Top N customers.** | Group by customer ID, rank by sales descending and then by numeric ID ascending. Show the selected customers, their combined sales, the overall sales for the same dates, and the share. Keep sales with missing IDs in the overall total and outside the ranking. If the overall sales total is zero or there are no eligible customer IDs, show an unavailable share with a reason. |
| **Q4** | How did sales in one completed year compare with the previous year? **Reporting year.** | Compare 1 January–31 December of the selected year and the preceding year. Display both totals, the amount change and percentage change. Only mark comparisons as complete when both calendar windows are verified. See the coverage decision below. |
| **Q5** | How do sales from 1 January through a selected date compare with the same period last year? **As-of date.** | Compare each year's 1 January through the same month and day. Map 29 February to 28 February in a non-leap comparison year. Display both date windows, totals, amount change and percentage change. Apply the same coverage rule to both windows. |
| **Q6** | Which customer cities generated the most sales? **Shared year and month filters, Top N customer cities.** | Group the value of orders placed by the customer's recorded city. Rank by sales descending, then by city name ascending when tied. Show a horizontal bar chart and matching table. Group missing or blank city values under Unknown city so these order lines remain in sales totals. |

For Q4 and Q5, amount change is current minus prior. Percentage change is the amount change divided by prior sales, multiplied by 100. A zero prior total makes the percentage unavailable. A verified period with no transactions can show zero. For the current unverified extract, show an unavailable total and change when a window contains no sales rows. Show the coverage label beside both comparisons. Top N defaults to three, or the number available if fewer exist. Q1–Q3 and Q6 share the month range. Q4 and Q5 use their own date controls and default to the latest year and latest observed sale date respectively. Both require a selected year after the first observed year.

### Decisions for the student to review

| Decision | Proposed rule and reason |
| --- | --- |
| **D1. Historical coverage** | Confirm coverage from the source or with the teacher. Until then, let users inspect historical Q4 and Q5 comparisons labelled **Recorded sales only — coverage unverified**, with visible dates and no claim that the periods are complete. If the assignment requires verified full-year coverage, Q4 acceptance stays open until coverage is established. Use 2019 vs 2018 and January YTD to demonstrate the calculations. Never default to today's year for this extract. |
| **D2. Meaning of sales** | Use source line totals grouped or filtered by order date and display them in euros. Confirm tax, discounts and adjustment interpretation before extending the measure or giving financial advice. |
| **D3. Where decline comes from** | Q2 and Q3 show who or what contributed to sales in a selected window. A ranked chart alone cannot explain a decline. Consider using the same category selection in two periods during the walkthrough. A formal breakdown of changes by category is a possible later question. |
| **D4. Public evidence** | Publish this specification and the approved extract in the public repository. Keep source credentials and personal coursework private. Record test evidence by case ID and value. Only publish an Excel workbook if it is cleared for sharing. |

## 5. Acceptance checks and Excel model

Make a structured Excel table from the individual lines of the same snapshot. Use a PivotTable for months, categories, customers and customer cities, and formulas such as `SUMIFS` for date windows. Use the same inclusive start and exclusive next-day end bounds. Apply the same ordering for ties. Verify counts, labels, dates, totals and percentages. Compare money at two decimal places and percentages within 0.01 percentage points after rounding.

These benchmark values were calculated from the public Parquet extract in DuckDB. They are expected values for testing. Record the independent Excel result before marking any new case **Pass**.

| Case | Widget selection and expected outcome | Independent Excel check |
| --- | --- | --- |
| **Q1-A** | Select 2017 and choose January for both month filters. The table shows January 2017, 20 order lines and sales of 5,209.90. | Group the filtered rows by year and month, sum sales and count order lines. |
| **Q1-B** | Select 2017 and choose February for both month filters. Check the last day is included. Select a start month after the end month to trigger a message. | Filter the raw rows to the same dates and compare the total and count. |
| **Q2-A** | All years, Top 2. Show `lux` at € 49.886,05 and `bio` at € 46.440,95. | Pivot by category and sort by totals. Compare category order and displayed amounts. |
| **Q3-A** | All years, Top 3. Customer IDs 11, 13 and 19 have combined sales of € 41.806,90 out of € 126.780,20, or **32,98%**. Change Top N and check that the denominator stays the same. | Rank a customer PivotTable. Sum the displayed customers and divide by all filtered sales. |
| **Q4-A** | Select 2019 vs 2018. Recorded totals are € 36.570,20 and € 45.789,20, with a change of **−€ 9.219,00 (−20,13%)**. Display the coverage label until both years are verified. | Use one full-year `SUMIFS` per year and calculate both changes. |
| **Q5-A** | As of 31 January 2019, compare 1–31 January in 2019 and 2018. Recorded totals are € 1.984,40 and € 3.449,05, with a change of **−€ 1.464,65 (−42,47%)**. | Use one `SUMIFS` per matching window and compare the actual start and end dates as well as the results. |
| **Q6-A** | All years, Top 3. Show Eindhoven at € 37.971,25, Helmond at € 26.287,65 and Veghel at € 26.017,40. With Top 6, the cities sum to € 126.780,20. | Pivot the updated order lines by `customer_city` and sum `sales_amount`. Apply the same date filter and sort by sales, with city name as the tie-break. Compare the city labels, amounts and grand total. |
| **FMT-1** | For Q1 and Q2, check Dutch euro amounts and dd/mm/yyyy dates. Q1 shows 2017 in Year, January in Month, and € 5.209,90 in Total sales. The exact dates in the selected-period caption use dd/mm/yyyy. | Format dates as dd/mm/yyyy and sales as Dutch euros in Excel. Compare the underlying numeric totals as well as their displayed values. |
| **EDGE-1** | Test a ranking tie, a missing category or customer, an empty range, a zero base and 29 February using a separate small test table where the public extract lacks such rows. | Make the same small test table in Excel and calculate the expected order, labels and results independently. |

Log **case ID, extract version, widget values, expected Excel result, actual app result, difference and status**. Q1 has a reported Excel cross-check. Local Streamlit checks confirmed Q2-A and that changing Top N leaves Q1 results intact. Local SQL checks cover ties, blank and missing categories, an empty range, and timestamp boundaries. Independent Excel validation for Q2 remains open. Q3 local checks cover its full-range benchmark, the fixed denominator, and unavailable shares. Independent Excel validation for Q3 remains open. Q6-A passed in Excel using a refreshed PivotTable. All six city amounts and the grand total matched. Q4-A and Q5-A were checked locally against the extract. Independent Excel validation for Q4 and Q5 and confirmation of full-period coverage remain open. Test again through the widgets after any query changes.

## 6. How to use this spec with an AI coding agent

This is a small-project adaptation of Volkhover's published approach. It links observed facts, decisions, requirements and tests in one Markdown file. The student owns the business rules and accepts the results. The AI can inspect code, propose test cases, and implement one agreed change at a time.

1. Review D1–D4 and record any changes here. Start with Q1 as the reference behaviour.
2. Build Q2 in a notebook or small SQL exercise first. Calculate Q2-A independently in Excel. Ask the agent to add Q2 to Streamlit, explain the query, and show evidence that Q1 still works.
3. Check Q4-A and Q5-A independently in Excel. Confirm source coverage before accepting either as a complete-period comparison.
4. Review the widget behaviour and explain the SQL with your own example. Record the Excel checks and any changes to the specification alongside the implementation.

**Example prompt for the next build step**

> Read SPEC.md and app.py. Implement Q2 only. Reuse the selected date range. Add a Top N widget, its SQL query, a horizontal bar chart and a results table. Check Q2-A and report what you verified. Keep Q1 working. Ask me before changing a metric definition, and explain the grouping and tie-break in plain language.

**Definition of done.** A teacher can open the public repository, run the app using the supplied extract and use the widgets to drive all six queries. Each result has an independently recorded Excel check. Date coverage and any results that cannot be calculated are visible in the dashboard. The student can explain one example from widget selection through SQL to the Excel comparison.

## References

- Volkhover, A. (n.d.). [Spec-driven development](https://anatoly.com/sdd). Author's public description of the method.
- Volkhover, A. (2026). [Agentic spec-driven development: A practical method for using AI to build complete specifications for software, products, and knowledge work](https://agentic-spec.com/). Book suggested in class. This specification uses the publicly available description of the method.
- Project sources include the student-supplied assignment brief, CustomerSales notebook, coursework notebooks, DuckDB demo, Excel workbook, and public repository files.
