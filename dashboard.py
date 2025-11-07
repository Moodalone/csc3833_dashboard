# -*- coding: utf-8 -*-
"""
CSC3833 – Global Economic Dashboard (3 views)
1920×1080. KPI row + Map (full width) + Scatter + Top-20 Ranking.
No nested concats; works on Altair v5.*
"""
import json
import os
import numpy as np
import pandas as pd
import altair as alt

# ======= Fixed layout for 1920×1080 =======
PAD_LR = 10
PAD_TB = 10
COL_SPACING = 20
ROW_SPACING = 10

# Width math: 2*COL_W + COL_SPACING + 2*PAD_LR = 1920  -> COL_W = 940
COL_W = 940

# Height: TITLE(40) + SUB(24) + KPI(50) + ROW(10) + MAP(460) + ROW(10) + BOT(486) + PAD(20) = 1100
# We slightly compress BOT to hit ~1080 exactly.
TITLE_H = 40
SUB_H   = 24
KPI_H   = 50
MAP_H   = 470   # full-width map gets extra height
BOT_H   = 466   # scatter & ranking height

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

# ======= KPI row (single layered chart; no hconcat/vconcat inside) =======
def kpi_layer(x_px, title_txt, agg_expr, fmt=None, suffix=""):
    base = (
        alt.Chart(wdf)
        .transform_filter(brush)
        .transform_filter(region_sel if region_sel else alt.datum)
        .transform_aggregate(value=agg_expr)
        .transform_calculate(val=f"(isValid(datum.value) ? format(datum.value, '{fmt or ''}') : '')")
        .transform_calculate(label=f"datum.val + (length('{suffix}') ? ' {suffix}' : '')")
    )

    title_mark = (
        alt.Chart(pd.DataFrame({"t": [title_txt]}))
        .mark_text(align="left", baseline="top", fontSize=11, opacity=0.8)
        .encode(text="t:N", x=alt.value(x_px), y=alt.value(12))
    )

    value_mark = (
        base.mark_text(align="left", baseline="bottom", fontSize=18, fontWeight="bold")
        .encode(text="label:N", x=alt.value(x_px), y=alt.value(44))
    )

    rule = alt.Chart(pd.DataFrame({})).mark_rule(opacity=0.25).encode(
        x=alt.value(x_px), x2=alt.value(x_px + int((COL_W*2)/3) - 12), y=alt.value(48)
    )

    return alt.layer(title_mark, value_mark, rule)

kpi_x1 = 0
kpi_x2 = int((COL_W*2)/3)
kpi_x3 = int((COL_W*2)*2/3)

median_y_title = "Median Inflation" if INFL_CAPPED else ("Median Debt/GDP" if DEBT_CAPPED else "Median Y")
median_y_field = INFL_CAPPED or DEBT_CAPPED or "GDP_per_capita"
median_y_unit  = "%" if (INFL_CAPPED or DEBT_CAPPED) else ""

kpi_row = alt.layer(
    kpi_layer(kpi_x1, "Countries selected", "count()", fmt=",.0f"),
    kpi_layer(kpi_x2, "Median GDP per capita", f"median({GDPPC_CAPPED or 'GDP_per_capita'})", fmt=",.1f", suffix="k USD"),
    kpi_layer(kpi_x3, median_y_title, f"median({median_y_field})", fmt=",.1f", suffix=median_y_unit),
).properties(width=COL_W*2, height=KPI_H)

# ======= Views =======
# Map (full width)
# Map (full width) with vector basemap (Natural Earth) + bubbles
import json
# Map (full width) with vector basemap (Natural Earth) + bubbles
try:
    from vega_datasets import data as vdata
except ImportError:
    vdata = None

def world_topo_values():
    obj = vdata.world_110m()        # dict or path depending on version
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, str):
        import json
        with open(obj, "r", encoding="utf-8") as f:
            return json.load(f)
    raise TypeError(f"Unsupported world_110m() return type: {type(obj)}")

world_values = world_topo_values()

# 1) Basemap
world_bg = (
    alt.Chart(
        alt.Data(values=world_values, format=alt.DataFormat(type="topojson", feature="countries"))
    )
    .mark_geoshape(fill="#e8eef6", stroke="#bfc7d1", strokeWidth=0.6)
    .properties(width=COL_W*2, height=MAP_H)
)

# 2) Bubbles (your data)
bubbles = (
    alt.Chart(wdf)
      .mark_circle(opacity=0.85, stroke="#ffffff", strokeWidth=0.5)
      .encode(
          longitude=alt.Longitude(COL_LON),
          latitude=alt.Latitude(COL_LAT),
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(30),
                        title="Population (capped)"),
          color=alt.Color((GDPPC_CAPPED or "GDP_per_capita"),
                          title="GDP per capita (k USD)",
                          scale=alt.Scale(scheme="blues")),
          tooltip=[
              alt.Tooltip(f"{COL_COUNTRY}:N", title="Country"),
              alt.Tooltip(f"{COL_REGION}:N",  title="Region"),
              alt.Tooltip(f"{(GDPPC_CAPPED or 'GDP_per_capita')}:Q", title="GDP pc (k USD)", format=",.0f"),
              alt.Tooltip(f"{(POP_CAPPED or COL_POP)}:Q", title="Population", format=",")
          ],
      )
)
if region_sel:
    bubbles = bubbles.add_params(region_sel).transform_filter(region_sel)

# 3) Graticule (optional grid)
graticule = (
    alt.Chart(alt.graticule())
      .mark_geoshape(stroke="#dfe5ec", strokeWidth=0.5, fill=None)
      .properties(width=COL_W*2, height=MAP_H)
)

# 4) Layer and project
map_chart = alt.layer(world_bg, graticule, bubbles).project(type="equalEarth").properties(width=COL_W*2, height=MAP_H)




# Bubbles on top (your data)
bubbles = (
    alt.Chart(wdf)
      .mark_circle(opacity=0.85, stroke="#ffffff", strokeWidth=0.5)
      .encode(
          longitude=alt.Longitude(COL_LON),
          latitude=alt.Latitude(COL_LAT),
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(30),
                        title="Population (capped)"),
          color=alt.Color((GDPPC_CAPPED or "GDP_per_capita"),
                          title="GDP per capita (k USD)",
                          scale=alt.Scale(scheme="blues")),
          tooltip=[
              alt.Tooltip(f"{COL_COUNTRY}:N", title="Country"),
              alt.Tooltip(f"{COL_REGION}:N",  title="Region"),
              alt.Tooltip(f"{(GDPPC_CAPPED or 'GDP_per_capita')}:Q", title="GDP pc (k USD)", format=",.0f"),
              alt.Tooltip(f"{(POP_CAPPED or COL_POP)}:Q", title="Population", format=",")
          ],
      )
)

if region_sel:
    bubbles = bubbles.add_params(region_sel).transform_filter(region_sel)

# Layer and set projection (Equal Earth)
map_chart = alt.layer(world_bg, bubbles).project(type="equalEarth").properties(width=COL_W*2, height=MAP_H)


# Scatter (left)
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
    ).add_params(brush).properties(height=BOT_H, width=COL_W)
    scatter = scatter.add_params(region_sel).transform_filter(region_sel) if region_sel else scatter
else:
    scatter = alt.Chart(pd.DataFrame({"msg":["Missing numeric columns for scatter."]})).mark_text().encode(
        text="msg"
    ).properties(width=COL_W, height=BOT_H)

# Ranking (right)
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
).properties(height=BOT_H, width=COL_W)

# ======= Compose =======
bottom_row = scatter | rank

dashboard = alt.vconcat(
    title,
    subtitle,
    kpi_row,
    map_chart,
    bottom_row.resolve_scale(color='independent'),
    spacing=ROW_SPACING
).configure_view(stroke=None).configure_axis(
    labelFontSize=11, titleFontSize=11, labelLimit=90
).configure_legend(
    labelFontSize=11, titleFontSize=11
).configure_concat(
    spacing=COL_SPACING
).configure(
    padding={"left": PAD_LR, "right": PAD_LR, "top": PAD_TB, "bottom": PAD_TB},
).configure(
    padding={"left": PAD_LR, "right": PAD_LR, "top": PAD_TB, "bottom": PAD_TB},
    background="#fbfdff"   # subtle ocean tone
)


# Save (no toolbar; 1x scale)
os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
dashboard.save(OUT_HTML, embed_options={"actions": False, "renderer": "canvas", "scaleFactor": 1})
print(f"[ok] wrote: {OUT_HTML}")
