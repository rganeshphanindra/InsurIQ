import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd

from data.db import (
    get_pif_trend, get_retention_by_year, get_churn_loss_ratio,
    get_premium_by_lob, get_available_years, get_available_lines,
    get_available_states,
)
from components.filters import build_filters
from components.cards import chart_card
from components.theme import (
    BRAND, BRAND_DK, WARNING, DANGER, INFO, PURPLE, DARK, MUTED,
    CARD_BG, GRID, CHART_LAYOUT, LOB_COLORS, CHART_H, CARD_STYLE
)

dash.register_page(__name__, path="/portfolio", name="Portfolio", order=6)

def parse_filters(years, lobs, states):
    y = list(years)  if years  else get_available_years()
    l = list(lobs)   if lobs   else get_available_lines()
    s = list(states) if states else get_available_states()
    return y, l, s

def get_premium_col(df):
    for col in ["premium", "written_premium"]:
        if col in df.columns:
            return col
    return df.columns[1]

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters("port"),

    dbc.Row(id="port-kpis", className="g-3 mb-3"),

    dbc.Row([
        chart_card("Policies in Force (PIF) Trend", "port-pif",       width=7),
        chart_card("Retention Rate by Year",         "port-retention", width=5),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Churn Rate vs Loss Ratio by LOB", "port-churn-scatter", width=6),
        chart_card("Premium Mix by Line of Business",  "port-lob-mix",       width=6),
    ], className="g-3"),

], style=PAD)


@callback(
    Output("port-kpis",          "children"),
    Output("port-pif",           "figure"),
    Output("port-retention",     "figure"),
    Output("port-churn-scatter", "figure"),
    Output("port-lob-mix",       "figure"),
    Input("port-filter-year",    "value"),
    Input("port-filter-lob",     "value"),
    Input("port-filter-state",   "value"),
)
def update_portfolio(years, lobs, states):
    y, l, s = parse_filters(years, lobs, states)

    pif_df   = get_pif_trend(y, l, s)
    ret_df   = get_retention_by_year(y, l, s)
    churn_df = get_churn_loss_ratio(y, l, s)
    lob_df   = get_premium_by_lob(y, l, s)

    pcol = get_premium_col(lob_df) if not lob_df.empty else "premium"

    empty = go.Figure()
    empty.update_layout(**CHART_LAYOUT)

    total_pif     = int(pif_df["pif"].sum())        if not pif_df.empty   else 0
    avg_retention = ret_df["retention_rate"].mean() if not ret_df.empty   else 0
    avg_churn     = churn_df["churn_rate"].mean()   if not churn_df.empty else 0
    total_premium = lob_df[pcol].sum()              if not lob_df.empty   else 0

    def _kpi(title, value, sub, color, icon):
        return dbc.Col(
            html.Div([
                html.Div([
                    html.Div(
                        html.I(className=f"bi {icon}", style={"fontSize": "16px", "color": "white"}),
                        style={
                            "width": "40px", "height": "40px", "borderRadius": "10px",
                            "background": f"linear-gradient(135deg, {color}, {color}bb)",
                            "display": "flex", "alignItems": "center",
                            "justifyContent": "center", "flexShrink": "0",
                            "boxShadow": f"0 4px 10px {color}40",
                        },
                    ),
                    html.Div([
                        html.Div(title, style={
                            "fontSize": "10px", "fontWeight": "600", "color": MUTED,
                            "textTransform": "uppercase", "letterSpacing": "0.5px", "marginBottom": "3px",
                        }),
                        html.Div(value, style={
                            "fontSize": "22px", "fontWeight": "800", "color": DARK,
                            "lineHeight": "1.1", "letterSpacing": "-0.5px",
                        }),
                        html.Div(sub, style={"fontSize": "11px", "color": MUTED, "marginTop": "3px"}),
                    ], style={"marginLeft": "12px", "flex": "1"}),
                ], style={"display": "flex", "alignItems": "center"}),
                html.Div(style={
                    "height": "3px",
                    "background": f"linear-gradient(90deg, {color}, transparent)",
                    "borderRadius": "2px", "marginTop": "16px",
                }),
            ], style={**CARD_STYLE, "padding": "18px 20px"}),
            width=3,
        )

    ret_c = WARNING if avg_retention < 0.80 else BRAND
    churn_c = DANGER if avg_churn > 0.20 else BRAND

    kpis = [
        _kpi("Total Policies in Force", f"{total_pif:,}",             "across all years",     BRAND,   "bi-file-earmark-check"),
        _kpi("Avg Retention Rate",      f"{avg_retention*100:.1f}%",  "year over year",       ret_c,   "bi-arrow-repeat"),
        _kpi("Avg Churn Rate",          f"{avg_churn*100:.1f}%",      "policies not renewed", churn_c, "bi-person-dash"),
        _kpi("Total Written Premium",   f"${total_premium/1e6:.1f}M", "selected filters",     BRAND,   "bi-cash-stack"),
    ]

    # ── PIF trend ────────────────────────────────────────────────────────────
    if pif_df.empty:
        pif_fig = empty
    else:
        pif_fig = go.Figure()
        pif_fig.add_trace(go.Scatter(
            x         = pif_df["year"],
            y         = pif_df["pif"],
            mode      = "lines+markers",
            line      = dict(color=BRAND, width=2.5),
            marker    = dict(size=7, color=BRAND),
            fill      = "tozeroy",
            fillcolor = "rgba(0,179,134,0.08)",
            hovertemplate = "Year: %{x}<br>PIF: %{y:,}<extra></extra>",
        ))
        pif_fig.update_layout(
            **CHART_LAYOUT,
            xaxis = dict(title="Year",             gridcolor=GRID, zeroline=False),
            yaxis = dict(title="Policies in Force", gridcolor=GRID, zeroline=False),
        )

    # ── retention bar ────────────────────────────────────────────────────────
    if ret_df.empty:
        ret_fig = empty
    else:
        bar_colors = [BRAND if r >= 0.80 else (WARNING if r >= 0.70 else DANGER)
                      for r in ret_df["retention_rate"]]
        ret_fig = go.Figure(go.Bar(
            x             = ret_df["year"],
            y             = ret_df["retention_rate"] * 100,
            marker_color  = bar_colors,
            hovertemplate = "Year: %{x}<br>Retention: %{y:.1f}%<extra></extra>",
        ))
        ret_fig.add_hline(y=80, line_dash="dash", line_color=WARNING, opacity=0.7,
                          annotation_text="80% target", annotation_font_size=10)
        ret_fig.update_layout(
            **CHART_LAYOUT,
            xaxis  = dict(title="Year",            gridcolor=GRID),
            yaxis  = dict(title="Retention Rate %", gridcolor=GRID, zeroline=False, range=[0, 105]),
            bargap = 0.35,
        )

    # ── churn scatter ────────────────────────────────────────────────────────
    if churn_df.empty:
        churn_fig = empty
    else:
        churn_fig = go.Figure()
        for _, row in churn_df.iterrows():
            lob   = row.get("line_of_business", "Unknown")
            color = LOB_COLORS.get(lob, BRAND)
            churn_fig.add_trace(go.Scatter(
                x            = [row["churn_rate"] * 100],
                y            = [row["loss_ratio"] * 100],
                mode         = "markers+text",
                name         = lob,
                text         = [lob],
                textposition = "top center",
                textfont     = dict(size=10),
                marker       = dict(size=14, color=color, line=dict(width=1.5, color="white")),
                hovertemplate = f"<b>{lob}</b><br>Churn: %{{x:.1f}}%<br>Loss Ratio: %{{y:.1f}}%<extra></extra>",
            ))
        churn_fig.update_layout(
            **CHART_LAYOUT,
            showlegend = False,
            xaxis = dict(title="Churn Rate %", gridcolor=GRID, zeroline=False),
            yaxis = dict(title="Loss Ratio %",  gridcolor=GRID, zeroline=False),
        )
        churn_fig.add_hline(y=75, line_dash="dash", line_color=WARNING, opacity=0.5)
        churn_fig.add_vline(x=20, line_dash="dash", line_color=DANGER,  opacity=0.5)

    # ── LOB mix donut ────────────────────────────────────────────────────────
    if lob_df.empty:
        mix_fig = empty
    else:
        mix_fig = go.Figure(go.Pie(
            labels        = lob_df["line_of_business"],
            values        = lob_df[pcol],
            hole          = 0.55,
            marker_colors = [LOB_COLORS.get(lb, BRAND) for lb in lob_df["line_of_business"]],
            textinfo      = "label+percent",
            textfont      = dict(size=11),
            hovertemplate = "<b>%{label}</b><br>Premium: $%{value:,.0f}<br>Share: %{percent}<extra></extra>",
        ))
        mix_fig.update_layout(
            **CHART_LAYOUT,
            showlegend  = False,
            annotations = [dict(text="Premium", x=0.5, y=0.5, font_size=13, showarrow=False, font_color=DARK)],
        )

    return kpis, pif_fig, ret_fig, churn_fig, mix_fig
