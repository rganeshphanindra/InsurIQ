import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import dash
from dash import dcc, html, Input, Output, State, callback
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import base64
import io

from components.theme import (
    BRAND, WARNING, DANGER, INFO, PURPLE, DARK, MUTED,
    CARD_BG, GRID, CHART_LAYOUT, LOB_COLORS
)

dash.register_page(__name__, path="/upload", name="Data Upload", order=8)

TEMPLATE_COLS = [
    "policy_id", "line_of_business", "state", "written_premium",
    "claim_id", "incurred_loss", "status", "peril", "fraud_flag"
]

REQUIRED_COLS = ["written_premium", "incurred_loss"]

def empty_fig(msg="Upload a file to see charts"):
    fig = go.Figure()
    fig.update_layout(
        **CHART_LAYOUT,
        annotations=[dict(
            text=msg, x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color=MUTED), xref="paper", yref="paper"
        )]
    )
    return fig

layout = html.Div([
    dbc.Row([
        dbc.Col(html.H4("Data Upload", className="fw-bold mb-0"), width="auto"),
        dbc.Col(
            dbc.Button(
                [html.I(className="bi bi-download me-2"), "Download Template"],
                id="upload-download-btn",
                color="success",
                outline=True,
                size="sm",
            ),
            width="auto",
            className="ms-auto",
        ),
        dcc.Download(id="upload-download"),
    ], align="center", className="mb-4"),

    # upload zone
    dbc.Row([
        dbc.Col([
            dcc.Upload(
                id="upload-data",
                children=html.Div([
                    html.I(className="bi bi-cloud-upload fs-1", style={"color": BRAND}),
                    html.Div("Drag and drop or click to upload", className="mt-2 fw-semibold", style={"color": DARK}),
                    html.Div("Accepts CSV files. Download the template above to see the required format.",
                             className="small mt-1", style={"color": MUTED}),
                ], className="text-center py-5"),
                style={
                    "border":        f"2px dashed {BRAND}",
                    "borderRadius":  "12px",
                    "background":    "#f0fdf8",
                    "cursor":        "pointer",
                },
                multiple=False,
            ),
        ], width=12),
    ], className="mb-4"),

    # status bar
    html.Div(id="upload-status", className="mb-4"),

    # KPI strip
    dbc.Row(id="upload-kpis", className="mb-4"),

    # charts
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Written Premium by Line of Business", className="fw-semibold"),
                dbc.CardBody(dcc.Graph(id="upload-lob-bar", style={"height": "320px"})),
            ], className="shadow-sm border-0 h-100"),
        ], width=6),
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Loss Ratio by Line of Business", className="fw-semibold"),
                dbc.CardBody(dcc.Graph(id="upload-lr-bar", style={"height": "320px"})),
            ], className="shadow-sm border-0 h-100"),
        ], width=6),
    ], className="mb-4"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Claims by Status", className="fw-semibold"),
                dbc.CardBody(dcc.Graph(id="upload-status-bar", style={"height": "300px"})),
            ], className="shadow-sm border-0 h-100"),
        ], width=4),
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Incurred Loss by Peril", className="fw-semibold"),
                dbc.CardBody(dcc.Graph(id="upload-peril-bar", style={"height": "300px"})),
            ], className="shadow-sm border-0 h-100"),
        ], width=8),
    ], className="mb-4"),

    # data preview table
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Data Preview (first 50 rows)", className="fw-semibold"),
                dbc.CardBody(html.Div(id="upload-preview", style={"overflowX": "auto", "overflowY": "auto", "maxHeight": "400px"})),
            ], className="shadow-sm border-0"),
        ], width=12),
    ]),
], className="p-4")


# ── download template ─────────────────────────────────────────────────────────

@callback(
    Output("upload-download", "data"),
    Input("upload-download-btn", "n_clicks"),
    prevent_initial_call=True,
)
def download_template(n):
    sample = pd.DataFrame([
        {
            "policy_id":        "POL-0001",
            "line_of_business": "Auto",
            "state":            "CA",
            "written_premium":  1200.00,
            "claim_id":         "CLM-0001",
            "incurred_loss":    840.00,
            "status":           "Closed",
            "peril":            "Collision",
            "fraud_flag":       0,
        },
        {
            "policy_id":        "POL-0002",
            "line_of_business": "Homeowners",
            "state":            "TX",
            "written_premium":  2400.00,
            "claim_id":         "",
            "incurred_loss":    0,
            "status":           "",
            "peril":            "",
            "fraud_flag":       0,
        },
    ])
    return dcc.send_data_frame(sample.to_csv, "insuriq_template.csv", index=False)


# ── parse and analyze upload ──────────────────────────────────────────────────

@callback(
    Output("upload-status",     "children"),
    Output("upload-kpis",       "children"),
    Output("upload-lob-bar",    "figure"),
    Output("upload-lr-bar",     "figure"),
    Output("upload-status-bar", "figure"),
    Output("upload-peril-bar",  "figure"),
    Output("upload-preview",    "children"),
    Input("upload-data", "contents"),
    State("upload-data", "filename"),
    prevent_initial_call=True,
)
def process_upload(contents, filename):
    ef = empty_fig()

    if contents is None:
        return "", [], ef, ef, ef, ef, ""

    # decode
    try:
        content_type, content_string = contents.split(",")
        decoded = base64.b64decode(content_string)
        df = pd.read_csv(io.StringIO(decoded.decode("utf-8")))
    except Exception as e:
        alert = dbc.Alert(f"Could not parse file: {e}", color="danger", dismissable=True)
        return alert, [], ef, ef, ef, ef, ""

    # check required cols
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        alert = dbc.Alert(
            f"Missing required columns: {', '.join(missing)}. Download the template to see the correct format.",
            color="warning", dismissable=True,
        )
        return alert, [], ef, ef, ef, ef, ""

    df["written_premium"] = pd.to_numeric(df["written_premium"], errors="coerce").fillna(0)
    df["incurred_loss"]   = pd.to_numeric(df["incurred_loss"],   errors="coerce").fillna(0)
    df["fraud_flag"]      = pd.to_numeric(df.get("fraud_flag", 0), errors="coerce").fillna(0)

    n_rows       = len(df)
    total_prem   = df["written_premium"].sum()
    total_loss   = df["incurred_loss"].sum()
    loss_ratio   = total_loss / total_prem if total_prem > 0 else 0
    n_claims     = df["incurred_loss"].gt(0).sum()

    status_msg = dbc.Alert(
        [html.I(className="bi bi-check-circle me-2"),
         f"Loaded {filename} successfully. {n_rows:,} rows detected."],
        color="success", dismissable=True,
    )

    # ── KPIs ────────────────────────────────────────────────────────────────
    lr_color = BRAND if loss_ratio < 0.60 else (WARNING if loss_ratio < 0.75 else DANGER)

    def kpi(title, value, sub, color=BRAND):
        return dbc.Col(dbc.Card([
            dbc.CardBody([
                html.Div(title, className="small fw-semibold", style={"color": MUTED}),
                html.Div(value, className="fs-5 fw-bold mt-1", style={"color": DARK}),
                html.Div(sub,   className="small mt-1",        style={"color": color}),
                html.Div(style={
                    "height": "3px",
                    "background": f"linear-gradient(90deg, {color}, transparent)",
                    "borderRadius": "2px", "marginTop": "10px",
                }),
            ], className="p-3"),
        ], className="shadow-sm border-0"), width=3)

    kpis = [
        kpi("Total Rows",        f"{n_rows:,}",             "uploaded",           BRAND),
        kpi("Written Premium",   f"${total_prem/1e3:.1f}K", "total",              BRAND),
        kpi("Incurred Loss",     f"${total_loss/1e3:.1f}K", "total",              DANGER),
        kpi("Loss Ratio",        f"{loss_ratio*100:.1f}%",  "overall",            lr_color),
    ]

    # ── LOB premium bar ──────────────────────────────────────────────────────
    if "line_of_business" in df.columns:
        lob_df = df.groupby("line_of_business")["written_premium"].sum().reset_index()
        lob_df = lob_df.sort_values("written_premium", ascending=False)
        lob_bar = go.Figure(go.Bar(
            x    = lob_df["line_of_business"],
            y    = lob_df["written_premium"],
            marker_color = [LOB_COLORS.get(lb, BRAND) for lb in lob_df["line_of_business"]],
            hovertemplate = "<b>%{x}</b><br>Premium: $%{y:,.0f}<extra></extra>",
        ))
        lob_bar.update_layout(
            **CHART_LAYOUT,
            xaxis = dict(title="", gridcolor=GRID),
            yaxis = dict(title="Written Premium ($)", gridcolor=GRID, zeroline=False),
            bargap = 0.3,
        )

        lr_df = df.groupby("line_of_business").agg(
            premium=("written_premium", "sum"),
            loss=("incurred_loss", "sum"),
        ).reset_index()
        lr_df["lr"] = lr_df["loss"] / lr_df["premium"].replace(0, float("nan")) * 100
        lr_df = lr_df.sort_values("lr", ascending=False)
        lr_colors = [BRAND if r < 60 else (WARNING if r < 75 else DANGER) for r in lr_df["lr"]]

        lr_bar = go.Figure(go.Bar(
            x    = lr_df["line_of_business"],
            y    = lr_df["lr"],
            marker_color = lr_colors,
            hovertemplate = "<b>%{x}</b><br>Loss Ratio: %{y:.1f}%<extra></extra>",
        ))
        lr_bar.add_hline(y=75, line_dash="dash", line_color=WARNING, opacity=0.7)
        lr_bar.update_layout(
            **CHART_LAYOUT,
            xaxis = dict(title="", gridcolor=GRID),
            yaxis = dict(title="Loss Ratio %", gridcolor=GRID, zeroline=False),
            bargap = 0.3,
        )
    else:
        lob_bar = empty_fig("No line_of_business column found")
        lr_bar  = empty_fig("No line_of_business column found")

    # ── status bar ───────────────────────────────────────────────────────────
    if "status" in df.columns:
        st_df = df["status"].value_counts().reset_index()
        st_df.columns = ["status", "count"]
        status_bar = go.Figure(go.Bar(
            x    = st_df["status"],
            y    = st_df["count"],
            marker_color = BRAND,
            hovertemplate = "<b>%{x}</b><br>Count: %{y:,}<extra></extra>",
        ))
        status_bar.update_layout(
            **CHART_LAYOUT,
            xaxis = dict(title="", gridcolor=GRID),
            yaxis = dict(title="Claims", gridcolor=GRID, zeroline=False),
            bargap = 0.3,
        )
    else:
        status_bar = empty_fig("No status column found")

    # ── peril bar ────────────────────────────────────────────────────────────
    if "peril" in df.columns:
        peril_df = df.groupby("peril")["incurred_loss"].sum().reset_index()
        peril_df = peril_df.sort_values("incurred_loss", ascending=True).tail(12)
        peril_bar = go.Figure(go.Bar(
            x    = peril_df["incurred_loss"],
            y    = peril_df["peril"],
            orientation  = "h",
            marker_color = BRAND,
            hovertemplate = "<b>%{y}</b><br>Loss: $%{x:,.0f}<extra></extra>",
        ))
        peril_bar.update_layout(
            **CHART_LAYOUT,
            xaxis = dict(title="Incurred Loss ($)", gridcolor=GRID, zeroline=False),
            yaxis = dict(title="",                  gridcolor=GRID),
        )
    else:
        peril_bar = empty_fig("No peril column found")

    # ── preview table ────────────────────────────────────────────────────────
    preview_df = df.head(50)
    header_style = {
        "backgroundColor": "#f8fafc", "fontWeight": "600",
        "fontSize": "11px", "padding": "8px 10px",
        "borderBottom": f"2px solid {BRAND}", "color": DARK,
        "whiteSpace": "nowrap",
    }
    cell_style = {
        "fontSize": "11px", "padding": "6px 10px",
        "borderBottom": f"1px solid {GRID}", "color": DARK,
        "whiteSpace": "nowrap",
    }

    header_row = html.Tr([html.Th(col, style=header_style) for col in preview_df.columns])
    data_rows  = [
        html.Tr([html.Td(str(v), style=cell_style) for v in row])
        for row in preview_df.values
    ]
    table = html.Table(
        [html.Thead(header_row), html.Tbody(data_rows)],
        style={"width": "100%", "borderCollapse": "collapse"},
    )

    return status_msg, kpis, lob_bar, lr_bar, status_bar, peril_bar, table