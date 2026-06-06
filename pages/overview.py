"""
pages/overview.py
InsurIQ -- Executive Overview Page
"""

import dash
from dash import html, dcc, callback, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objects as go

from data.db import (
    get_kpi_summary,
    get_monthly_premium_loss,
    get_premium_by_lob,
    get_combined_ratio_by_quarter,
    get_top_states,
    get_claims_by_status,
)
from components.kpi_cards import build_kpi_row
from components.filters import build_filters
from components.cards import chart_card
from components.theme import (
    BRAND, WARNING, DANGER, INFO, PURPLE,
    LOB_COLORS, CHART_LAYOUT, GRID, DARK, MUTED, CARD_BG, CHART_H
)

dash.register_page(__name__, path="/", name="Overview", title="InsurIQ | Overview")

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters(page_id="overview"),
    html.Div(id="overview-kpi-row", style={"marginBottom": "24px"}),

    dbc.Row([
        chart_card("Monthly Earned Premium vs Incurred Loss", "overview-monthly-chart",
                   subtitle="Grouped bars with loss ratio trend line", width=8),
        chart_card("Premium by Line of Business",           "overview-donut-chart",   width=4),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Combined Ratio Trend by Quarter", "overview-combined-chart",
                   subtitle="Per line vs 100% breakeven", width=8),
        chart_card("Top 5 States by Premium",         "overview-states-chart",   width=4),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Claims by Status", "overview-claims-status-chart", width=12),
    ], className="g-3"),

], style=PAD)


def parse_filters(years, lines, states):
    return (
        years  if years  else None,
        lines  if lines  else None,
        states if states else None,
    )


@callback(
    Output("overview-kpi-row", "children"),
    Input("overview-filter-year",  "value"),
    Input("overview-filter-lob",   "value"),
    Input("overview-filter-state", "value"),
)
def update_kpis(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    kpi = get_kpi_summary(years=y, lines=l, states=s)
    return build_kpi_row(kpi)


@callback(
    Output("overview-monthly-chart", "figure"),
    Input("overview-filter-year",   "value"),
    Input("overview-filter-lob",    "value"),
    Input("overview-filter-state",  "value"),
)
def update_monthly_chart(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_monthly_premium_loss(years=y, lines=l, states=s)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["month"], y=df["earned_premium"], name="Earned Premium",
        marker=dict(color=BRAND, opacity=0.85),
        hovertemplate="Earned Premium<br>%{x}<br>$%{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=df["month"], y=df["incurred_loss"], name="Incurred Loss",
        marker=dict(color=DANGER, opacity=0.75),
        hovertemplate="Incurred Loss<br>%{x}<br>$%{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["loss_ratio"], name="Loss Ratio", yaxis="y2",
        mode="lines",
        line=dict(color=WARNING, width=2.5, shape="spline", smoothing=0.8),
        hovertemplate="Loss Ratio<br>%{x}<br>%{y:.1%}<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT, barmode="group", bargap=0.25,
        yaxis =dict(title="Amount ($)",  gridcolor=GRID, tickprefix="$"),
        yaxis2=dict(title="Loss Ratio",  overlaying="y", side="right",
                    tickformat=".0%", showgrid=False, linewidth=0),
    )
    return fig


@callback(
    Output("overview-donut-chart", "figure"),
    Input("overview-filter-year",  "value"),
    Input("overview-filter-lob",   "value"),
    Input("overview-filter-state", "value"),
)
def update_donut(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_premium_by_lob(years=y, lines=l, states=s)
    colors = [LOB_COLORS.get(lob, BRAND) for lob in df["line_of_business"]]

    fig = go.Figure(go.Pie(
        labels=df["line_of_business"], values=df["premium"],
        hole=0.6,
        marker=dict(colors=colors, line=dict(color="white", width=2)),
        textinfo="percent", textfont=dict(size=11),
        hovertemplate="%{label}<br>$%{value:,.0f}<br>%{percent}<extra></extra>",
    ))
    fig.update_layout(
        paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG,
        font=dict(family="Inter, system-ui, sans-serif", size=12, color="#374151"),
        margin=dict(l=16, r=16, t=16, b=16),
        legend=dict(orientation="v", x=1, y=0.5, font=dict(size=10), bgcolor="rgba(0,0,0,0)"),
        showlegend=True,
        annotations=[dict(text="Premium<br>Mix", x=0.5, y=0.5,
                          font=dict(size=12, color=DARK, family="Inter, sans-serif"),
                          showarrow=False)],
    )
    return fig


@callback(
    Output("overview-combined-chart", "figure"),
    Input("overview-filter-year",     "value"),
    Input("overview-filter-lob",      "value"),
    Input("overview-filter-state",    "value"),
)
def update_combined_ratio(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_combined_ratio_by_quarter(years=y, lines=l, states=s)

    fig = go.Figure()
    fig.add_hrect(y0=1.0, y1=1.5, fillcolor="rgba(239,68,68,0.05)", line_width=0)

    for lob, color in LOB_COLORS.items():
        subset = df[df["line_of_business"] == lob]
        if subset.empty:
            continue
        fig.add_trace(go.Scatter(
            x=subset["quarter"], y=subset["combined_ratio"], name=lob,
            mode="lines+markers",
            line=dict(color=color, width=2, shape="spline", smoothing=0.6),
            marker=dict(size=5, color=color, line=dict(color="white", width=1.5)),
            hovertemplate=f"{lob}<br>%{{x}}<br>CR: %{{y:.1%}}<extra></extra>",
        ))

    fig.add_hline(y=1.0, line_dash="dash", line_color=DANGER, line_width=1.5,
                  annotation_text="Breakeven 100%", annotation_position="top right",
                  annotation_font=dict(size=10, color=DANGER))
    fig.update_layout(
        **CHART_LAYOUT,
        yaxis=dict(title="Combined Ratio", tickformat=".0%", gridcolor=GRID),
    )
    return fig


@callback(
    Output("overview-states-chart", "figure"),
    Input("overview-filter-year",   "value"),
    Input("overview-filter-lob",    "value"),
    Input("overview-filter-state",  "value"),
)
def update_top_states(years, lines, states):
    y, l, _ = parse_filters(years, lines, states)
    df = get_top_states(years=y, lines=l, n=5).sort_values("written_premium")

    fig = go.Figure(go.Bar(
        x=df["written_premium"], y=df["state"], orientation="h",
        marker=dict(
            color=df["written_premium"],
            colorscale=[[0, "rgba(0,179,134,0.35)"], [1, BRAND]],
            showscale=False,
        ),
        text=[f"${v/1e6:.1f}M" for v in df["written_premium"]],
        textposition="outside", textfont=dict(size=11),
        hovertemplate="%{y}<br>$%{x:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Written Premium ($)", gridcolor=GRID, tickprefix="$"),
        yaxis=dict(title=""), showlegend=False,
    )
    return fig


@callback(
    Output("overview-claims-status-chart", "figure"),
    Input("overview-filter-year",          "value"),
    Input("overview-filter-lob",           "value"),
    Input("overview-filter-state",         "value"),
)
def update_claims_status(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_claims_by_status(years=y, lines=l, states=s)

    status_colors = {"Open": WARNING, "Closed": BRAND, "Litigation": DANGER, "Reopened": PURPLE}

    fig = go.Figure(go.Bar(
        x=df["status"], y=df["claim_count"],
        marker=dict(color=[status_colors.get(st, BRAND) for st in df["status"]], opacity=0.85),
        text=df["claim_count"], textposition="outside", textfont=dict(size=11),
        hovertemplate="%{x}<br>%{y:,} claims<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT, bargap=0.45,
        xaxis=dict(title=""),
        yaxis=dict(title="Number of Claims", gridcolor=GRID),
        showlegend=False,
    )
    return fig
