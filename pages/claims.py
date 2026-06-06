"""
pages/claims.py
InsurIQ -- Claims Lifecycle Page
"""

import dash
from dash import html, dcc, callback, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from sqlalchemy import text

from data.db import get_engine, build_claims_where, add_conditions
from components.filters import build_filters
from components.cards import chart_card
from components.theme import (
    BRAND, WARNING, DANGER, PURPLE, INFO,
    CHART_LAYOUT, GRID, DARK, MUTED, CARD_BG, CHART_H
)

dash.register_page(__name__, path="/claims", name="Claims", title="InsurIQ | Claims")


# ── local db functions ────────────────────────────────────────────────────────

def get_claims_funnel(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    sql = f"""
        SELECT
            COUNT(*)                                                                  AS reported,
            SUM(CASE WHEN status IN ('Open', 'Litigation') THEN 1 ELSE 0 END)        AS in_process,
            SUM(CASE WHEN status = 'Closed'                THEN 1 ELSE 0 END)        AS closed,
            SUM(CASE WHEN status = 'Litigation'            THEN 1 ELSE 0 END)        AS litigation
        FROM claims {where}
    """
    with get_engine().connect() as conn:
        row = conn.execute(text(sql), params).fetchone()
    return {
        "Reported":   row[0],
        "In Process": row[1],
        "Closed":     row[2],
        "Litigation": row[3],
    }


def get_cycle_time(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    full_where, params = add_conditions(where, params, "close_date IS NOT NULL AND status = 'Closed'")
    sql = f"""
        SELECT
            line_of_business,
            strftime('%Y', accident_date) || '-Q' ||
                ((CAST(strftime('%m', accident_date) AS INTEGER) - 1) / 3 + 1) AS quarter,
            CAST(julianday(close_date) - julianday(report_date) AS INTEGER)     AS cycle_days
        FROM claims {full_where}
    """
    return pd.read_sql(text(sql), get_engine(), params=params)


def get_severity_by_peril(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    sql = f"""
        SELECT
            peril,
            line_of_business,
            COUNT(*)           AS claim_count,
            AVG(incurred_loss) AS avg_severity,
            SUM(incurred_loss) AS total_loss
        FROM claims {where}
        GROUP BY peril, line_of_business
        ORDER BY avg_severity DESC
    """
    return pd.read_sql(text(sql), get_engine(), params=params)


def get_reserve_adequacy(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    full_where, params = add_conditions(where, params, "status = 'Closed' AND paid_loss > 0")
    sql = f"""
        SELECT
            incurred_loss,
            paid_loss,
            reserve_amount,
            status,
            line_of_business
        FROM claims {full_where}
    """
    df = pd.read_sql(text(sql), get_engine(), params=params)
    if df.empty:
        return df
    df["redundancy"]     = df["incurred_loss"] - df["paid_loss"]
    df["redundancy_pct"] = df["redundancy"] / df["incurred_loss"].replace(0, np.nan)
    return df


def get_claims_aging(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    full_where, params = add_conditions(where, params, "status IN ('Open', 'Litigation', 'Reopened')")
    sql = f"""
        SELECT
            CASE
                WHEN CAST(julianday('2025-01-01') - julianday(report_date) AS INTEGER) <= 90  THEN '0-90 days'
                WHEN CAST(julianday('2025-01-01') - julianday(report_date) AS INTEGER) <= 180 THEN '91-180 days'
                WHEN CAST(julianday('2025-01-01') - julianday(report_date) AS INTEGER) <= 365 THEN '181-365 days'
                ELSE '365+ days'
            END                AS aging_bucket,
            COUNT(*)           AS claim_count,
            AVG(incurred_loss) AS avg_loss
        FROM claims {full_where}
        GROUP BY aging_bucket
        ORDER BY aging_bucket
    """
    return pd.read_sql(text(sql), get_engine(), params=params)


def get_fraud_trend(years=None, lines=None, states=None):
    where, params = build_claims_where(years=years, lines=lines, states=states)
    sql = f"""
        SELECT
            strftime('%Y', accident_date)                               AS year,
            COUNT(*)                                                    AS total_claims,
            SUM(fraud_flag)                                             AS fraud_claims,
            AVG(incurred_loss)                                          AS avg_loss,
            SUM(CASE WHEN fraud_flag = 1 THEN incurred_loss ELSE 0 END) AS fraud_loss
        FROM claims {where}
        GROUP BY year ORDER BY year
    """
    df = pd.read_sql(text(sql), get_engine(), params=params)
    df["fraud_rate"] = df["fraud_claims"] / df["total_claims"].replace(0, np.nan)
    return df


# ── layout ────────────────────────────────────────────────────────────────────

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters(page_id="claims"),

    dbc.Row([
        chart_card("Claims Funnel", "claims-funnel-chart",
                   subtitle="Flow from reported through closed", width=4),
        chart_card("Avg Cycle Time by Quarter", "claims-cycle-chart",
                   subtitle="Days from report to close", width=8),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Severity by Peril", "claims-severity-chart",
                   subtitle="Average incurred loss per peril", width=6),
        chart_card("Open Claims Aging", "claims-aging-chart",
                   subtitle="Days since report for open claims", width=6),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Reserve Redundancy Distribution", "claims-reserve-chart",
                   subtitle="Incurred reserve vs final paid for closed claims", width=6),
        chart_card("Fraud Flag Trend", "claims-fraud-chart",
                   subtitle="Flagged claims as % of total by year", width=6),
    ], className="g-3"),

], style=PAD)


# ── callbacks ─────────────────────────────────────────────────────────────────

def parse_filters(years, lines, states):
    return (
        years  if years  else None,
        lines  if lines  else None,
        states if states else None,
    )


@callback(
    Output("claims-funnel-chart", "figure"),
    Input("claims-filter-year",   "value"),
    Input("claims-filter-lob",    "value"),
    Input("claims-filter-state",  "value"),
)
def update_funnel(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    data   = get_claims_funnel(years=y, lines=l, states=s)
    labels = list(data.keys())
    values = list(data.values())
    colors = [BRAND, INFO, BRAND, DANGER]

    fig = go.Figure(go.Funnel(
        y=labels, x=values,
        textinfo="value+percent initial",
        marker=dict(color=colors, line=dict(width=1, color="white")),
        connector=dict(line=dict(color=GRID, width=2)),
    ))
    fig.update_layout(
        paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG,
        font=dict(family="Inter, system-ui, sans-serif", size=12, color="#374151"),
        margin=dict(l=120, r=24, t=32, b=48),
        showlegend=False,
        hoverlabel=dict(bgcolor=DARK, bordercolor=DARK, font=dict(size=12, color="white")),
    )
    return fig


@callback(
    Output("claims-cycle-chart", "figure"),
    Input("claims-filter-year",  "value"),
    Input("claims-filter-lob",   "value"),
    Input("claims-filter-state", "value"),
)
def update_cycle(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_cycle_time(years=y, lines=l, states=s)

    if df.empty:
        return go.Figure()

    avg_by_q = df.groupby("quarter")["cycle_days"].mean().reset_index()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=avg_by_q["quarter"],
        y=avg_by_q["cycle_days"],
        mode="lines+markers",
        name="Avg Cycle Days",
        line=dict(color=BRAND, width=2.5, shape="spline", smoothing=0.7),
        marker=dict(size=6, color=BRAND, line=dict(color="white", width=2)),
        fill="tozeroy",
        fillcolor="rgba(0,179,134,0.08)",
        hovertemplate="%{x}<br>Avg: %{y:.0f} days<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Quarter", showgrid=False),
        yaxis=dict(title="Days to Close", gridcolor=GRID),
        showlegend=False,
    )
    return fig


@callback(
    Output("claims-severity-chart", "figure"),
    Input("claims-filter-year",     "value"),
    Input("claims-filter-lob",      "value"),
    Input("claims-filter-state",    "value"),
)
def update_severity(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_severity_by_peril(years=y, lines=l, states=s)

    if df.empty:
        return go.Figure()

    df = df.sort_values("avg_severity", ascending=True).tail(12)

    fig = go.Figure(go.Bar(
        x=df["avg_severity"],
        y=df["peril"],
        orientation="h",
        marker=dict(
            color=df["avg_severity"],
            colorscale=[[0, "rgba(0,179,134,0.4)"], [1, BRAND]],
            showscale=False,
        ),
        text=[f"${v:,.0f}" for v in df["avg_severity"]],
        textposition="outside",
        textfont=dict(size=10),
        hovertemplate="%{y}<br>Avg Severity: $%{x:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Average Incurred Loss ($)", gridcolor=GRID, tickprefix="$"),
        yaxis=dict(title=""),
        showlegend=False,
    )
    return fig


@callback(
    Output("claims-aging-chart", "figure"),
    Input("claims-filter-year",  "value"),
    Input("claims-filter-lob",   "value"),
    Input("claims-filter-state", "value"),
)
def update_aging(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_claims_aging(years=y, lines=l, states=s)

    if df.empty:
        return go.Figure()

    bucket_order  = ["0-90 days", "91-180 days", "181-365 days", "365+ days"]
    bucket_colors = [BRAND, INFO, WARNING, DANGER]
    df["aging_bucket"] = pd.Categorical(df["aging_bucket"], categories=bucket_order, ordered=True)
    df = df.sort_values("aging_bucket")

    fig = go.Figure(go.Bar(
        x=df["aging_bucket"],
        y=df["claim_count"],
        marker=dict(color=bucket_colors[:len(df)], opacity=0.85),
        text=df["claim_count"],
        textposition="outside",
        textfont=dict(size=11),
        hovertemplate="%{x}<br>%{y:,} claims<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        bargap=0.4,
        xaxis=dict(title=""),
        yaxis=dict(title="Open Claims", gridcolor=GRID),
        showlegend=False,
    )
    return fig


@callback(
    Output("claims-reserve-chart", "figure"),
    Input("claims-filter-year",   "value"),
    Input("claims-filter-lob",    "value"),
    Input("claims-filter-state",  "value"),
)
def update_reserve(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_reserve_adequacy(years=y, lines=l, states=s)

    if df.empty:
        return go.Figure()

    pct = df["redundancy_pct"].dropna()
    pct = pct[pct.between(-1, 1)]

    fig = go.Figure(go.Histogram(
        x=pct,
        nbinsx=30,
        marker=dict(color=BRAND, opacity=0.8, line=dict(color="white", width=0.5)),
        hovertemplate="Redundancy: %{x:.1%}<br>Count: %{y}<extra></extra>",
    ))
    fig.add_vline(
        x=0, line_dash="dash", line_color=DANGER, line_width=1.5,
        annotation_text="Break-even",
        annotation_position="top right",
        annotation_font=dict(size=10, color=DANGER),
    )
    fig.update_layout(
        **CHART_LAYOUT,
        xaxis=dict(title="Reserve Redundancy %", tickformat=".0%", showgrid=False),
        yaxis=dict(title="Number of Claims", gridcolor=GRID),
        showlegend=False,
    )
    return fig


@callback(
    Output("claims-fraud-chart", "figure"),
    Input("claims-filter-year",  "value"),
    Input("claims-filter-lob",   "value"),
    Input("claims-filter-state", "value"),
)
def update_fraud(years, lines, states):
    y, l, s = parse_filters(years, lines, states)
    df = get_fraud_trend(years=y, lines=l, states=s)

    if df.empty:
        return go.Figure()

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["year"],
        y=df["fraud_claims"],
        name="Fraud Claims",
        marker=dict(color=DANGER, opacity=0.75),
        hovertemplate="Year %{x}<br>Flagged: %{y:,}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["year"],
        y=df["fraud_rate"],
        name="Fraud Rate",
        mode="lines+markers",
        line=dict(color=WARNING, width=2.5),
        marker=dict(size=7, color=WARNING, line=dict(color="white", width=2)),
        yaxis="y2",
        hovertemplate="Year %{x}<br>Rate: %{y:.1%}<extra></extra>",
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        bargap=0.4,
        xaxis=dict(title="Year", showgrid=False),
        yaxis=dict(title="Flagged Claims", gridcolor=GRID),
        yaxis2=dict(
            title="Fraud Rate",
            overlaying="y",
            side="right",
            tickformat=".1%",
            showgrid=False,
        ),
    )
    return fig