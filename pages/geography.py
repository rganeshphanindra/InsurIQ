import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

from data.db import get_state_metrics, get_top_states, get_available_years, get_available_lines, get_available_states
from components.filters import build_filters
from components.cards import chart_card, content_card
from components.theme import (
    BRAND, BRAND_DK, WARNING, DANGER, INFO, PURPLE, DARK, MUTED,
    CARD_BG, GRID, CHART_LAYOUT, LOB_COLORS, CHART_H, CARD_STYLE,
    TABLE_HEADER, TABLE_CELL
)

dash.register_page(__name__, path="/geography", name="Geography", order=4)

# ── helpers ──────────────────────────────────────────────────────────────────

def parse_filters(years, lobs, states):
    y = list(years) if years else get_available_years()
    l = list(lobs)  if lobs  else get_available_lines()
    s = list(states) if states else get_available_states()
    return y, l, s


def lr_color(val):
    if val is None:
        return MUTED
    if val < 0.60:
        return BRAND
    if val < 0.75:
        return WARNING
    return DANGER


# ── layout ───────────────────────────────────────────────────────────────────

PAD = {"padding": "28px"}

def _geo_card(title, child, subtitle=None):
    """Inline card for geography's non-standard content (maps, rank lists)."""
    return html.Div([
        html.Div(style={
            "height": "3px",
            "background": f"linear-gradient(90deg, {BRAND}, transparent)",
            "borderRadius": "2px",
            "marginBottom": "14px",
        }),
        html.P(title, style={
            "fontSize": "13px", "fontWeight": "700", "color": DARK,
            "marginBottom": "2px" if subtitle else "12px", "marginTop": "0",
        }),
        html.P(subtitle, style={
            "fontSize": "11px", "color": MUTED,
            "marginBottom": "12px", "marginTop": "0",
        }) if subtitle else None,
        child,
    ], style={**CARD_STYLE})


layout = html.Div([
    build_filters("geo"),

    dbc.Row([
        dbc.Col(_geo_card(
            "Loss Ratio by State",
            dcc.Loading(dcc.Graph(id="geo-choropleth", config={"displayModeBar": False},
                                  style={"height": "400px"}), type="circle", color=BRAND),
            subtitle="Choropleth heatmap across all 50 states",
        ), width=8),

        dbc.Col([
            _geo_card("Top 5 States", html.Div(id="geo-top5"), subtitle="Lowest loss ratio"),
            html.Div(style={"height": "16px"}),
            _geo_card("Bottom 5 States", html.Div(id="geo-bot5"), subtitle="Highest loss ratio"),
        ], width=4),
    ], className="g-3 mb-3"),

    dbc.Row([
        dbc.Col(_geo_card(
            "Premium vs Loss Ratio Bubble",
            dcc.Loading(dcc.Graph(id="geo-bubble", config={"displayModeBar": False},
                                  style={"height": f"{CHART_H}px"}), type="circle", color=BRAND),
            subtitle="Bubble size = written premium",
        ), width=6),

        dbc.Col(_geo_card(
            "State Metrics Table",
            html.Div(id="geo-table", style={"overflowY": "auto", "maxHeight": "320px"}),
        ), width=6),
    ], className="g-3"),

], style=PAD)


# ── callbacks ────────────────────────────────────────────────────────────────

@callback(
    Output("geo-choropleth", "figure"),
    Output("geo-top5",       "children"),
    Output("geo-bot5",       "children"),
    Output("geo-bubble",     "figure"),
    Output("geo-table",      "children"),
    Input("geo-filter-year",  "value"),
    Input("geo-filter-lob",   "value"),
    Input("geo-filter-state", "value"),
)
def update_geo(years, lobs, states):
    y, l, s = parse_filters(years, lobs, states)
    df = get_state_metrics(y, l, s)

    if df.empty:
        empty = go.Figure()
        empty.update_layout(**CHART_LAYOUT, title="No data")
        msg = html.P("No data", className="text-muted small")
        return empty, msg, msg, empty, msg

    df["loss_ratio"]     = (df["incurred"] / df["premium"]).round(4)
    df["loss_ratio_pct"] = (df["loss_ratio"] * 100).round(1)
    df["premium_m"]      = (df["premium"] / 1e6).round(2)

    # ── choropleth ──────────────────────────────────────────────────────────
    choro = go.Figure(go.Choropleth(
        locations    = df["state"],
        z            = df["loss_ratio_pct"],
        locationmode = "USA-states",
        colorscale   = [
            [0.0,  "#d1fae5"],
            [0.45, BRAND],
            [0.70, WARNING],
            [1.0,  DANGER],
        ],
        zmin         = df["loss_ratio_pct"].min(),
        zmax         = df["loss_ratio_pct"].max(),
        colorbar     = dict(title="Loss Ratio %", ticksuffix="%", len=0.75),
        hovertemplate=(
            "<b>%{location}</b><br>"
            "Loss Ratio: %{z:.1f}%<extra></extra>"
        ),
    ))
    choro.update_layout(
        **CHART_LAYOUT,
        geo=dict(
            scope        = "usa",
            showlakes    = False,
            bgcolor      = CARD_BG,
            lakecolor    = CARD_BG,
            landcolor    = "#f8fafc",
            subunitcolor = "white",
        ),
    )

    # ── top5 / bottom5 ──────────────────────────────────────────────────────
    srt = df.sort_values("loss_ratio")
    top5  = srt.head(5)
    bot5  = srt.tail(5).iloc[::-1]

    def rank_cards(frame, good=True):
        cards = []
        for _, row in frame.iterrows():
            color = BRAND if good else DANGER
            cards.append(
                dbc.Row([
                    dbc.Col(html.Span(row["state"], className="fw-semibold small"), width=3),
                    dbc.Col(
                        dbc.Progress(
                            value = min(row["loss_ratio_pct"], 120),
                            max   = 120,
                            style = {"height": "8px", "borderRadius": "4px"},
                            color = "success" if good else "danger",
                        ),
                        width=6,
                        className="d-flex align-items-center",
                    ),
                    dbc.Col(
                        html.Span(
                            f"{row['loss_ratio_pct']:.1f}%",
                            style={"color": color, "fontWeight": "600"},
                            className="small",
                        ),
                        width=3,
                        className="text-end",
                    ),
                ], className="mb-2 align-items-center")
            )
        return cards

    # ── bubble chart ────────────────────────────────────────────────────────
    bubble = go.Figure(go.Scatter(
        x    = df["premium_m"],
        y    = df["loss_ratio_pct"],
        mode = "markers+text",
        text = df["state"],
        textposition = "top center",
        textfont     = dict(size=9, color=DARK),
        marker = dict(
            size  = df["premium_m"],
            sizemode  = "area",
            sizeref   = 2.0 * df["premium_m"].max() / (40.0 ** 2),
            sizemin   = 6,
            color     = df["loss_ratio_pct"],
            colorscale = [
                [0.0, "#d1fae5"],
                [0.5, BRAND],
                [1.0, DANGER],
            ],
            showscale = False,
            line      = dict(width=1, color="white"),
        ),
        hovertemplate = (
            "<b>%{text}</b><br>"
            "Premium: $%{x:.2f}M<br>"
            "Loss Ratio: %{y:.1f}%<extra></extra>"
        ),
    ))
    bubble.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Written Premium ($M)", gridcolor=GRID, zeroline=False),
        yaxis=dict(title="Loss Ratio %",          gridcolor=GRID, zeroline=False),
    )
    bubble.add_hline(y=75, line_dash="dash", line_color=WARNING, opacity=0.6,
                     annotation_text="75% threshold", annotation_font_size=10)

    # ── table ───────────────────────────────────────────────────────────────
    tdf = df[["state", "premium_m", "incurred", "claim_count", "loss_ratio_pct"]].copy()
    tdf["incurred_m"]    = (tdf["incurred"] / 1e6).round(2)
    tdf["loss_ratio_pct"] = tdf["loss_ratio_pct"].map(lambda x: f"{x:.1f}%")
    tdf = tdf.sort_values("loss_ratio_pct", ascending=False)

    header_style = TABLE_HEADER
    cell_style   = TABLE_CELL

    rows = []
    for _, row in tdf.iterrows():
        lr_val = float(row["loss_ratio_pct"].replace("%",""))
        col    = BRAND if lr_val < 60 else (WARNING if lr_val < 75 else DANGER)
        rows.append(html.Tr([
            html.Td(row["state"],                      style=cell_style),
            html.Td(f"${row['premium_m']:.2f}M",       style=cell_style),
            html.Td(f"${row['incurred_m']:.2f}M",      style=cell_style),
            html.Td(f"{int(row['claim_count'])}",      style=cell_style),
            html.Td(
                html.Span(row["loss_ratio_pct"], style={"color": col, "fontWeight": "600"}),
                style=cell_style
            ),
        ]))

    table = html.Table([
        html.Thead(html.Tr([
            html.Th("State",       style=header_style),
            html.Th("Premium",     style=header_style),
            html.Th("Incurred",    style=header_style),
            html.Th("Claims",      style=header_style),
            html.Th("Loss Ratio",  style=header_style),
        ])),
        html.Tbody(rows),
    ], style={"width": "100%", "borderCollapse": "collapse"})

    return choro, rank_cards(top5, good=True), rank_cards(bot5, good=False), bubble, table