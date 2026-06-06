"""
pages/profitability.py
InsurIQ -- Profitability Analysis Page
"""

import dash
from dash import html, dcc, callback, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objects as go

from data.db import (
    get_loss_ratio_trend,
    get_expense_ratio_by_type,
    get_profitability_matrix,
    get_combined_ratio_by_quarter,
    get_kpi_summary,
)
from components.filters import build_filters
from components.cards import chart_card
from components.theme import (
    BRAND, WARNING, DANGER, INFO, PURPLE,
    LOB_COLORS, EXPENSE_COLORS, CHART_LAYOUT,
    GRID, DARK, MUTED, CARD_BG, CHART_H
)

dash.register_page(__name__, path="/profitability", name="Profitability", title="InsurIQ | Profitability")

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters(page_id="profitability"),

    dbc.Row([
        chart_card(
            "Combined Ratio Decomposition by Line",
            "prof-waterfall-chart",
            subtitle="Loss ratio stacked with expense ratio. Diamond marks combined ratio",
            width=7,
        ),
        chart_card(
            "Loss Ratio Trend",
            "prof-lr-trend-chart",
            subtitle="Annual loss ratio per line vs 65% benchmark",
            width=5,
        ),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card(
            "Expense Categories by Year",
            "prof-expense-chart",
            subtitle="Stacked expense breakdown across 2021 to 2024",
            width=6,
        ),
        chart_card(
            "Profitability Matrix",
            "prof-matrix-chart",
            subtitle="Avg premium vs loss ratio by state. Bubble size = policy count",
            width=6,
        ),
    ], className="g-3"),

], style=PAD)


def parse_filters(years, lines, states):
    return (
        years  if years  else None,
        lines  if lines  else None,
        states if states else None,
    )


@callback(
    Output("prof-waterfall-chart", "figure"),
    Input("profitability-filter-year",  "value"),
    Input("profitability-filter-lob",   "value"),
    Input("profitability-filter-state", "value"),
)
def update_waterfall(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_combined_ratio_by_quarter(years=y, lines=l, states=s)

    summary = df.groupby("line_of_business").agg(
        loss_ratio=("loss_ratio", "mean"),
        expense_ratio=("expense_ratio", "mean"),
        combined_ratio=("combined_ratio", "mean"),
    ).reset_index()

    lobs = summary["line_of_business"].tolist()

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name="Loss Ratio",
        x=lobs,
        y=summary["loss_ratio"],
        marker=dict(
            color=[LOB_COLORS.get(l, BRAND) for l in lobs],
            opacity=0.9,
        ),
        text=[f"{v:.1%}" for v in summary["loss_ratio"]],
        textposition="inside",
        textfont=dict(color="white", size=11),
        hovertemplate="%{x}<br>Loss Ratio: %{y:.1%}<extra></extra>",
    ))

    fig.add_trace(go.Bar(
        name="Expense Ratio",
        x=lobs,
        y=summary["expense_ratio"],
        marker=dict(color="rgba(107,114,128,0.35)"),
        text=[f"{v:.1%}" for v in summary["expense_ratio"]],
        textposition="inside",
        textfont=dict(color=DARK, size=11),
        hovertemplate="%{x}<br>Expense Ratio: %{y:.1%}<extra></extra>",
    ))

    fig.add_trace(go.Scatter(
        name="Combined Ratio",
        x=lobs,
        y=summary["combined_ratio"],
        mode="markers+text",
        marker=dict(symbol="diamond", size=14, color=DANGER,
                    line=dict(color="white", width=2)),
        text=[f"{v:.1%}" for v in summary["combined_ratio"]],
        textposition="top center",
        textfont=dict(size=10, color=DANGER),
        hovertemplate="%{x}<br>Combined: %{y:.1%}<extra></extra>",
    ))

    fig.add_hline(
        y=1.0, line_dash="dash", line_color=DANGER, line_width=1.5,
        annotation_text="100% breakeven",
        annotation_position="top right",
        annotation_font=dict(size=10, color=DANGER),
    )
    fig.add_hline(
        y=0.65, line_dash="dot", line_color=BRAND, line_width=1.5,
        annotation_text="65% target",
        annotation_position="bottom right",
        annotation_font=dict(size=10, color=BRAND),
    )

    fig.update_layout(
        **CHART_LAYOUT,
        barmode="stack",
        bargap=0.35,
        yaxis=dict(title="Ratio", tickformat=".0%", gridcolor=GRID),
        xaxis=dict(title=""),
    )
    return fig


@callback(
    Output("prof-lr-trend-chart", "figure"),
    Input("profitability-filter-year",  "value"),
    Input("profitability-filter-lob",   "value"),
    Input("profitability-filter-state", "value"),
)
def update_lr_trend(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_loss_ratio_trend(years=y, lines=l, states=s)

    fig = go.Figure()

    fig.add_hrect(
        y0=0.75, y1=1.1,
        fillcolor="rgba(239,68,68,0.05)",
        line_width=0,
        annotation_text="Danger Zone",
        annotation_position="top right",
        annotation_font=dict(size=10, color=DANGER),
    )

    fig.add_hline(
        y=0.65, line_dash="dash", line_color=BRAND, line_width=1.5,
        annotation_text="65% benchmark",
        annotation_position="bottom right",
        annotation_font=dict(size=10, color=BRAND),
    )

    for lob, color in LOB_COLORS.items():
        subset = df[df["line_of_business"] == lob]
        if subset.empty:
            continue
        fig.add_trace(go.Scatter(
            x=subset["year"],
            y=subset["loss_ratio"],
            name=lob,
            mode="lines+markers",
            line=dict(color=color, width=2.5, shape="spline", smoothing=0.6),
            marker=dict(size=7, color=color, line=dict(color="white", width=2)),
            hovertemplate=f"{lob}<br>%{{x}}<br>LR: %{{y:.1%}}<extra></extra>",
        ))

    fig.update_layout(
        **CHART_LAYOUT,
        yaxis=dict(
            title="Loss Ratio",
            tickformat=".0%",
            gridcolor=GRID,
            range=[0.4, 1.1],
        ),
        xaxis=dict(title="Year"),
    )
    return fig


@callback(
    Output("prof-expense-chart", "figure"),
    Input("profitability-filter-year",  "value"),
    Input("profitability-filter-lob",   "value"),
    Input("profitability-filter-state", "value"),
)
def update_expense_chart(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_expense_ratio_by_type(years=y, lines=l)

    agg   = df.groupby(["year", "expense_type"])["amount"].sum().reset_index()
    pivot = agg.pivot(index="year", columns="expense_type", values="amount").fillna(0)

    fig = go.Figure()
    for et, color in EXPENSE_COLORS.items():
        if et not in pivot.columns:
            continue
        fig.add_trace(go.Bar(
            name=et,
            x=pivot.index.tolist(),
            y=pivot[et].tolist(),
            marker=dict(color=color, opacity=0.85),
            hovertemplate=f"{et}<br>%{{x}}<br>${{y:,.0f}}<extra></extra>",
        ))

    fig.update_layout(
        **CHART_LAYOUT,
        barmode="stack",
        bargap=0.35,
        yaxis=dict(title="Expense Amount ($)", gridcolor=GRID, tickprefix="$"),
        xaxis=dict(title="Year"),
    )
    return fig


@callback(
    Output("prof-matrix-chart", "figure"),
    Input("profitability-filter-year",  "value"),
    Input("profitability-filter-lob",   "value"),
    Input("profitability-filter-state", "value"),
)
def update_matrix(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_profitability_matrix(years=y, lines=l)

    if df.empty:
        return go.Figure()

    df = df.dropna(subset=["loss_ratio", "avg_premium"])
    max_count = df["policy_count"].max()
    df["bubble_size"] = (df["policy_count"] / max_count * 45).clip(lower=8)

    fig = go.Figure()

    for profitable, color, label in [
        (True,  BRAND,  "Profitable"),
        (False, DANGER, "Unprofitable"),
    ]:
        subset = df[df["profitable"] == profitable]
        if subset.empty:
            continue
        fig.add_trace(go.Scatter(
            x=subset["avg_premium"],
            y=subset["loss_ratio"],
            mode="markers+text",
            name=label,
            text=subset["state"],
            textposition="top center",
            textfont=dict(size=9, color=DARK),
            marker=dict(
                size=subset["bubble_size"],
                color=color,
                opacity=0.65,
                line=dict(width=1.5, color="white"),
            ),
            hovertemplate=(
                "%{text}<br>"
                "Avg Premium: $%{x:,.0f}<br>"
                "Loss Ratio: %{y:.1%}<extra></extra>"
            ),
        ))

    fig.add_hline(
        y=0.65, line_dash="dash", line_color=WARNING, line_width=1.5,
        annotation_text="65% threshold",
        annotation_position="top right",
        annotation_font=dict(size=10, color=WARNING),
    )

    fig.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Average Policy Premium ($)", gridcolor=GRID, tickprefix="$"),
        yaxis=dict(title="Loss Ratio", tickformat=".0%", gridcolor=GRID),
    )
    return fig