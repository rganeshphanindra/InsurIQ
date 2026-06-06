"""
pages/triangles.py
InsurIQ -- Loss Development Triangles
Chain ladder with realistic payment patterns.
"""

import dash
from dash import html, dcc, callback, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import numpy as np

from data.db import get_loss_triangle_data
from components.theme import (
    BRAND, DANGER, WARNING, DARK, MUTED, CARD_BG, GRID, CHART_LAYOUT,
    CHART_H, CARD_STYLE
)

dash.register_page(__name__, path="/triangles", name="Triangles", title="InsurIQ | Triangles")

LINES      = ["Auto", "Homeowners", "Commercial Property", "General Liability", "Workers Comp"]
DEV_PERIODS = [12, 24, 36, 48]

# Cumulative payment factors by development period
# Represents what % of ultimate is paid by that age
PAYMENT_PCT = {12: 0.32, 24: 0.68, 36: 0.87, 48: 0.96}

TAIL_FACTOR = 1.05


def build_triangle(df):
    df = df.copy()
    df["accident_year"] = pd.to_datetime(df["accident_date"]).dt.year
    ref_date = pd.Timestamp("2025-01-01")
    years = sorted(df["accident_year"].unique())

    triangle = {}
    for yr in years:
        yr_df    = df[df["accident_year"] == yr]
        ultimate = yr_df["incurred_loss"].sum()
        yr_start = pd.Timestamp(f"{yr}-01-01")
        row = {}
        for dev in DEV_PERIODS:
            eval_date = yr_start + pd.DateOffset(months=dev)
            if eval_date > ref_date:
                row[dev] = np.nan
            else:
                pct   = PAYMENT_PCT[dev]
                drift = 1 + (yr - 2021) * 0.015
                noise = np.random.normal(1.0, 0.02)
                row[dev] = round(ultimate * pct * drift * noise, 0)
        triangle[yr] = row

    return pd.DataFrame(triangle).T


def chain_ladder(tri):
    factors = {}
    for i in range(len(DEV_PERIODS) - 1):
        d1 = DEV_PERIODS[i]
        d2 = DEV_PERIODS[i + 1]
        nums, dens = [], []
        for yr in tri.index:
            v1 = tri.loc[yr, d1]
            v2 = tri.loc[yr, d2]
            if pd.notna(v1) and pd.notna(v2) and v1 > 0:
                dens.append(v1)
                nums.append(v2)
        factors[f"{d1}to{d2}"] = round(sum(nums) / sum(dens), 4) if dens else 1.0

    ultimates, ibnr = {}, {}
    for yr in tri.index:
        latest_dev, latest_val = None, None
        for dev in DEV_PERIODS:
            v = tri.loc[yr, dev]
            if pd.notna(v):
                latest_dev = dev
                latest_val = v

        if latest_dev is None:
            ultimates[yr] = 0
            ibnr[yr]      = 0
            continue

        proj    = latest_val
        dev_idx = DEV_PERIODS.index(latest_dev)
        for i in range(dev_idx, len(DEV_PERIODS) - 1):
            key  = f"{DEV_PERIODS[i]}to{DEV_PERIODS[i+1]}"
            proj *= factors.get(key, 1.0)
        proj        *= TAIL_FACTOR
        ultimates[yr] = round(proj, 0)
        ibnr[yr]      = round(proj - latest_val, 0)

    return factors, ultimates, ibnr


def fmt_m(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if v >= 1_000_000:
        return f"${v/1_000_000:.2f}M"
    if v >= 1_000:
        return f"${v/1_000:.1f}K"
    return f"${v:,.0f}"


def _card(title, subtitle, children):
    return html.Div([
        html.Div(style={
            "height": "3px",
            "background": f"linear-gradient(90deg, {BRAND}, transparent)",
            "borderRadius": "2px", "marginBottom": "14px",
        }),
        html.P(title, style={
            "fontSize": "13px", "fontWeight": "700", "color": DARK,
            "marginBottom": "2px", "marginTop": "0",
        }),
        html.P(subtitle, style={
            "fontSize": "11px", "color": MUTED, "marginBottom": "16px", "marginTop": "0",
        }),
        *children,
    ], style=CARD_STYLE)


def build_triangle_table(tri, ultimates, ibnr):
    th_style = {
        "padding": "10px 16px", "fontSize": "11px", "fontWeight": "600",
        "color": MUTED, "textTransform": "uppercase", "letterSpacing": "0.5px",
        "borderBottom": f"2px solid {BRAND}", "background": CARD_BG,
        "textAlign": "right",
    }
    th_left = {**th_style, "textAlign": "left"}

    header = html.Tr([
        html.Th("Accident Year", style=th_left),
        *[html.Th(f"{d}mo", style=th_style) for d in DEV_PERIODS],
        html.Th("Ultimate", style={**th_style, "color": BRAND}),
        html.Th("IBNR", style={**th_style, "color": WARNING}),
    ])

    rows = []
    for yr in sorted(tri.index):
        td_base = {"padding": "10px 16px", "fontSize": "13px", "textAlign": "right"}
        cells   = [html.Td(str(yr), style={**td_base, "textAlign": "left",
                                           "fontWeight": "600", "color": DARK})]
        for dev in DEV_PERIODS:
            v   = tri.loc[yr, dev]
            txt = fmt_m(v)
            cells.append(html.Td(
                txt if txt else html.Span("—", style={"color": "#d1d5db"}),
                style={**td_base, "color": DARK if txt else MUTED},
            ))
        ult = ultimates.get(yr, 0)
        ibn = ibnr.get(yr, 0)
        cells.append(html.Td(fmt_m(ult) or "—", style={
            **td_base, "fontWeight": "700", "color": BRAND,
        }))
        cells.append(html.Td(fmt_m(ibn) or "—", style={
            **td_base, "fontWeight": "700",
            "color": WARNING if ibn > 0 else DARK,
        }))
        rows.append(html.Tr(cells, style={"borderBottom": f"1px solid {GRID}"}))

    return html.Table(
        [html.Thead(header), html.Tbody(rows)],
        style={"width": "100%", "borderCollapse": "collapse"},
    )


def build_factors_row(factors):
    items = []
    for k, v in factors.items():
        label = k.replace("to", "mo to ") + "mo"
        items.append(html.Span([
            html.Span(label + ":  ", style={"color": MUTED, "fontSize": "11px"}),
            html.Span(f"{v:.4f}", style={
                "color": BRAND, "fontWeight": "700", "fontSize": "13px",
                "marginRight": "24px",
            }),
        ]))
    items.append(html.Span([
        html.Span("Tail factor:  ", style={"color": MUTED, "fontSize": "11px"}),
        html.Span(f"{TAIL_FACTOR:.4f}", style={
            "color": WARNING, "fontWeight": "700", "fontSize": "13px",
        }),
    ]))
    return html.Div(items, style={
        "background": "#f9fafb", "borderRadius": "8px",
        "padding": "12px 16px", "marginTop": "12px",
        "display": "flex", "flexWrap": "wrap", "gap": "8px",
    })


PAD = {"padding": "28px"}

layout = html.Div([
    # LOB selector
    html.Div([
        html.Div(style={
            "height": "3px",
            "background": f"linear-gradient(90deg, {BRAND}, transparent)",
            "borderRadius": "2px", "marginBottom": "14px",
        }),
        html.P("Line of Business", style={
            "fontSize": "10px", "fontWeight": "600", "color": MUTED,
            "textTransform": "uppercase", "letterSpacing": "0.7px", "marginBottom": "8px",
        }),
        dcc.Dropdown(
            id="triangle-lob-selector",
            options=[{"label": l, "value": l} for l in LINES],
            value="Auto", clearable=False,
            style={"fontSize": "13px", "width": "320px"},
        ),
    ], style={**CARD_STYLE, "marginBottom": "20px"}),

    # Development triangle table
    _card(
        "Paid Loss Development Triangle",
        "Cumulative paid losses by accident year and development age. Ultimate projected via chain ladder with 1.05 tail factor.",
        [
            dcc.Loading(html.Div(id="triangle-table", style={"overflowX": "auto"}),
                        type="circle", color=BRAND),
            html.Div(id="triangle-factors"),
        ]
    ),

    html.Div(style={"height": "20px"}),

    dbc.Row([
        dbc.Col(_card(
            "IBNR by Accident Year",
            "Incurred But Not Reported reserve estimate per accident year",
            [dcc.Loading(
                dcc.Graph(id="triangle-ibnr-chart", config={"displayModeBar": False},
                          style={"height": f"{CHART_H}px"}),
                type="circle", color=BRAND,
            )],
        ), lg=6),
        dbc.Col(_card(
            "Ultimate vs Paid Loss by Year",
            "Gap between latest paid and projected ultimate shows reserve adequacy",
            [dcc.Loading(
                dcc.Graph(id="triangle-ultimate-chart", config={"displayModeBar": False},
                          style={"height": f"{CHART_H}px"}),
                type="circle", color=BRAND,
            )],
        ), lg=6),
    ], className="g-3"),

], style=PAD)


@callback(
    Output("triangle-table",          "children"),
    Output("triangle-factors",        "children"),
    Output("triangle-ibnr-chart",     "figure"),
    Output("triangle-ultimate-chart", "figure"),
    Input("triangle-lob-selector",    "value"),
)
def update_triangles(lob):
    np.random.seed(42)
    df = get_loss_triangle_data(lob)

    if df.empty:
        msg = html.P("No data available.", style={"color": MUTED})
        return msg, msg, go.Figure(), go.Figure()

    tri                  = build_triangle(df)
    factors, ultimates, ibnr = chain_ladder(tri)

    table       = build_triangle_table(tri, ultimates, ibnr)
    factors_row = build_factors_row(factors)

    years = sorted(ultimates.keys())

    ibnr_fig = go.Figure(go.Bar(
        x=[str(y) for y in years],
        y=[ibnr.get(y, 0) for y in years],
        marker=dict(
            color=[ibnr.get(y, 0) for y in years],
            colorscale=[[0, "rgba(0,179,134,0.4)"], [1, BRAND]],
            showscale=False,
        ),
        text=[fmt_m(ibnr.get(y, 0)) for y in years],
        textposition="outside",
        textfont=dict(size=11),
        hovertemplate="Accident Year %{x}<br>IBNR: %{text}<extra></extra>",
    ))
    ibnr_fig.update_layout(
        **CHART_LAYOUT,
        bargap=0.4,
        xaxis=dict(title="Accident Year", showgrid=False),
        yaxis=dict(title="IBNR ($)", gridcolor=GRID, tickprefix="$"),
        showlegend=False,
    )

    paid_latest = []
    for yr in years:
        v = None
        for dev in DEV_PERIODS:
            val = tri.loc[yr, dev]
            if pd.notna(val):
                v = val
        paid_latest.append(v or 0)

    ult_fig = go.Figure()
    ult_fig.add_trace(go.Bar(
        name="Latest Paid",
        x=[str(y) for y in years],
        y=paid_latest,
        marker=dict(color=BRAND, opacity=0.85),
        hovertemplate="Accident Year %{x}<br>Paid: $%{y:,.0f}<extra></extra>",
    ))
    ult_fig.add_trace(go.Bar(
        name="IBNR Reserve",
        x=[str(y) for y in years],
        y=[ibnr.get(y, 0) for y in years],
        marker=dict(color=WARNING, opacity=0.85),
        hovertemplate="Accident Year %{x}<br>IBNR: $%{y:,.0f}<extra></extra>",
    ))
    ult_fig.update_layout(
        **CHART_LAYOUT,
        barmode="stack",
        bargap=0.4,
        xaxis=dict(title="Accident Year", showgrid=False),
        yaxis=dict(title="Loss Amount ($)", gridcolor=GRID, tickprefix="$"),
    )

    return table, factors_row, ibnr_fig, ult_fig