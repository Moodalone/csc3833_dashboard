# CSC3833 – Global Economic Country Data Dashboard

One-page interactive dashboard built with **Python + Altair** (Vega-Lite). Works in PyCharm on macOS and in NUIT labs.

## What you get (now)
- `dashboard.py` – generates `dashboard.html` (single page, <=1920×1080) with 4 views:
  1. Map bubbles (lat/lon) sized by population, coloured by GDP per capita
  2. Scatter (GDP per capita vs Inflation/Debt) with brush
  3. Top-20 ranking bar chart (driven by scatter brush)
  4. Correlation heatmap of key numeric indicators
- Robust column matching for the provided dataset
- Derived metric: GDP per capita
- Region legend filter + scatter brush -> linked ranking (coordinated views)
- Prototype wireframes (`prototypes/*.svg`) you can include as lo‑fi prototypes

## How to run (macOS + PyCharm)

1. Open **PyCharm** → *Open* the folder: `/mnt/data/csc3833_dashboard`
2. Create a virtual env (recommended):
   - PyCharm will prompt to create a venv, or run in Terminal:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     pip install -r requirements.txt
     ```
3. Put the dataset at: `../country_economics_data.csv` relative to `dashboard.py` (already done if you keep the uploaded file alongside this folder).  
   If you place it elsewhere, set environment var before running:
   ```bash
   export ECON_CSV="/absolute/path/to/country_economics_data.csv"
   ```
4. Run:
   ```bash
   python dashboard.py
   ```
5. Open the output:
   - `dashboard.html` (in this folder).

## Submission checklist (matches the brief)
- [x] HTML dashboard (`dashboard.html`) – single page, standalone
- [x] ≥3 views & ≥7 attributes covered (GDP, Population, GDP per capita, Inflation, Unemployment, Debt/GDP, GDP growth, Tax revenue, Health spend if present)
- [x] Interactive (region filtering via legend; brush on scatter driving ranking)
- [x] Multiple coordinated views (scatter ↔ ranking; legend filter applies across views)
- [x] Fits within 1920×1080
- [x] Code in Python with Altair
- [x] Two lo‑fi prototypes (included as SVGs)

## Notes
- If your file has slightly different column names, the script detects likely matches automatically.
- If latitude/longitude are missing, it falls back to a simple bar view for the first panel.
- The correlation heatmap appears if ≥3 numeric fields are found.

## Next steps (we'll do this task-by-task together)
1. Validate the chart against the marking scheme and tweak encodings/legends for clarity.
2. Add small KPI cards (median GDP per capita, countries selected), if desired.
3. Polish typography and accessibility for greyscale printing.
4. Fill out the provided report template with design justifications and references.
