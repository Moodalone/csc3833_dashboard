# -*- coding: utf-8 -*-
"""
CSC3833 – Global Economic Dashboard
1920×1080. Four views + KPI row. No nested concats (fixes VConcatChart/hconcat error).
"""

import os
import numpy as np
import pandas as pd
import altair as alt

# ======= Fixed layout for 1920×1080 =======
PAD_LR = 10
PAD_TB = 10
COL_SPACING = 20
ROW_SPACING = 10

# Width: 2*COL_W + COL_SPACING + 2*PAD_LR = 1920  -> COL_W = 940
COL_W = 940

# Height: TITLE(40) + SUB(24) + KPI(50) + ROW(10) + TOP(420) + ROW(10) + BOT(506) + PAD(20) = 1080
TITLE_H = 40
SUB_H   = 24
KPI_H   = 50
TOP_H   = 420
BOT_H   = 506

H_MAP = TOP_H
H_HEAT = TOP_H
H_SCATTER = BOT_H
H_RANK = BOT_H

# ======= CSV resolution =======
base = os.path.dirname(__file__)
candidates = [
    os.environ.get("ECON_CSV"),
    os.path.join(base, "country_economics_data.csv"),
    os.path.join(base, "..", "country_economics_data.csv"),
]
CSV = next((p for p in candidates if p and os.path.exists(p)), None)
if not CSV:
    raise FileNotFoundError(
        "CSV not found. Set ECON_CSV or place 'country_economics_data.csv' "
        "either alongside dashboard.py or one folder above."
    )
OUT_HTML = os.path.join(base, "dashboard.html")

# ======= Altair =======
alt.data_transformers.disable_max_rows()
alt.theme.enable("opaque")

# ======= Load & normalize =======
print(f"[ok] reading: {CSV}")
df = pd.read_csv(CSV)
df.columns = [c.strip() for c in df.columns]

def find_col(cands):
    def norm(s): return ''.join(ch for ch in s.lower() if ch.isalnum())
    existing = {norm(c): c for c in df.columns}
    for cand in cands:
        n = norm(cand)
        if n in existing:
            return existing[n]
    return None

COL_COUNTRY   = find_col(["Name","Country","Country Name","Country_Name","COUNTRY"])
COL_ISO2      = find_col(["Abbreviation","ISO2","Code","Alpha-2 code"])
COL_REGION    = find_col(["Region"])
COL_SUBREG    = find_col(["Subregion","Sub-Region","Sub Region"])
COL_LAT       = find_col(["Latitude","Lat"])
COL_LON       = find_col(["Longitude","Lon","Long"])
COL_GDP       = find_col(["GDP","GDP (current US$)","GDP_USD"])
COL_POP       = find_col(["Population","Pop"])
COL_INFL      = find_col(["Inflation Rate","Inflation","Inflation (%)","Inflation_pct"])
COL_UNEMP     = find_col(["Jobless Rate","Unemployment Rate","Unemployment"])
COL_DEBT_GDP  = find_col(["Debt/GDP","Debt to GDP","Debt_GDP"])
COL_GDP_GROW  = find_col(["GDP Growth","GDP growth (%)","GDP_Growth"])
COL_TAXREV    = find_col(["Tax Revenue","Tax Revenue/GDP","Tax Revenue % GDP","TaxRevenue"])
COL_HEALTH_G  = find_col(["Health Expenditure/GDP","Health % GDP","Health_Expenditure_GDP"])
COL_AREA      = find_col(["Area"])

for col in [COL_LAT, COL_LON, COL_GDP, COL_POP, COL_INFL, COL_UNEMP, COL_DEBT_GDP,
            COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G, COL_AREA]:
    if col and col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

# Derived
if COL_GDP and COL_POP:
    df["GDP_per_capita"] = np.where(df[COL_POP] > 0, df[COL_GDP] / df[COL_POP], np.nan)
else:
    df["GDP_per_capita"] = np.nan

# Region fallback
if COL_REGION and COL_REGION in df:
    df[COL_REGION] = df[COL_REGION].fillna("Unknown")
else:
    df["Region_fallback"] = "Unknown"
    COL_REGION = "Region_fallback"

# Gentle caps (visual stability)
def cap_series(s, low_q=0.01, high_q=0.99):
    if not s or s not in df.columns: return None
    x = df[s].dropna()
    if x.empty: return None
    lo, hi = x.quantile([low_q, high_q])
    cap = f"{s}__capped"
    df[cap] = df[s].clip(lo, hi)
    return cap

GDPPC_CAPPED = cap_series("GDP_per_capita")
INFL_CAPPED  = cap_series(COL_INFL) if COL_INFL else None
DEBT_CAPPED  = cap_series(COL_DEBT_GDP) if COL_DEBT_GDP else None
POP_CAPPED   = cap_series(COL_POP) if COL_POP else None

keep = [c for c in [
    COL_COUNTRY, COL_ISO2, COL_REGION, COL_SUBREG,
    COL_LAT, COL_LON, COL_GDP, COL_POP, "GDP_per_capita",
    COL_INFL, COL_UNEMP, COL_DEBT_GDP, COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G,
    GDPPC_CAPPED, INFL_CAPPED, DEBT_CAPPED, POP_CAPPED
] if c]
wdf = df[keep].copy()

# ======= Selections =======
region_sel = alt.selection_point(fields=[COL_REGION], bind='legend') if COL_REGION else None
brush = alt.selection_interval(encodings=['x', 'y'])

tooltip_cols = [c for c in [
    COL_COUNTRY, COL_ISO2, COL_REGION, COL_SUBREG, "GDP_per_capita",
    COL_GDP, COL_POP, COL_INFL, COL_UNEMP, COL_DEBT_GDP, COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G
] if c and c in wdf.columns]

# ======= Title + subtitle =======
title = (
    alt.Chart(pd.DataFrame({"t": ["Global Economic Dashboard"]}))
      .mark_text(align="left", baseline="top", fontSize=18, fontWeight="bold")
      .encode(text="t")
      .properties(height=TITLE_H, width=COL_W*2)
)
subtitle = (
    alt.Chart(pd.DataFrame({"t": ["Filter by region (legend). Brush the scatter to focus the ranking."]}))
      .mark_text(align="left", baseline="top", fontSize=12)
      .encode(text="t")
      .properties(height=SUB_H, width=COL_W*2)
)

# ======= KPI row (single layered chart; no hconcat) =======
def kpi_layer(x_px, title_txt, agg_expr, fmt=None):
    base = alt.Chart(wdf).transform_filter(
        brush
    ).transform_filter(
        region_sel if region_sel else alt.datum
    ).transform_aggregate(
        value=agg_expr
    )

    title_mark = alt.Chart(pd.DataFrame({"t":[title_txt]})).mark_text(
        align='left', baseline='top', fontSize=11, opacity=0.8
    ).encode(
        text='t:N',
        x=alt.value(x_px),
        y=alt.value(12)
    )

    value_mark = base.mark_text(
        align='left', baseline='bottom', fontSize=18, fontWeight='bold'
    ).encode(
        text=alt.Text('value:Q', format=fmt) if fmt else alt.Text('value:Q'),
        x=alt.value(x_px),
        y=alt.value(44)
    )
    return alt.layer(title_mark, value_mark)

kpi_x1 = 0
kpi_x2 = int((COL_W*2)/3)
kpi_x3 = int((COL_W*2)*2/3)

median_y_title = "Median Inflation" if INFL_CAPPED else ("Median Debt/GDP" if DEBT_CAPPED else "Median Y")
median_y_field = INFL_CAPPED or DEBT_CAPPED or "GDP_per_capita"

kpi_row = alt.layer(
    kpi_layer(kpi_x1, "Countries selected", "count()", fmt=","),
    kpi_layer(kpi_x2, "Median GDP per capita", f"median({GDPPC_CAPPED or 'GDP_per_capita'})", fmt=",.1f"),
    kpi_layer(kpi_x3, median_y_title, f"median({median_y_field})", fmt=",.1f"),
).properties(width=COL_W*2, height=KPI_H)

# ======= Views =======
# Map
if COL_LAT and COL_LON:
    map_base = alt.Chart(wdf).mark_circle().encode(
        longitude=alt.Longitude(COL_LON),
        latitude=alt.Latitude(COL_LAT),
        size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(30),
                      title="Population (capped)" if POP_CAPPED else "Population",
                      legend=alt.Legend(orient='right')),
        color=alt.Color((GDPPC_CAPPED or "GDP_per_capita"),
                        title="GDP per capita (capped)" if GDPPC_CAPPED else "GDP per capita",
                        scale=alt.Scale(scheme='blues')),
        tooltip=tooltip_cols
    ).properties(height=H_MAP, width=COL_W)
    map_chart = map_base.add_params(region_sel).transform_filter(region_sel) if region_sel else map_base
else:
    map_chart = alt.Chart(wdf).mark_bar().encode(
        x=alt.X(f"{(GDPPC_CAPPED or 'GDP_per_capita')}:Q", title="GDP per capita"),
        y=alt.Y(f"{COL_COUNTRY}:N", sort='-x', title=None),
        color=alt.Color(f"{COL_REGION}:N") if COL_REGION else alt.value("#888"),
        tooltip=tooltip_cols
    ).properties(height=H_MAP, width=COL_W)

# Scatter
x_field = GDPPC_CAPPED or "GDP_per_capita"
y_field = INFL_CAPPED or DEBT_CAPPED or (COL_GDP_GROW if (COL_GDP_GROW and COL_GDP_GROW in wdf.columns) else None)
if y_field:
    scatter = alt.Chart(wdf).mark_circle().encode(
        x=alt.X(f"{x_field}:Q", title="GDP per capita"),
        y=alt.Y(f"{y_field}:Q",
                title=("Inflation (capped)" if y_field == INFL_CAPPED else
                       "Debt/GDP (capped)" if y_field == DEBT_CAPPED else y_field)),
        size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(50), legend=None),
        color=alt.condition(brush, alt.Color(f"{COL_REGION}:N") if COL_REGION else alt.value("#4C78A8"), alt.value("lightgray")),
        tooltip=tooltip_cols
    ).add_params(brush).properties(height=H_SCATTER, width=COL_W)
    scatter = scatter.add_params(region_sel).transform_filter(region_sel) if region_sel else scatter
else:
    if x_field and COL_GDP and (POP_CAPPED or COL_POP):
        scatter = alt.Chart(wdf).mark_circle().encode(
            x=alt.X(f"{COL_GDP}:Q", title="GDP"),
            y=alt.Y(f"{(POP_CAPPED or COL_POP)}:Q", title="Population"),
            color=alt.Color(f"{COL_REGION}:N") if COL_REGION else alt.value("#4C78A8"),
            tooltip=tooltip_cols
        ).properties(height=H_SCATTER, width=COL_W)
    else:
        scatter = alt.Chart(pd.DataFrame({"msg":["Missing numeric columns for scatter."]})).mark_text().encode(text="msg").properties(width=COL_W, height=H_SCATTER)

# Ranking
rank_field = x_field
rank = alt.Chart(wdf).transform_filter(brush).transform_filter(
    region_sel if region_sel else alt.datum
).transform_window(
    rank='rank()', sort=[alt.SortField(rank_field, order='descending')]
).transform_filter(alt.datum.rank <= 20).mark_bar().encode(
    x=alt.X(f"{rank_field}:Q", title="GDP per capita"),
    y=alt.Y(f"{COL_COUNTRY}:N", sort='-x', title=None),
    color=alt.Color(f"{COL_REGION}:N") if COL_REGION else alt.value("#72B7B2"),
    tooltip=[COL_COUNTRY, rank_field] + ([COL_REGION] if COL_REGION else [])
).properties(height=H_RANK, width=COL_W)

# Correlation
num_candidates = ["GDP_per_capita", COL_GDP, COL_POP, COL_INFL, COL_UNEMP, COL_DEBT_GDP, COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G, COL_AREA]
num_cols = [c for c in num_candidates if c and (c in wdf.columns) and pd.api.types.is_numeric_dtype(wdf[c])]
if len(num_cols) >= 3:
    corr = wdf[num_cols].corr(numeric_only=True)
    corr_reset = corr.reset_index().melt('index')
    corr_reset.columns = ['Metric X','Metric Y','Correlation']
    heat = alt.Chart(corr_reset).mark_rect().encode(
        x=alt.X('Metric X:N', sort=num_cols, title=None),
        y=alt.Y('Metric Y:N', sort=num_cols, title=None),
        tooltip=['Metric X:N','Metric Y:N','Correlation:Q'],
        color=alt.Color('Correlation:Q', scale=alt.Scale(scheme='redblue', domain=[-1,1]))
    ).properties(height=H_HEAT, width=COL_W)
else:
    heat = alt.Chart(pd.DataFrame({"msg":["Not enough numeric columns for correlation."]})).mark_text().encode(text="msg").properties(width=COL_W, height=H_HEAT)

# ======= Compose (explicit sizes; no autosize override) =======
top_row    = map_chart | heat
bottom_row = scatter   | rank

dashboard = alt.vconcat(
    title,
    subtitle,
    kpi_row,
    top_row.resolve_scale(color='independent'),
    bottom_row.resolve_scale(color='independent'),
    spacing=ROW_SPACING
).configure_view(stroke=None).configure_axis(
    labelFontSize=11, titleFontSize=11, labelLimit=90
).configure_legend(
    labelFontSize=11, titleFontSize=11
).configure_concat(
    spacing=COL_SPACING
).configure(
    padding={"left": PAD_LR, "right": PAD_LR, "top": PAD_TB, "bottom": PAD_TB}
)

# Save (no toolbar; 1x scale)
os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
dashboard.save(OUT_HTML, embed_options={"actions": False, "renderer": "canvas", "scaleFactor": 1})
print(f"[ok] wrote: {OUT_HTML}")
