import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from data.db import get_claims_for_anomaly, get_available_years, get_available_lines, get_available_states
from components.filters import build_filters
from components.cards import chart_card, content_card
from components.theme import (
    BRAND, WARNING, DANGER, INFO, PURPLE, DARK, MUTED,
    CARD_BG, GRID, CHART_LAYOUT, LOB_COLORS, CHART_H, CARD_STYLE, TABLE_HEADER, TABLE_CELL
)

dash.register_page(__name__, path="/anomaly", name="Anomaly Detection", order=7)

def parse_filters(years, lobs, states):
    y = list(years)  if years  else get_available_years()
    l = list(lobs)   if lobs   else get_available_lines()
    s = list(states) if states else get_available_states()
    return y, l, s

FEATURES = ["incurred_loss", "cycle_days"]

PAD = {"padding": "28px"}

layout = html.Div([
    build_filters("anom"),

    # contamination slider
    html.Div([
        html.Div(style={
            "height": "3px",
            "background": f"linear-gradient(90deg, {BRAND}, transparent)",
            "borderRadius": "2px", "marginBottom": "14px",
        }),
        html.P("Model Sensitivity — Contamination %", style={
            "fontSize": "11px", "fontWeight": "600", "color": MUTED,
            "textTransform": "uppercase", "letterSpacing": "0.5px", "marginBottom": "8px",
        }),
        dcc.Slider(
            id="anom-contamination",
            min=1, max=15, step=1, value=5,
            marks={i: f"{i}%" for i in [1, 5, 10, 15]},
            tooltip={"placement": "bottom", "always_visible": False},
        ),
    ], style={**CARD_STYLE, "marginBottom": "20px"}),

    dbc.Row(id="anom-kpis", className="g-3 mb-3"),

    dbc.Row([
        chart_card("Anomaly Score vs Incurred Loss", "anom-scatter",  width=8),
        chart_card("Anomalies by Line of Business",  "anom-lob-bar",  width=4),
    ], className="g-3 mb-3"),

    dbc.Row([
        chart_card("Loss Distribution: Normal vs Anomalous", "anom-violin",    width=6),
        chart_card("Anomaly Rate by Peril",                  "anom-peril-bar", width=6),
    ], className="g-3 mb-3"),

    dbc.Row([
        content_card("Top 50 Flagged Claims", "anom-table",
                     subtitle="Sorted by anomaly score (most extreme first)",
                     width=12, max_height=400),
    ], className="g-3"),

], style=PAD)


@callback(
    Output("anom-kpis",      "children"),
    Output("anom-scatter",   "figure"),
    Output("anom-lob-bar",   "figure"),
    Output("anom-violin",    "figure"),
    Output("anom-peril-bar", "figure"),
    Output("anom-table",     "children"),
    Input("anom-filter-year",   "value"),
    Input("anom-filter-lob",    "value"),
    Input("anom-filter-state",  "value"),
    Input("anom-contamination", "value"),
)
def update_anomaly(years, lobs, states, contamination):
    y, l, s = parse_filters(years, lobs, states)
    df = get_claims_for_anomaly(y, l, s)

    empty = go.Figure()
    empty.update_layout(**CHART_LAYOUT, title="No data")
    msg = html.P("No data", className="text-muted small")

    if df.empty or len(df) < 10:
        return [], empty, empty, empty, empty, msg

    cont = (contamination or 5) / 100.0
    feat = df[FEATURES].copy()
    feat = feat.fillna(feat.median())
    feat = feat.replace([np.inf, -np.inf], feat.median())

    scaler = StandardScaler()
    X = scaler.fit_transform(feat)

    clf = IsolationForest(contamination=cont, random_state=42, n_estimators=100)
    df["anomaly_score"] = clf.fit(X).score_samples(X)
    df["is_anomaly"]    = clf.predict(X)
    df["label"]         = df["is_anomaly"].map({-1: "Anomalous", 1: "Normal"})

    n_anomalies   = (df["is_anomaly"] == -1).sum()
    n_total       = len(df)
    anom_loss     = df.loc[df["is_anomaly"] == -1, "incurred_loss"].sum()
    fraud_overlap = df.loc[(df["is_anomaly"] == -1) & (df["fraud_flag"] == 1)].shape[0]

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

    kpis = [
        _kpi("Claims Analyzed",   f"{n_total:,}",           "in selected filters",             BRAND,   "bi-clipboard-data"),
        _kpi("Anomalies Flagged", f"{n_anomalies:,}",       f"{cont*100:.0f}% contamination",  DANGER,  "bi-flag"),
        _kpi("Anomaly Loss",      f"${anom_loss/1e6:.2f}M", "total incurred on flagged claims", DANGER,  "bi-exclamation-triangle"),
        _kpi("Fraud Overlap",     f"{fraud_overlap:,}",     "flagged and fraud_flag=1",         WARNING, "bi-shield-x"),
    ]

    # ── scatter ──────────────────────────────────────────────────────────────
    normal = df[df["is_anomaly"] == 1]
    anom   = df[df["is_anomaly"] == -1]

    scatter = go.Figure()
    scatter.add_trace(go.Scatter(
        x = normal["incurred_loss"],
        y = normal["anomaly_score"],
        mode = "markers",
        name = "Normal",
        marker = dict(color=BRAND, size=4, opacity=0.4),
        hovertemplate = "Loss: $%{x:,.0f}<br>Score: %{y:.3f}<extra>Normal</extra>",
    ))
    scatter.add_trace(go.Scatter(
        x = anom["incurred_loss"],
        y = anom["anomaly_score"],
        mode = "markers",
        name = "Anomalous",
        marker = dict(color=DANGER, size=6, opacity=0.8, symbol="x"),
        hovertemplate = "Loss: $%{x:,.0f}<br>Score: %{y:.3f}<extra>Anomalous</extra>",
    ))
    scatter.update_layout(
        **CHART_LAYOUT,
        xaxis = dict(title="Incurred Loss ($)", gridcolor=GRID, zeroline=False),
        yaxis = dict(title="Anomaly Score",     gridcolor=GRID, zeroline=False),
    )

    # ── LOB bar ──────────────────────────────────────────────────────────────
    lob_counts = (
        df.groupby("line_of_business")
          .apply(lambda x: pd.Series({
              "anomaly_rate": (x["is_anomaly"] == -1).sum() / len(x) * 100,
          }))
          .reset_index()
          .sort_values("anomaly_rate", ascending=True)
    )

    lob_bar = go.Figure(go.Bar(
        x = lob_counts["anomaly_rate"],
        y = lob_counts["line_of_business"],
        orientation = "h",
        marker_color = [LOB_COLORS.get(lb, BRAND) for lb in lob_counts["line_of_business"]],
        hovertemplate = "<b>%{y}</b><br>Anomaly Rate: %{x:.1f}%<extra></extra>",
    ))
    lob_bar.update_layout(
        **CHART_LAYOUT,
        xaxis = dict(title="Anomaly Rate %", gridcolor=GRID, zeroline=False),
        yaxis = dict(title="",               gridcolor=GRID),
    )

    # ── violin ───────────────────────────────────────────────────────────────
    violin = go.Figure()
    for label, color in [("Normal", BRAND), ("Anomalous", DANGER)]:
        subset = df[df["label"] == label]["incurred_loss"]
        violin.add_trace(go.Violin(
            y = subset,
            name = label,
            box_visible = True,
            meanline_visible = True,
            line_color = color,
            fillcolor  = color,
            opacity    = 0.5,
            hoverinfo  = "y+name",
        ))
    violin.update_layout(
        **CHART_LAYOUT,
        yaxis = dict(title="Incurred Loss ($)", gridcolor=GRID, zeroline=False),
        violinmode = "group",
    )

    # ── peril bar ────────────────────────────────────────────────────────────
    peril_df = (
        df.groupby("peril")
          .apply(lambda x: pd.Series({
              "anomaly_rate": (x["is_anomaly"] == -1).sum() / len(x) * 100,
          }))
          .reset_index()
          .sort_values("anomaly_rate", ascending=False)
    )

    peril_bar = go.Figure(go.Bar(
        x = peril_df["peril"],
        y = peril_df["anomaly_rate"],
        marker_color = [DANGER if r > cont * 100 * 1.2 else WARNING
                        for r in peril_df["anomaly_rate"]],
        hovertemplate = "<b>%{x}</b><br>Anomaly Rate: %{y:.1f}%<extra></extra>",
    ))
    peril_bar.update_layout(
        **CHART_LAYOUT,
        xaxis = dict(title="",               gridcolor=GRID),
        yaxis = dict(title="Anomaly Rate %", gridcolor=GRID, zeroline=False),
        bargap = 0.3,
    )

    # ── table ────────────────────────────────────────────────────────────────
    top_anom = (
        df[df["is_anomaly"] == -1]
          .sort_values("anomaly_score")
          .head(50)
    )

    header_style = {**TABLE_HEADER, "borderBottom": f"2px solid {DANGER}"}
    cell_style   = TABLE_CELL

    rows = []
    for _, row in top_anom.iterrows():
        fraud_badge = dbc.Badge("FRAUD", color="danger", className="ms-1") if row["fraud_flag"] == 1 else ""
        rows.append(html.Tr([
            html.Td(str(row["claim_id"])[:8],        style=cell_style),
            html.Td(row["line_of_business"],          style=cell_style),
            html.Td(row["peril"],                     style=cell_style),
            html.Td(f"${row['incurred_loss']:,.0f}", style=cell_style),
            html.Td(f"{row['cycle_days']:.0f}d",     style=cell_style),
            html.Td(f"{row['anomaly_score']:.4f}",   style={**cell_style, "color": DANGER, "fontWeight": "600"}),
            html.Td([row["status"], fraud_badge],     style=cell_style),
        ]))

    table = html.Table([
        html.Thead(html.Tr([
            html.Th("Claim ID",   style=header_style),
            html.Th("LOB",        style=header_style),
            html.Th("Peril",      style=header_style),
            html.Th("Incurred",   style=header_style),
            html.Th("Cycle Time", style=header_style),
            html.Th("Score",      style=header_style),
            html.Th("Status",     style=header_style),
        ])),
        html.Tbody(rows),
    ], style={"width": "100%", "borderCollapse": "collapse"})

    return kpis, scatter, lob_bar, violin, peril_bar, table