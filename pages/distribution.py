import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd

from data.db import (
    get_channel_performance, get_agency_leaderboard,
    get_available_years, get_available_lines, get_available_states
)
from components.filters import build_filters
from components.cards import chart_card, content_card
from components.theme import (
    BRAND, BRAND_DK, WARNING, DANGER, INFO, PURPLE, DARK, MUTED,
    CARD_BG, GRID, CHART_LAYOUT, LOB_COLORS, CHART_H, CARD_STYLE,
    TABLE_HEADER, TABLE_CELL
)

dash.register_page(__name__, path="/distribution", name="Distribution", order=5)

# ── helpers ──────────────────────────────────────────────────────────────────

def parse_filters(years, lobs, states):
    y = list(years)  if years  else get_available_years()
    l = list(lobs)   if lobs   else get_available_lines()
    s = list(states) if states else get_available_states()
    return y, l, s


CHANNEL_COLORS = {
    "Agent":    BRAND,
    "Broker":   INFO,
    "Direct":   PURPLE,
    "Online":   WARNING,
}

# ── layout ───────────────────────────────────────────────────────────────────

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters("dist"),

    dbc.Row(id="dist-channel-kpis", className="g-3 mb-3"),

    dbc.Row([
        chart_card("Written Premium by Channel", "dist-premium-bar", width=6),
        chart_card("Loss Ratio by Channel",       "dist-lr-bar",       width=6),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Channel Mix (Policies)",           "dist-mix-donut",      width=4),
        chart_card("Avg Premium per Policy by Channel","dist-avg-premium",    width=4),
        chart_card("Combined Ratio by Channel",        "dist-combined-ratio", width=4),
    ], className="g-3 mb-3"),

    dbc.Row([
        content_card("Agency Leaderboard (Top 20)", "dist-agency-table",
                     subtitle="Ranked by written premium", width=12, max_height=380),
    ], className="g-3"),

], style=PAD)


# ── callbacks ────────────────────────────────────────────────────────────────

@callback(
    Output("dist-channel-kpis",    "children"),
    Output("dist-premium-bar",     "figure"),
    Output("dist-lr-bar",          "figure"),
    Output("dist-mix-donut",       "figure"),
    Output("dist-avg-premium",     "figure"),
    Output("dist-combined-ratio",  "figure"),
    Output("dist-agency-table",    "children"),
    Input("dist-filter-year",      "value"),
    Input("dist-filter-lob",       "value"),
    Input("dist-filter-state",     "value"),
)
def update_dist(years, lobs, states):
    y, l, s = parse_filters(years, lobs, states)
    df  = get_channel_performance(y, l, s)
    adf = get_agency_leaderboard(y, l, s)

    empty = go.Figure()
    empty.update_layout(**CHART_LAYOUT)

    if df.empty:
        msg = html.P("No data", className="text-muted small")
        return [], empty, empty, empty, empty, empty, msg

    df["loss_ratio"]     = df["incurred"] / df["premium"]
    df["avg_premium"]    = df["premium"]  / df["policy_count"]
    df["combined_ratio"] = df["loss_ratio"] + (df.get("expense_ratio", pd.Series([0.28]*len(df))).fillna(0.28))
    df["color"]          = df["channel"].map(lambda c: CHANNEL_COLORS.get(c, BRAND))

    # ── KPI strip ───────────────────────────────────────────────────────────
    kpi_cards = []
    for _, row in df.iterrows():
        lr    = row["loss_ratio"]
        ch_color = CHANNEL_COLORS.get(row["channel"], BRAND)
        lr_color = BRAND if lr < 0.60 else (WARNING if lr < 0.75 else DANGER)
        kpi_cards.append(dbc.Col(
            html.Div([
                html.Div([
                    html.Div(
                        html.I(className="bi bi-person-workspace",
                               style={"fontSize": "16px", "color": "white"}),
                        style={
                            "width": "40px", "height": "40px", "borderRadius": "10px",
                            "background": f"linear-gradient(135deg, {ch_color}, {ch_color}bb)",
                            "display": "flex", "alignItems": "center",
                            "justifyContent": "center", "flexShrink": "0",
                            "boxShadow": f"0 4px 10px {ch_color}40",
                        },
                    ),
                    html.Div([
                        html.Div(row["channel"], style={
                            "fontSize": "10px", "fontWeight": "600", "color": MUTED,
                            "textTransform": "uppercase", "letterSpacing": "0.5px",
                        }),
                        html.Div(f"${row['premium']/1e6:.1f}M", style={
                            "fontSize": "22px", "fontWeight": "800", "color": DARK,
                            "lineHeight": "1.1", "letterSpacing": "-0.5px",
                        }),
                        html.Div([
                            html.Span("LR ", style={"color": MUTED, "fontSize": "11px"}),
                            html.Span(f"{lr*100:.1f}%", style={"color": lr_color, "fontWeight": "700", "fontSize": "11px"}),
                            html.Span(f" · {int(row['policy_count'])} policies",
                                      style={"color": MUTED, "fontSize": "11px"}),
                        ], style={"marginTop": "3px"}),
                    ], style={"marginLeft": "12px", "flex": "1"}),
                ], style={"display": "flex", "alignItems": "center"}),
                html.Div(style={
                    "height": "3px",
                    "background": f"linear-gradient(90deg, {ch_color}, transparent)",
                    "borderRadius": "2px", "marginTop": "16px",
                }),
            ], style={**CARD_STYLE, "padding": "18px 20px"}),
            width=3,
        ))

    # ── premium bar ─────────────────────────────────────────────────────────
    prem_fig = go.Figure()
    for _, row in df.iterrows():
        prem_fig.add_trace(go.Bar(
            x    = [row["channel"]],
            y    = [row["premium"] / 1e6],
            name = row["channel"],
            marker_color = CHANNEL_COLORS.get(row["channel"], BRAND),
            hovertemplate = "<b>%{x}</b><br>Premium: $%{y:.2f}M<extra></extra>",
        ))
    prem_fig.update_layout(
        **CHART_LAYOUT,
        showlegend = False,
        xaxis = dict(title="", gridcolor=GRID),
        yaxis = dict(title="Written Premium ($M)", gridcolor=GRID, zeroline=False),
        bargap = 0.4,
    )

    # ── loss ratio bar ──────────────────────────────────────────────────────
    lr_fig = go.Figure()
    for _, row in df.iterrows():
        lr    = row["loss_ratio"] * 100
        color = BRAND if lr < 60 else (WARNING if lr < 75 else DANGER)
        lr_fig.add_trace(go.Bar(
            x    = [row["channel"]],
            y    = [lr],
            name = row["channel"],
            marker_color = color,
            hovertemplate = "<b>%{x}</b><br>Loss Ratio: %{y:.1f}%<extra></extra>",
        ))
    lr_fig.add_hline(y=75, line_dash="dash", line_color=WARNING, opacity=0.7,
                     annotation_text="75% target", annotation_font_size=10)
    lr_fig.update_layout(
        **CHART_LAYOUT,
        showlegend = False,
        xaxis = dict(title="", gridcolor=GRID),
        yaxis = dict(title="Loss Ratio %", gridcolor=GRID, zeroline=False),
        bargap = 0.4,
    )

    # ── mix donut ───────────────────────────────────────────────────────────
    donut = go.Figure(go.Pie(
        labels       = df["channel"],
        values       = df["policy_count"],
        hole         = 0.55,
        marker_colors= [CHANNEL_COLORS.get(c, BRAND) for c in df["channel"]],
        textinfo     = "label+percent",
        textfont     = dict(size=11),
        hovertemplate= "<b>%{label}</b><br>Policies: %{value:,}<br>Share: %{percent}<extra></extra>",
    ))
    donut.update_layout(
        **CHART_LAYOUT,
        showlegend = False,
        annotations=[dict(text="Policies", x=0.5, y=0.5, font_size=13, showarrow=False, font_color=DARK)],
    )

    # ── avg premium bar ─────────────────────────────────────────────────────
    avg_fig = go.Figure()
    for _, row in df.iterrows():
        avg_fig.add_trace(go.Bar(
            x    = [row["channel"]],
            y    = [row["avg_premium"]],
            name = row["channel"],
            marker_color = CHANNEL_COLORS.get(row["channel"], BRAND),
            hovertemplate = "<b>%{x}</b><br>Avg Premium: $%{y:,.0f}<extra></extra>",
        ))
    avg_fig.update_layout(
        **CHART_LAYOUT,
        showlegend = False,
        xaxis = dict(title="", gridcolor=GRID),
        yaxis = dict(title="Avg Premium ($)", gridcolor=GRID, zeroline=False),
        bargap = 0.4,
    )

    # ── combined ratio bar ──────────────────────────────────────────────────
    cr_fig = go.Figure()
    for _, row in df.iterrows():
        cr    = row["combined_ratio"] * 100
        color = BRAND if cr < 95 else (WARNING if cr < 105 else DANGER)
        cr_fig.add_trace(go.Bar(
            x    = [row["channel"]],
            y    = [cr],
            name = row["channel"],
            marker_color = color,
            hovertemplate = "<b>%{x}</b><br>Combined Ratio: %{y:.1f}%<extra></extra>",
        ))
    cr_fig.add_hline(y=100, line_dash="dash", line_color=DANGER, opacity=0.6,
                     annotation_text="100% breakeven", annotation_font_size=10)
    cr_fig.update_layout(
        **CHART_LAYOUT,
        showlegend = False,
        xaxis = dict(title="", gridcolor=GRID),
        yaxis = dict(title="Combined Ratio %", gridcolor=GRID, zeroline=False),
        bargap = 0.4,
    )

    # ── agency leaderboard table ─────────────────────────────────────────────
    header_style = TABLE_HEADER
    cell_style   = TABLE_CELL

    rows = []
    for rank, (_, row) in enumerate(adf.iterrows(), 1):
        lr    = row["incurred"] / row["premium"] if row["premium"] > 0 else 0
        color = BRAND if lr < 0.60 else (WARNING if lr < 0.75 else DANGER)
        medal = ""
        if rank == 1: medal = "🥇 "
        elif rank == 2: medal = "🥈 "
        elif rank == 3: medal = "🥉 "
        rows.append(html.Tr([
            html.Td(f"{medal}{rank}", style={**cell_style, "fontWeight": "600", "color": MUTED}),
            html.Td(row.get("agency_name", row.get("agency_id", "N/A")), style=cell_style),
            html.Td(row.get("channel", ""), style=cell_style),
            html.Td(f"${row['premium']/1e6:.2f}M",   style=cell_style),
            html.Td(f"${row['incurred']/1e6:.2f}M",  style=cell_style),
            html.Td(f"{int(row['policy_count'])}",   style=cell_style),
            html.Td(
                html.Span(f"{lr*100:.1f}%", style={"color": color, "fontWeight": "600"}),
                style=cell_style
            ),
        ]))

    table = html.Table([
        html.Thead(html.Tr([
            html.Th("#",            style=header_style),
            html.Th("Agency",       style=header_style),
            html.Th("Channel",      style=header_style),
            html.Th("Premium",      style=header_style),
            html.Th("Incurred",     style=header_style),
            html.Th("Policies",     style=header_style),
            html.Th("Loss Ratio",   style=header_style),
        ])),
        html.Tbody(rows),
    ], style={"width": "100%", "borderCollapse": "collapse"})

    return kpi_cards, prem_fig, lr_fig, donut, avg_fig, cr_fig, table