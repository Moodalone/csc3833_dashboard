# -*- coding: utf-8 -*-
"""
CSC3833 – Global Economic Dashboard (3 views + analytics)
1920×1080. KPI row + Map + Scatter (trend & R²) + Top-20 Ranking.
Altair v5.*d
"""
import os
import numpy as np
import pandas as pd
import altair as alt

# ======= Fixed layout for 1920×1080 =======
PAD_LR = 10
PAD_TB = 10
COL_SPACING = 20
ROW_SPACING = 8
COL_W = 940
FULL_W = COL_W * 2

TITLE_H = 36
SUB_H   = 20
KPI_H   = 56
MAP_H   = 500  # was 430 – map taller / visually larger
BOT_H   = 368
YLBL_H  = 24
SC_CAP_H = 18
SC_INNER_SP = 4

# ======= CSV =======
base = os.path.dirname(__file__)
candidates = [
    os.environ.get("ECON_CSV"),
    os.path.join(base, "country_economics_data.csv"),
    os.path.join(base, "..", "country_economics_data.csv"),
]
CSV = next((p for p in candidates if p and os.path.exists(p)), None)
if not CSV:
    raise FileNotFoundError("CSV not found. Set ECON_CSV or put 'country_economics_data.csv' next to dashboard.py or one folder above.")
OUT_HTML = os.path.join(base, "dashboard.html")

# ======= Altair =======
alt.data_transformers.disable_max_rows()
alt.theme.enable("opaque")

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

# -------- Derived --------
# keep the original per-capita from the CSV if present
if "GDP_per_capita" in df.columns:
    # already in k USD
    df["GDP_pc_k"] = df["GDP_per_capita"]
elif COL_GDP and COL_POP:
    # compute it if missing
    df["GDP_per_capita"] = np.where(df[COL_POP] > 0, df[COL_GDP] / df[COL_POP], np.nan)
    df["GDP_pc_k"] = df["GDP_per_capita"]  # still k USD
else:
    df["GDP_per_capita"] = np.nan
    df["GDP_pc_k"] = np.nan


if COL_REGION and COL_REGION in df:
    df[COL_REGION] = df[COL_REGION].fillna("Unknown")
else:
    df["Region_fallback"] = "Unknown"
    COL_REGION = "Region_fallback"

def cap_series(s, low_q=0.01, high_q=0.99):
    if not s or s not in df.columns: return None
    x = df[s].dropna()
    if x.empty: return None
    lo, hi = x.quantile([low_q, high_q])
    cap = f"{s}__capped"
    df[cap] = df[s].clip(lo, hi)
    return cap

GDPPC_K_CAPPED = cap_series("GDP_pc_k")
INFL_CAPPED    = cap_series(COL_INFL) if COL_INFL else None
DEBT_CAPPED    = cap_series(COL_DEBT_GDP) if COL_DEBT_GDP else None
POP_CAPPED     = cap_series(COL_POP) if COL_POP else None

keep = [c for c in [
    COL_COUNTRY, COL_ISO2, COL_REGION, COL_SUBREG,
    COL_LAT, COL_LON, COL_GDP, COL_POP, "GDP_per_capita", "GDP_pc_k",
    COL_INFL, COL_UNEMP, COL_DEBT_GDP, COL_GDP_GROW, COL_TAXREV, COL_HEALTH_G,
    GDPPC_K_CAPPED, INFL_CAPPED, DEBT_CAPPED, POP_CAPPED
] if c]
wdf = df[keep].copy()

# ======= Selections & controls =======
region_sel = alt.selection_point(fields=[COL_REGION], bind='legend') if COL_REGION else None
brush = alt.selection_interval(encodings=['x', 'y'])
pin_sel = alt.selection_point(
    name='Pin',
    fields=[COL_COUNTRY],
    toggle=False,
    empty='none',
    clear='dblclick'   # double-click anywhere to clear
)



# BOUND PARAMS (bindings will render at top-level only)
metric_fields = []
if INFL_CAPPED:
    wdf["Inflation"] = wdf[INFL_CAPPED]; metric_fields.append("Inflation")
if DEBT_CAPPED:
    wdf["Debt/GDP"] = wdf[DEBT_CAPPED]; metric_fields.append("Debt/GDP")
if COL_GDP_GROW and COL_GDP_GROW in wdf.columns:
    wdf["GDP Growth"] = wdf[COL_GDP_GROW]; metric_fields.append("GDP Growth")
if not metric_fields:
    wdf["Metric"] = wdf["GDP_pc_k"]; metric_fields = ["Metric"]

metric_param = alt.param(name='metric', bind=alt.binding_select(name='Y metric: ', options=metric_fields), value=metric_fields[0])
log_sel = alt.param(name='log_scale', bind=alt.binding_checkbox(name=' Log GDP pc'))
reset_toggle = alt.param(name="reset", bind=alt.binding_checkbox(name=" Reset filters (bypass)"))

def qminmax(col, default=(0.0, 1.0)):
    if col and col in wdf.columns and wdf[col].notna().any():
        x = wdf[col].dropna()
        lo, hi = float(x.quantile(0.01)), float(x.quantile(0.99))
        if lo == hi:
            lo, hi = float(x.min()), float(x.max())
        return (lo, hi)
    return default

POP_LO, POP_HI = qminmax(POP_CAPPED or COL_POP)
INFL_LO, INFL_HI = qminmax("Inflation") if "Inflation" in wdf.columns else (0.0, 0.0)
DEBT_LO, DEBT_HI = qminmax("Debt/GDP") if "Debt/GDP" in wdf.columns else (0.0, 0.0)
# BUT for GDP per capita, use full min/max so Monaco / Liechtenstein aren’t cut off
if "GDP_pc_k" in wdf.columns and wdf["GDP_pc_k"].notna().any():
    GDP_LO = float(wdf["GDP_pc_k"].min())
    GDP_HI = float(wdf["GDP_pc_k"].max())
else:
    GDP_LO, GDP_HI = 0.0, 1.0

subreg_opts = ["All"]
if COL_SUBREG and COL_SUBREG in wdf.columns:
    subreg_opts += sorted([str(v) for v in wdf[COL_SUBREG].dropna().unique()])
subregion_param = alt.param(name="subregion", bind=alt.binding_select(name=" Subregion: ", options=subreg_opts), value=subreg_opts[0])

gdp_min = alt.param(
    name="gdp_min",
    bind=alt.binding_range(
        min=GDP_LO,
        max=GDP_HI,
        step=max(1e-9, (GDP_HI - GDP_LO) / 100),
        name=" GDP pc (k USD) ≥ "
    ),
    value=GDP_LO
)

pop_min = alt.param(
    name="pop_min",
    bind=alt.binding_range(
        min=0.0,                # start at 0, not POP_LO
        max=POP_HI,
        step=max(1e-9, (POP_HI - 0.0) / 100),
        name=" Population ≥ "
    ),
    value=0.0                   # default: don’t filter by population
)
# Single sliders: only "≥" for Inflation and Debt/GDP
infl_min = alt.param(
    name="infl_min",
    bind=alt.binding_range(
        min=INFL_LO,
        max=(INFL_HI if INFL_HI > INFL_LO else INFL_LO + 1),
        step=max(0.1, (INFL_HI - INFL_LO) / 100),
        name=" Inflation ≥ "
    ),
    value=INFL_LO
)

debt_min = alt.param(
    name="debt_min",
    bind=alt.binding_range(
        min=DEBT_LO,
        max=(DEBT_HI if DEBT_HI > DEBT_LO else DEBT_LO + 1),
        step=max(0.1, (DEBT_HI - DEBT_LO) / 100),
        name=" Debt/GDP ≥ "
    ),
    value=DEBT_LO
)

hide_tiny = alt.param(name="hide_tiny", bind=alt.binding_checkbox(name=" Hide very small populations"), value=False)

def filter_expr():
    pop_field  = (POP_CAPPED or COL_POP)
    infl_field = "Inflation" if "Inflation" in wdf.columns else None
    debt_field = "Debt/GDP" if "Debt/GDP" in wdf.columns else None

    # population is in *millions* → 5.0 = 5 million
    tiny_thresh = 5.0

    parts = [
        # Subregion filter
        (f"({subregion_param.name} == 'All' || datum['{COL_SUBREG}'] == {subregion_param.name})"
         if COL_SUBREG else "true"),

        # GDP per capita range (only if valid)
        # GDP per capita lower bound (only if valid)
        (
            "isValid(datum['GDP_pc_k']) && "
            f"toNumber(datum['GDP_pc_k']) >= {gdp_min.name}"
        ),

        # Population minimum (only if valid)
        (
            f"isValid(datum['{pop_field}']) && "
            f"toNumber(datum['{pop_field}']) >= {pop_min.name}"
        ),

        # Hide very small populations (only when checkbox is on AND value is valid)
        (
            f"(!{hide_tiny.name} || "
            f"!isValid(datum['{pop_field}']) || "
            f"toNumber(datum['{pop_field}']) >= {tiny_thresh})"
        ),
    ]


    # Inflation filter — keep rows with valid Inflation >= infl_min
    # Inflation filter — skip rows with missing Inflation
    if infl_field:
        parts += [(
            f"(!isValid(datum['{infl_field}']) || "
            f" toNumber(datum['{infl_field}']) >= {infl_min.name})"
        )]

    # Debt/GDP filter — skip rows with missing Debt/GDP
    if debt_field:
        parts += [(
            f"(!isValid(datum['{debt_field}']) || "
            f" toNumber(datum['{debt_field}']) >= {debt_min.name})"
        )]

    expr = " && ".join(parts)
    return f"({reset_toggle.name} ? true : ({expr}))"

fold_chart = (
    alt.Chart(wdf)
      .transform_fold(metric_fields, as_=['metric','y'])
      .transform_filter(f"datum.metric == {metric_param.name}")
      .transform_calculate(
          xval=f"({log_sel.name} && toNumber(datum['GDP_pc_k'])>0 ? log(datum['GDP_pc_k']) : datum['GDP_pc_k'])"
      )
)
VALID_METRIC_FILTER = "isValid(datum.y) && isFinite(datum.y)"


# ======= Title + subtitle =======
CENTER_X = COL_W  # half of full width

title = (
    alt.Chart(pd.DataFrame({"t": ["Global Economic Dashboard"]}))
      .mark_text(align="center", baseline="top", fontSize=20, fontWeight="bold")
      .encode(text="t", x=alt.value(CENTER_X))
      .properties(height=TITLE_H, width=COL_W*2)
)

subtitle = (
    alt.Chart(pd.DataFrame({"t": [
        "Bubbles: size = population, color = GDP per capita (k USD). Use legend to filter regions · Brush scatter to focus ranking."
    ]}))
      .mark_text(align="center", baseline="top", fontSize=12, opacity=0.95)
      .encode(text="t", x=alt.value(CENTER_X))
      .properties(height=SUB_H, width=COL_W*2)
)

# ---- Optional onboarding strip (collapsible) ----
tips_param = alt.param(name="show_tips", bind=alt.binding_checkbox(name=" Show quick tips"), value=True)
tips_text = [
    "Map: bubble size = population; colour = GDP per capita. Use legend to filter regions.",
    "Scatter: drag to brush; trend & R² use brushed points. Toggle Log GDP pc.",
    "Ranking: shows Top-20 GDP per capita within current filters/brush.",
    "Filters: Subregion + sliders narrow results. ‘Reset filters’ bypasses all filters."
]
tips_df = pd.DataFrame({"t": tips_text, "yy": [16+16*i for i in range(len(tips_text))]})

tips_bg = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fill="#f6fbff", stroke="#c9e3ff")
      .encode(x=alt.value(0), x2=alt.value(FULL_W), y=alt.value(0), y2=alt.value(72))
      .properties(width=FULL_W, height=72)
      .transform_filter(tips_param)
)
tips_txt = (
    alt.Chart(tips_df)
      .mark_text(align="left", baseline="top", fontSize=12, color="#0f1a2b")
      .encode(text="t:N", x=alt.value(10), y=alt.Y("yy:Q", scale=None))
      .properties(width=FULL_W, height=72)
      .transform_filter(tips_param)
)
info_strip = alt.layer(tips_bg, tips_txt)

# ======= KPI row =======
def kpi_countries_layer(x_px):
    n_brush = (fold_chart
       .transform_filter(brush)
       .transform_filter(region_sel if region_sel else alt.datum)
       .transform_filter(filter_expr())
       .transform_aggregate(n="count()")
       .transform_calculate(lbl="format(datum.n, ',.0f')")
       .mark_text(align="left", baseline="bottom", fontSize=22, fontWeight="bold")
       .encode(text="lbl:N", x=alt.value(x_px), y=alt.value(46)))
    n_total = (alt.Chart(wdf)
       .transform_filter(region_sel if region_sel else alt.datum)
       .transform_filter(filter_expr())
       .transform_aggregate(m="count()")
       .transform_calculate(lbl="' of ' + format(datum.m, ',.0f') + ' in filters'")
       .mark_text(align="left", baseline="bottom", fontSize=11, opacity=0.8)
       .encode(text="lbl:N", x=alt.value(x_px+44), y=alt.value(46)))
    title_mark = (alt.Chart(pd.DataFrame({"t":["Countries selected"]}))
         .mark_text(align="left", baseline="top", fontSize=11, opacity=0.8)
         .encode(text="t:N", x=alt.value(x_px), y=alt.value(14)))
    rule = alt.Chart(pd.DataFrame({})).mark_rule(opacity=0.25).encode(
        x=alt.value(x_px), x2=alt.value(x_px + int(FULL_W/3) - 12), y=alt.value(50))
    return alt.layer(title_mark, n_brush, n_total, rule)

def kpi_value(x_px, title_txt, expr, fmt, suffix):
    base = (fold_chart
        .transform_filter(brush)
        .transform_filter(region_sel if region_sel else alt.datum)
        .transform_filter(filter_expr())
        .transform_aggregate(value=expr)
        .transform_calculate(val=f"(isValid(datum.value) ? format(datum.value, '{fmt}') : '')")
        .transform_calculate(lbl=f"datum.val + ' {suffix}'"))
    title_mark = (alt.Chart(pd.DataFrame({"t":[title_txt]}))
        .mark_text(align="left", baseline="top", fontSize=11, opacity=0.8)
        .encode(text="t:N", x=alt.value(x_px), y=alt.value(14)))
    number = (base.mark_text(align="left", baseline="bottom", fontSize=22, fontWeight="bold")
        .encode(text="lbl:N", x=alt.value(x_px), y=alt.value(46)))
    rule = alt.Chart(pd.DataFrame({})).mark_rule(opacity=0.25).encode(
        x=alt.value(x_px), x2=alt.value(x_px + int(FULL_W/3) - 12), y=alt.value(50))
    return alt.layer(title_mark, number, rule)

kpi_x1 = 0
kpi_x2 = int(FULL_W/3)
kpi_x3 = int(FULL_W*2/3)

median_y_title = "Median Inflation" if INFL_CAPPED else ("Median Debt/GDP" if DEBT_CAPPED else "Median of Y")
median_y_field = INFL_CAPPED or DEBT_CAPPED or "GDP_pc_k"
median_y_unit  = "%" if (INFL_CAPPED or DEBT_CAPPED) else "k USD"

kpi_row = alt.layer(
    kpi_countries_layer(kpi_x1),
    kpi_value(kpi_x2, "Median GDP per capita", f"median({GDPPC_K_CAPPED or 'GDP_pc_k'})", ",.1f", "k USD"),
    kpi_value(kpi_x3, median_y_title, f"median({median_y_field})", ",.1f", median_y_unit),
).properties(width=FULL_W, height=KPI_H)


# ---- Help UI helpers (non-intrusive) ----
def _make_help_sel(name: str):
    # one unique selection per widget; toggle on click; no empty state
    return alt.selection_point(name=name, fields=["k"], clear=False, toggle=True, empty="none")

def help_icon_layer(sel, *, width: int, height: int, x: int, y: int, tooltip="Help"):
    # Clickable ⓘ (only the hitbox carries the selection to avoid duplicate signals)
    hit = (
        alt.Chart(pd.DataFrame({"k":[1]}))
          .mark_rect(fillOpacity=0.001)
          .encode(x=alt.value(x-14), x2=alt.value(x+16),
                  y=alt.value(y-14), y2=alt.value(y+16))
          .properties(width=width, height=height)
          .add_params(sel)
    )
    glyph = (
        alt.Chart(pd.DataFrame({"k":[1], "t":["ⓘ"]}))
          .mark_text(fontSize=16, fontWeight="bold", color="#333")
          .encode(text="t:N", x=alt.value(x), y=alt.value(y))
          .properties(width=width, height=height)
          .encode(tooltip=alt.value(tooltip))
    )
    return alt.layer(hit, glyph)

def help_panel_layer(sel, *, width: int, height: int, x: int, y: int, w: int, h: int, lines: list[str]):
    bg = (
        alt.Chart(pd.DataFrame({"k":[1]}))
          .mark_rect(fill="#eef6ff", stroke="#99bce3", strokeWidth=1)
          .encode(x=alt.value(x), x2=alt.value(x+w), y=alt.value(y), y2=alt.value(y+h))
          .properties(width=width, height=height)
          .transform_filter(sel)
    )
    df = pd.DataFrame({"k":[1]*len(lines), "t":lines, "yy":[y+24+16*i for i in range(len(lines))]})
    txt = (
        alt.Chart(df)
          .mark_text(align="left", baseline="top", fontSize=12, color="#111")
          .encode(text="t:N", x=alt.value(x+12), y=alt.Y("yy:Q", scale=None))
          .properties(width=width, height=height)
          .transform_filter(sel)
    )
    # clickable close area + glyph
    close_hit = (
        alt.Chart(pd.DataFrame({"k":[1]}))
          .mark_rect(fillOpacity=0.001)
          .encode(x=alt.value(x+w-28), x2=alt.value(x+w-4), y=alt.value(y+4), y2=alt.value(y+28))
          .properties(width=width, height=height)
          .add_params(sel)
          .transform_filter(sel)
    )
    close_g = (
        alt.Chart(pd.DataFrame({"k":[1], "t":["✕"]}))
          .mark_text(fontSize=12, fontWeight="bold", color="#000")
          .encode(text="t:N", x=alt.value(x+w-14), y=alt.value(y+14))
          .properties(width=width, height=height)
          .transform_filter(sel)
    )
    return alt.layer(bg, txt, close_hit, close_g)

# ======= Map =======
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
    alt.Chart(alt.Data(values=world_values,
                       format=alt.DataFormat(type="topojson", feature="countries")))
      .mark_geoshape(fill="#e8eef6", stroke="#000000", strokeWidth=0.6)
      .properties(width=FULL_W, height=MAP_H)
)

bubbles_map = (
    fold_chart
      .mark_circle(opacity=0.85, stroke="#ffffff", strokeWidth=0.5)
      .encode(
          longitude=alt.Longitude(COL_LON),
          latitude=alt.Latitude(COL_LAT),
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(30),
                        title="Population (capped)"),
          color=alt.Color(
              (GDPPC_K_CAPPED or "GDP_pc_k"),
              title="GDP per capita (k USD)",
              scale=alt.Scale(scheme="plasma"),
              legend=alt.Legend(
                  orient="right",
                  offset=-300,
                  gradientLength=200
              )
          ),
          tooltip=[
              alt.Tooltip(f"{COL_COUNTRY}:N", title="Country"),
              alt.Tooltip(f"{COL_REGION}:N",  title="Region"),
              alt.Tooltip("GDP_pc_k:Q", title="GDP per capita (k USD)", format=",.1f"),
              alt.Tooltip((POP_CAPPED or COL_POP)+":Q", title="Population (capped)", format=",")
          ],
      )
      .transform_filter(filter_expr())
      .transform_filter(brush)
      .add_params(pin_sel)   # <--- add this
)

map_pin = (
    fold_chart
      .transform_filter(pin_sel)
      .mark_circle(filled=True, stroke="#000", strokeWidth=1.5)
      .encode(
          longitude=alt.Longitude(COL_LON),
          latitude=alt.Latitude(COL_LAT),
          size=alt.value(200),          # bigger than normal bubbles
          color=alt.value("#ff0000"),   # red highlight
      )
      .transform_filter(filter_expr())
)

if region_sel:
    map_pin = map_pin.add_params(region_sel).transform_filter(region_sel)


if region_sel:
    bubbles_map = bubbles_map.add_params(region_sel).transform_filter(region_sel)

graticule = (
    alt.Chart(alt.graticule())
      .mark_geoshape(stroke="#dfe5ec", strokeWidth=0.5, fill=None)
      .properties(width=FULL_W, height=MAP_H)
)

map_main = (
    alt.layer(world_bg, graticule, bubbles_map, map_pin)
      .project(type="equalEarth")
      .properties(width=FULL_W, height=MAP_H)
)


# ---- Map help (icon + popover) ----
_map_help_sel = alt.selection_point(
    name="map_help", fields=["k"], clear=False, toggle=True, empty="none"
)

# clickable icon (hitbox + glyph) at hard-left middle
_map_icon_hit = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(
          x=alt.value(12-14), x2=alt.value(12+16),
          y=alt.value(int(MAP_H/2)-14), y2=alt.value(int(MAP_H/2)+16)
      )
      .properties(width=FULL_W, height=MAP_H)
      .add_params(_map_help_sel)
)
_map_icon_glyph = (
    alt.Chart(pd.DataFrame({"k":[1], "t":["ⓘ"]}))
      .mark_text(fontSize=16, fontWeight="bold", color="#333")
      .encode(text="t:N", x=alt.value(12), y=alt.value(int(MAP_H/2)))
      .properties(width=FULL_W, height=MAP_H)
)

# popover card
_map_panel_bg = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fill="#eef6ff", stroke="#99bce3", strokeWidth=1)
      .encode(
          x=alt.value(24), x2=alt.value(24+340),
          y=alt.value(60), y2=alt.value(60+148)
      )
      .properties(width=FULL_W, height=MAP_H)
      .transform_filter(_map_help_sel)
)
_map_panel_txt = (
    alt.Chart(pd.DataFrame({
        "k":[1,1,1,1],
        "t":[
            "Map — how to use:",
            "• Legend filters regions (affects all views).",
            "• Click a bubble to pin a country.",
            "• Sliders & Subregion control which bubbles appear."
        ],
        "yy":[60+24+16*i for i in range(4)]
    }))
      .mark_text(align="left", baseline="top", fontSize=12, color="#111")
      .encode(text="t:N", x=alt.value(24+12), y=alt.Y("yy:Q", scale=None))
      .properties(width=FULL_W, height=MAP_H)
      .transform_filter(_map_help_sel)
)
_map_panel_close_hit = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(
          x=alt.value(24+340-28), x2=alt.value(24+340-4),
          y=alt.value(60+4),      y2=alt.value(60+28)
      )
      .properties(width=FULL_W, height=MAP_H)
      .add_params(_map_help_sel)
      .transform_filter(_map_help_sel)
)
_map_panel_close_glyph = (
    alt.Chart(pd.DataFrame({"k":[1], "t":["✕"]}))
      .mark_text(fontSize=12, fontWeight="bold", color="#000")
      .encode(text="t:N", x=alt.value(24+340-14), y=alt.value(60+14))
      .properties(width=FULL_W, height=MAP_H)
      .transform_filter(_map_help_sel)
)

map_block = alt.layer(
    map_main,
    _map_icon_hit, _map_icon_glyph,
    _map_panel_bg, _map_panel_txt, _map_panel_close_hit, _map_panel_close_glyph
).properties(width=FULL_W, height=MAP_H)


# ======= Scatter (left) =======


zero_rule = (
    alt.Chart(pd.DataFrame({"y":[0]}))
      .mark_rule(strokeDash=[4,4], opacity=0.4)
      .encode(y="y:Q")
      .properties(width=COL_W, height=BOT_H)
)

sc_base = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .mark_point(filled=True)
      .encode(
          x=alt.X("xval:Q", title="GDP per capita (k USD, toggle log)"),
          y=alt.Y("y:Q",   title="Selected metric"),
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(50), legend=None),
          color=alt.value("#C0C0C0"),
          opacity=alt.value(0.6),
          shape=alt.value("circle"),
          tooltip=[COL_COUNTRY, COL_REGION, "GDP_per_capita",
                   alt.Tooltip("y:Q", title="Selected metric", format=",.2f")]
      )
      .transform_filter(filter_expr())
      .properties(height=BOT_H, width=COL_W)
      .add_params(brush, pin_sel)
)

sc_brush = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .transform_filter(brush)
      .mark_point(filled=True)
      .encode(
          x="xval:Q", y="y:Q",
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(50), legend=None),
          color=alt.Color(f"{COL_REGION}:N", scale=alt.Scale(scheme="tableau10")) if COL_REGION else alt.value("#4C78A8"),
          shape=alt.Shape(f"{COL_REGION}:N") if COL_REGION else alt.value("circle"),
          tooltip=[COL_COUNTRY, COL_REGION, "GDP_per_capita",
                   alt.Tooltip("y:Q", title="Selected metric", format=",.2f")]
      )
      .transform_filter(filter_expr())
      .properties(height=BOT_H, width=COL_W)
)

sc_pin = (
    fold_chart.transform_filter(pin_sel)
    .transform_filter(VALID_METRIC_FILTER)
      .mark_point(stroke="#000", strokeWidth=1.2, filled=True)
      .encode(
          x="xval:Q", y="y:Q",
          size=alt.Size((POP_CAPPED or COL_POP) if (POP_CAPPED or COL_POP) else alt.value(60), legend=None),
          color=alt.value("#222"),
          shape=alt.value("diamond")
      )
      .transform_filter(filter_expr())
      .properties(height=BOT_H, width=COL_W)
)

if region_sel:
    sc_base  = sc_base.add_params(region_sel).transform_filter(region_sel)
    sc_brush = sc_brush.add_params(region_sel).transform_filter(region_sel)
    sc_pin   = sc_pin.add_params(region_sel).transform_filter(region_sel)

labels = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .transform_filter(brush)
      .transform_filter(region_sel if region_sel else alt.datum)
      .transform_filter(filter_expr())
      .transform_window(r='rank()', sort=[alt.SortField('GDP_pc_k', order='descending')])
      .transform_filter(alt.datum.r <= 3)
      .mark_text(dy=-8, fontSize=10, color="#333")
      .encode(x="xval:Q", y="y:Q", text=f"{COL_COUNTRY}:N")
)

trend = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .transform_filter(brush)
      .transform_filter(region_sel if region_sel else alt.datum)
      .transform_filter(filter_expr())
      .transform_loess(on="xval", loess="y", bandwidth=0.3)
      .mark_line(opacity=0.9)
      .encode(x="xval:Q", y="y:Q", color=alt.value("#555"))
      .properties(height=BOT_H, width=COL_W)
)

r2_label = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .transform_filter(brush)
      .transform_filter(region_sel if region_sel else alt.datum)
      .transform_filter(filter_expr())
      .transform_calculate(
          x="toNumber(datum.xval)", y="toNumber(datum.y)",
          xy="toNumber(datum.xval)*toNumber(datum.y)",
          x2="pow(toNumber(datum.xval),2)", y2="pow(toNumber(datum.y),2)"
      )
      .transform_aggregate(n="count()", sumx="sum(x)", sumy="sum(y)",
                           sumxy="sum(xy)", sumx2="sum(x2)", sumy2="sum(y2)")
      .transform_calculate(
          cov="(datum.sumxy - datum.sumx*datum.sumy/datum.n) / max(1, datum.n-1)",
          varx="(datum.sumx2 - pow(datum.sumx,2)/datum.n) / max(1, datum.n-1)",
          vary="(datum.sumy2 - pow(datum.sumy,2)/datum.n) / max(1, datum.n-1)",
          r="datum.cov / sqrt(max(1e-12, datum.varx*datum.vary))",
          r2="pow(datum.r,2)",
          label="datum.n < 3 ? 'N<3' : 'N: ' + format(datum.n, ',.0f') + ' | R²: ' + format(datum.r2, '.2f')"
      )
      .mark_text(align="left", baseline="top", fontSize=11, color="#333")
      .encode(text="label:N", x=alt.value(8), y=alt.value(14))
      .properties(height=BOT_H, width=COL_W)
)

y_label_text = (
    alt.Chart(pd.DataFrame({"x":[0]}))
      .transform_calculate(t=f"'Y: ' + {metric_param.name}")
      .mark_text(align="left", baseline="bottom", fontSize=11, opacity=0.8)
      .encode(text="t:N", x=alt.value(6), y=alt.value(16))
      .properties(width=COL_W, height=YLBL_H)
)

scatter_caption = (
    alt.Chart(pd.DataFrame({"t":[
        "Drag to brush • Dropdown switches Y metric • Log toggle spreads high-income countries"
    ]}))
      .mark_text(align="left", baseline="top", fontSize=10, opacity=0.75)
      .encode(text="t:N")
      .properties(width=COL_W, height=SC_CAP_H)
)

# ---- Scatter help (icon + popover) ----
_sc_help_sel = alt.selection_point(name="scatter_help", fields=["k"], clear=False, toggle=True, empty="none")

_sc_icon = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(x=alt.value(12-14), x2=alt.value(12+16),
              y=alt.value(int(BOT_H/2)-14), y2=alt.value(int(BOT_H/2)+16))
      .properties(width=COL_W, height=BOT_H)
      .add_params(_sc_help_sel)
) + (
    alt.Chart(pd.DataFrame({"k":[1], "t":["ⓘ"]}))
      .mark_text(fontSize=16, fontWeight="bold", color="#333")
      .encode(text="t:N", x=alt.value(12), y=alt.value(int(BOT_H/2)))
      .properties(width=COL_W, height=BOT_H)
)

_sc_panel_bg = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fill="#eef6ff", stroke="#99bce3", strokeWidth=1)
      .encode(x=alt.value(22), x2=alt.value(22+330),
              y=alt.value(24), y2=alt.value(24+168))
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_sc_help_sel)
)
_sc_panel_txt = (
    alt.Chart(pd.DataFrame({
        "k":[1,1,1,1,1],
        "t":[
            "Scatter — tips:",
            "• Drag to brush; trend & R² use brushed points.",
            "• Y metric via dropdown (Inflation / Debt/GDP / Growth).",
            "• Toggle Log GDP pc for skewed distributions.",
            "• Click a point to pin the country."
        ],
        "yy":[24+24+16*i for i in range(5)]
    }))
      .mark_text(align="left", baseline="top", fontSize=12, color="#111")
      .encode(text="t:N", x=alt.value(22+12), y=alt.Y("yy:Q", scale=None))
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_sc_help_sel)
)
_sc_panel_close_hit = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(x=alt.value(22+330-28), x2=alt.value(22+330-4),
              y=alt.value(24+4),       y2=alt.value(24+28))
      .properties(width=COL_W, height=BOT_H)
      .add_params(_sc_help_sel)
      .transform_filter(_sc_help_sel)
)
_sc_panel_close_g = (
    alt.Chart(pd.DataFrame({"k":[1], "t":["✕"]}))
      .mark_text(fontSize=12, fontWeight="bold", color="#000")
      .encode(text="t:N", x=alt.value(22+330-14), y=alt.value(24+14))
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_sc_help_sel)
)

# core + help layers
sc_core = alt.layer(
    zero_rule, sc_base, sc_brush, sc_pin, trend, labels, r2_label,
    _sc_icon, _sc_panel_bg, _sc_panel_txt, _sc_panel_close_hit, _sc_panel_close_g
)

scatter_block = alt.vconcat(y_label_text, sc_core, scatter_caption, spacing=SC_INNER_SP)


# ======= Ranking (right) =======
# base ranking (Top-20 GDP per capita within current filters/brush)
rank_base = (
    fold_chart
      .transform_filter(VALID_METRIC_FILTER)
      .transform_filter(brush)
      .transform_filter(region_sel if region_sel else alt.datum)
      .transform_filter(filter_expr())
      .transform_window(
          rank='rank()',
          sort=[alt.SortField('GDP_pc_k', order='descending')]
      )
      .transform_filter(alt.datum.rank <= 20)
      .properties(height=BOT_H, width=COL_W)
)



rank_bars = (
    rank_base
      .mark_bar()
      .encode(
          x=alt.X("GDP_pc_k:Q", title="GDP per capita (k USD)"),
          y=alt.Y(f"{COL_COUNTRY}:N", sort='-x', title=None),
          color=(
              alt.Color(f"{COL_REGION}:N", scale=alt.Scale(scheme="tableau10"))
              if COL_REGION else alt.value("#72B7B2")
          ),
          tooltip=[COL_COUNTRY, "GDP_per_capita"] + ([COL_REGION] if COL_REGION else [])
      )
      .add_params(pin_sel)   # <--- add this
)
rank_pin = (
    rank_base
      .transform_filter(pin_sel)
      .mark_bar(fillOpacity=0, stroke="#000", strokeWidth=2)
      .encode(
          x=alt.X("GDP_pc_k:Q"),
          y=alt.Y(f"{COL_COUNTRY}:N", sort='-x')
      )
)


rank_labels = (
    rank_base
      .mark_text(align="left", dx=4, fontSize=10, color="#333")
      .encode(
          x=alt.X("GDP_pc_k:Q"),
          y=alt.Y(f"{COL_COUNTRY}:N", sort='-x'),
          text=alt.Text("GDP_pc_k:Q", format=",.1f")
      )
)


# ---- Ranking help (icon + popover) ----
_rank_help_sel = alt.selection_point(
    name="rank_help", fields=["k"], clear=False, toggle=True, empty="none"
)

# icon at far right middle
_rank_icon_hit = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(
          x=alt.value(COL_W-8-14), x2=alt.value(COL_W-8+16),
          y=alt.value(int(BOT_H/2)-14), y2=alt.value(int(BOT_H/2)+16)
      )
      .properties(width=COL_W, height=BOT_H)
      .add_params(_rank_help_sel)
)
_rank_icon_glyph = (
    alt.Chart(pd.DataFrame({"k":[1], "t":["ⓘ"]}))
      .mark_text(fontSize=16, fontWeight="bold", color="#333")
      .encode(text="t:N",
              x=alt.value(COL_W-8),
              y=alt.value(int(BOT_H/2)))
      .properties(width=COL_W, height=BOT_H)
)

# popover card (top-right)
_rank_panel_bg = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fill="#eef6ff", stroke="#99bce3", strokeWidth=1)
      .encode(
          x=alt.value(COL_W-340-16), x2=alt.value(COL_W-16),
          y=alt.value(24),           y2=alt.value(24+132)
      )
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_rank_help_sel)
)
_rank_panel_txt = (
    alt.Chart(pd.DataFrame({
        "k":[1,1,1],
        "t":[
            "Ranking — tips:",
            "• Shows Top-20 GDP per capita under current filters/brush.",
            "• Brush the scatter to change which countries appear."
        ],
        "yy":[24+24+16*i for i in range(3)]
    }))
      .mark_text(align="left", baseline="top", fontSize=12, color="#111")
      .encode(text="t:N",
              x=alt.value(COL_W-340-16+12),
              y=alt.Y("yy:Q", scale=None))
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_rank_help_sel)
)
_rank_panel_close_hit = (
    alt.Chart(pd.DataFrame({"k":[1]}))
      .mark_rect(fillOpacity=0.001)
      .encode(
          x=alt.value(COL_W-16-28), x2=alt.value(COL_W-16-4),
          y=alt.value(24+4),        y2=alt.value(24+28)
      )
      .properties(width=COL_W, height=BOT_H)
      .add_params(_rank_help_sel)
      .transform_filter(_rank_help_sel)
)
_rank_panel_close_glyph = (
    alt.Chart(pd.DataFrame({"k":[1], "t":["✕"]}))
      .mark_text(fontSize=12, fontWeight="bold", color="#000")
      .encode(text="t:N",
              x=alt.value(COL_W-16-14),
              y=alt.value(24+14))
      .properties(width=COL_W, height=BOT_H)
      .transform_filter(_rank_help_sel)
)

rank_core = alt.layer(
    rank_bars, rank_labels, rank_pin,
    _rank_icon_hit, _rank_icon_glyph,
    _rank_panel_bg, _rank_panel_txt, _rank_panel_close_hit, _rank_panel_close_glyph
).properties(width=COL_W, height=BOT_H)


rank_caption = (
    alt.Chart(pd.DataFrame({"t":["Top-20 GDP per capita within current filters/brush"]}))
      .mark_text(align="right", baseline="top", fontSize=10, opacity=0.75)
      .encode(text="t:N")
      .properties(width=COL_W, height=SC_CAP_H)
)

rank_block = alt.vconcat(rank_core, rank_caption, spacing=SC_INNER_SP)


# ======= Layout =======
bottom_row = alt.hconcat(scatter_block, rank_block, spacing=COL_SPACING).resolve_scale(color='independent', shape='independent')

dashboard = alt.vconcat(
    title,
    subtitle,
    kpi_row,
    map_block,
    bottom_row,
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

# >>> Declare ALL params at the TOP-LEVEL so the UI renders once at the top
dashboard = dashboard.add_params(
    tips_param, metric_param, log_sel, subregion_param,
    gdp_min, pop_min, hide_tiny, reset_toggle,
    *([infl_min] if "Inflation" in wdf.columns else []),
    *([debt_min] if "Debt/GDP" in wdf.columns else [])
)




# Save
os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
dashboard.save(
    OUT_HTML,
    embed_options={
        "actions": {"export": True, "source": False, "compiled": False, "editor": False},
        "renderer": "canvas",
        "scaleFactor": 1
    }
)
print(f"[ok] wrote: {OUT_HTML}")
