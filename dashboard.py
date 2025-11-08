# -*- coding: utf-8 -*-
"""
CSC3833 – Global Economic Dashboard (3 views)
1920×1080. KPI row + Map (full width) + Scatter + Top-20 Ranking.
No nested concats; works on Altair v5.*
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

# Width math: 2*COL_W + COL_SPACING + 2*PAD_LR = 1920  -> COL_W = 940
COL_W = 940

# Height: TITLE(40) + SUB(24) + KPI(50) + ROW(10) + MAP(470) + ROW(10) + BOT(466) = ~1070 + padding
TITLE_H = 40
SUB_H   = 24
KPI_H   = 50
MAP_H   = 470
BOT_H   = 466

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

# ======= Selections & controls =======
region_sel = alt.selection_point(fields=[COL_REGION], bind='legend') if COL_REGION else None
brush = alt.selection_interval(encodings=['x', 'y'])
pin_sel = alt.selection_point(name='Pin', fields=[COL_COUNTRY])  # click a country to pin/highlight
log_sel = alt.param(name='log_scale', bind=alt.binding_checkbox(name=' Log GDP pc'))

# Friendly metric columns for dropdown
metric_fields = []
if INFL_CAPPED:
    wdf["Inflation"] = wdf[INFL_CAPPED]
    metric_fields.append("Inflation")
if DEBT_CAPPED:
    wdf["Debt/GDP"] = wdf[DEBT_CAPPED]
    metric_fields.append("Debt/GDP")
if COL_GDP_GROW and COL_GDP_GROW in wdf.columns:
    wdf["GDP Growth"] = wdf[COL_GDP_GROW]
    metric_fields.append("GDP Growth")
if not metric_fields:
    wdf["Metric"] = wdf["GDP_per_capita"]
    metric_fields = ["Metric"]

metric_param = alt.param(
    name='metric',
    bind=alt.binding_select(name='Y metric: ', options=metric_fields),
    value=metric_fields[0]
)

tooltip_cols = [c for c in [
    COL_COUNTRY, COL_ISO2, COL_REGION, COL_SUBREG, "GDP_per_capita",
    COL_GDP, COL_POP, COL_INFL, COL_UNEMP, COL_DEBT_GDP, COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G
] if c and c in wdf.columns]

# ======= Extra filters (controls) =======
def qminmax(col, default=(0.0, 1.0)):
    if col and col in wdf.columns and wdf[col].notna().any():
        x = wdf[col].dropna()
        lo, hi = float(x.quantile(0.01)), float(x.quantile(0.99))
        if lo == hi:
            lo, hi = float(x.min()), float(x.max())
        return (lo, hi)
    return default

GDP_LO, GDP_HI = qminmax("GDP_per_capita")
POP_LO, POP_HI = qminmax(POP_CAPPED or COL_POP)
INFL_LO, INFL_HI = qminmax("Inflation") if "Inflation" in wdf.columns else (0.0, 0.0)
DEBT_LO, DEBT_HI = qminmax("Debt/GDP") if "Debt/GDP" in wdf.columns else (0.0, 0.0)

subreg_opts = ["All"]
if COL_SUBREG and COL_SUBREG in wdf.columns:
    subreg_opts += sorted([str(v) for v in wdf[COL_SUBREG].dropna().unique()])

subregion_param = alt.param(
    name="subregion",
    bind=alt.binding_select(name=" Subregion: ", options=subreg_opts),
    value=subreg_opts[0]
)

gdp_min = alt.param(name="gdp_min",
    bind=alt.binding_range(min=GDP_LO, max=GDP_HI, step=max(1e-9,(GDP_HI-GDP_LO)/100), name=" GDP pc ≥ "),
    value=GDP_LO)
gdp_max = alt.param(name="gdp_max",
    bind=alt.binding_range(min=GDP_LO, max=GDP_HI, step=max(1e-9,(GDP_HI-GDP_LO)/100), name=" GDP pc ≤ "),
    value=GDP_HI)

pop_min = alt.param(name="pop_min",
    bind=alt.binding_range(min=POP_LO, max=POP_HI, step=max(1e-9,(POP_HI-POP_LO)/100), name=" Population ≥ "),
    value=POP_LO)

infl_min = alt.param(name="infl_min",
    bind=alt.binding_range(min=INFL_LO, max=(INFL_HI if INFL_HI>INFL_LO else INFL_LO+1),
                           step=max(0.1,(INFL_HI-INFL_LO)/100), name=" Inflation ≥ "),
    value=INFL_LO)
infl_max = alt.param(name="infl_max",
    bind=alt.binding_range(min=INFL_LO, max=(INFL_HI if INFL_HI>INFL_LO else INFL_LO+1),
                           step=max(0.1,(INFL_HI-INFL_LO)/100), name=" Inflation ≤ "),
    value=INFL_HI)

debt_min = alt.param(name="debt_min",
    bind=alt.binding_range(min=DEBT_LO, max=(DEBT_HI if DEBT_HI>DEBT_LO else DEBT_LO+1),
                           step=max(0.1,(DEBT_HI-DEBT_LO)/100), name=" Debt/GDP ≥ "),
    value=DEBT_LO)
debt_max = alt.param(name="debt_max",
    bind=alt.binding_range(min=DEBT_LO, max=(DEBT_HI if DEBT_HI>DEBT_LO else DEBT_LO+1),
                           step=max(0.1,(DEBT_HI-DEBT_LO)/100), name=" Debt/GDP ≤ "),
    value=DEBT_HI)

hide_tiny = alt.param(name="hide_tiny", bind=alt.binding_checkbox(name=" Hide very small populations"), value=False)

def filter_expr():
    """Shared boolean expression for all charts."""
    pop_field = (POP_CAPPED or COL_POP)
    infl_field = "Inflation" if "Inflation" in wdf.columns else None
    debt_field = "Debt/GDP" if "Debt/GDP" in wdf.columns else None
    parts = [
        # Subregion dropdown
        (f"({subregion_param.name} == 'All' || datum['{COL_SUBREG}'] == {subregion_param.name})" if COL_SUBREG else "true"),
        # GDP per capita
        f"(toNumber(datum['GDP_per_capita']) >= {gdp_min.name} && toNumber(datum['GDP_per_capita']) <= {gdp_max.name})",
        # Population ranges and optional hide tiny
        f"(toNumber(datum['{pop_field}']) >= {pop_min.name})",
        f"(!{hide_tiny.name} || toNumber(datum['{pop_field}']) >= {max(1e5, POP_LO)})",
    ]
    if infl_field:
        parts += [f"(toNumber(datum['{infl_field}']) >= {infl_min.name} && toNumber(datum['{infl_field}']) <= {infl_max.name})"]
    if debt_field:
        parts += [f"(toNumber(datum['{debt_field}']) >= {debt_min.name} && toNumber(datum['{debt_field}']) <= {debt_max.name})"]
    return " && ".join(parts)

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

# ======= KPI row =======
def kpi_layer(x_px, title_txt, agg_expr, fmt=None, suffix=""):
    base = (
        alt.Chart(wdf)
        .transform_filter(brush)
        .transform_filter(region_sel if region_sel else alt.datum)
        .transform_filter(filter_expr())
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

# ======= Map (full width) with basemap + graticule + bubbles =======
try:
    from vega_datasets import data as vdata
except ImportError:
    vdata = None

def world_topo_values():
    if vdata is None:
        raise RuntimeError("Install vega_datasets: pip install vega_datasets")
    obj = vdata.world_110m()
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, str):
        import json as _json
        with open(obj, "r", encoding="utf-8") as f:
            return _json.load(f)
    raise TypeError(f"Unsupported world_110m() return type: {type(obj)}")

world_values = world_topo_values()

world_bg = (
    alt.Chart(
        alt.Data(values=world_values, format=alt.DataFormat(type="topojson", feature="countries"))
    )
    .mark_geoshape(fill="#e8eef6", stroke="#bfc7d1", strokeWidth=0.6)
    .properties(width=COL_W*2, height=MAP_H)
)

bubbles_map = (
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
      .add_params(pin_sel)
)

# apply region filter + extra controls
if region_sel:
    bubbles_map = bubbles_map.add_params(region_sel).transform_filter(region_sel)

bubbles_map = bubbles_map.add_params(
    subregion_param, gdp_min, gdp_max, pop_min, hide_tiny,
    *([infl_min, infl_max] if "Inflation" in wdf.columns else []),
    *([debt_min, debt_max] if "Debt/GDP" in wdf.columns else []),
).transform_filter(filter_expr())

graticule = (
    alt.Chart(alt.graticule())
      .mark_geoshape(stroke="#dfe5ec", strokeWidth=0.5, fill=None)
      .properties(width=COL_W*2, height=MAP_H)
)

map_chart = alt.layer(world_bg, graticule, bubbles_map).project(type="equalEarth").properties(width=COL_W*2, height=MAP_H)

# ======= Scatter (left) — layered (base grey, brushed colored, pinned) =======
fold_chart = alt.Chart(wdf).transform_fold(
    metric_fields, as_=['metric', 'y']
).transform_filter(
    f"datum.metric == {metric_param.name}"
).transform_calculate(
    xval=f"({log_sel.name} && toNumber(datum['{GDPPC_CAPPED or 'GDP_per_capita'}'])>0 ? "
         f"log(datum['{GDPPC_CAPPED or 'GDP_per_capita'}']) : "
         f"datum['{GDPPC_CAPPED or 'GDP_per_capita'}'])"
).add_params(metric_param, log_sel)

# Build shared params list for scatter pieces
scatter_params = [brush, pin_sel, subregion_param, gdp_min, gdp_max, pop_min, hide_tiny]
if "Inflation" in wdf.columns:
    scatter_params += [infl_min, infl_max]
if "Debt/GDP" in wdf.columns:
    scatter_params += [debt_min, debt_max]

# base grey (all points)
sc_base = (
    fold_chart.mark_circle()
    .encode(
        x=alt.X("xval:Q", title="GDP per capita (toggle log)"),
        y=alt.Y("y:Q", title="Selected metric"),
        size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(50), legend=None),
        color=alt.value("#C0C0C0"),
        opacity=alt.value(0.7),
        tooltip=tooltip_cols
    )
    .add_params(*scatter_params)
    .transform_filter(filter_expr())
    .properties(height=BOT_H, width=COL_W)
)

# brushed colored by region
sc_brush = (
    fold_chart.transform_filter(brush)
    .mark_circle()
    .encode(
        x="xval:Q",
        y="y:Q",
        size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(50), legend=None),
        color=alt.Color(f"{COL_REGION}:N", scale=alt.Scale(scheme="tableau10")) if COL_REGION else alt.value("#4C78A8"),
        tooltip=tooltip_cols
    )
    .add_params(*scatter_params)
    .transform_filter(filter_expr())
    .properties(height=BOT_H, width=COL_W)
)

# pinned highlight on top
sc_pin = (
    fold_chart.transform_filter(pin_sel)
    .mark_circle(stroke="#000", strokeWidth=1.2)
    .encode(
        x="xval:Q", y="y:Q",
        size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(60), legend=None),
        color=alt.value("#222")
    )
    .add_params(*scatter_params)
    .transform_filter(filter_expr())
    .properties(height=BOT_H, width=COL_W)
)

if region_sel:
    sc_base = sc_base.add_params(region_sel).transform_filter(region_sel)
    sc_brush = sc_brush.add_params(region_sel).transform_filter(region_sel)
    sc_pin = sc_pin.add_params(region_sel).transform_filter(region_sel)

# Top-3 labels by GDP pc within current brush/filters
labels = (
    fold_chart
    .transform_filter(brush)
    .transform_filter(region_sel if region_sel else alt.datum)
    .transform_filter(filter_expr())
    .transform_window(r='rank()', sort=[alt.SortField((GDPPC_CAPPED or 'GDP_per_capita'), order='descending')])
    .transform_filter(alt.datum.r <= 3)
    .mark_text(dy=-8, fontSize=10, color="#333")
    .encode(x="xval:Q", y="y:Q", text=f"{COL_COUNTRY}:N")
)

scatter = alt.layer(sc_base, sc_brush, sc_pin, labels).resolve_scale(color='independent')

# ======= Ranking (right) =======
rank = (
    alt.Chart(wdf)
    .transform_filter(brush)
    .transform_filter(region_sel if region_sel else alt.datum)
    .transform_filter(filter_expr())
    .transform_window(
        rank='rank()', sort=[alt.SortField((GDPPC_CAPPED or 'GDP_per_capita'), order='descending')]
    )
    .transform_filter(alt.datum.rank <= 20)
    .mark_bar()
    .encode(
        x=alt.X(f"{(GDPPC_CAPPED or 'GDP_per_capita')}:Q", title="GDP per capita"),
        y=alt.Y(f"{COL_COUNTRY}:N", sort='-x', title=None),
        color=alt.Color(f"{COL_REGION}:N", scale=alt.Scale(scheme="tableau10")) if COL_REGION else alt.value("#72B7B2"),
        tooltip=[COL_COUNTRY, (GDPPC_CAPPED or 'GDP_per_capita')] + ([COL_REGION] if COL_REGION else [])
    )
    .add_params(metric_param, subregion_param, gdp_min, gdp_max, pop_min, hide_tiny,
                *([infl_min, infl_max] if "Inflation" in wdf.columns else []),
                *([debt_min, debt_max] if "Debt/GDP" in wdf.columns else []))
    .properties(height=BOT_H, width=COL_W)
)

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
    labelFontSize=11, titleFontSize=11, labelLimit=90, gridOpacity=0.25, tickOpacity=0.6
).configure_legend(
    labelFontSize=11, titleFontSize=11
).configure_concat(
    spacing=COL_SPACING
).configure(
    padding={"left": PAD_LR, "right": PAD_LR, "top": PAD_TB, "bottom": PAD_TB},
    background="#fbfdff"
)

# Save (no toolbar; 1x scale)
os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
dashboard.save(OUT_HTML, embed_options={"actions": False, "renderer": "canvas", "scaleFactor": 1})
print(f"[ok] wrote: {OUT_HTML}")
