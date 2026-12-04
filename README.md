# CustomerSales dashboard

This Streamlit dashboard shows monthly sales and order-line counts for a selected date range. DuckDB queries the included CustomerSales Parquet extract.

## Run locally

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The Streamlit entry point is `app.py`.
