"""
app.py
InsurIQ -- Main entry point with sidebar navigation.
"""

import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import base64
import io
import pandas as pd
from datetime import date

import dash
import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, State, callback
from components.theme import BRAND, BRAND_DK, SIDEBAR_BG, BG, BORDER, MUTED, DARK, CARD_BG
from data.db import write_upload_data, reset_to_synthetic

app = dash.Dash(
    __name__,
    use_pages=True,
    external_stylesheets=[
        dbc.themes.LUX,
        dbc.icons.BOOTSTRAP,
        "https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap",
    ],
    suppress_callback_exceptions=True,
    title="InsurIQ",
)

server = app.server

NAV_ITEMS = [
    {"name": "Overview",          "path": "/",              "icon": "bi-speedometer2"},
    {"name": "Profitability",     "path": "/profitability", "icon": "bi-graph-up-arrow"},
    {"name": "Triangles",         "path": "/triangles",     "icon": "bi-table"},
    {"name": "Claims",            "path": "/claims",        "icon": "bi-clipboard2-pulse"},
    {"name": "Geography",         "path": "/geography",     "icon": "bi-map"},
    {"name": "Distribution",      "path": "/distribution",  "icon": "bi-diagram-3"},
    {"name": "Portfolio",         "path": "/portfolio",     "icon": "bi-briefcase"},
    {"name": "Anomaly Detection", "path": "/anomaly",       "icon": "bi-exclamation-triangle"},
]

HEADER_HEIGHT = "56px"
SIDEBAR_W     = "240px"


def make_nav_item(item, active=False):
    indicator_color = BRAND if active else "transparent"
    bg_color        = "rgba(0,179,134,0.10)" if active else "transparent"
    text_color      = "#ffffff" if active else "rgba(255,255,255,0.55)"
    icon_color      = BRAND if active else "rgba(255,255,255,0.40)"
    font_weight     = "600" if active else "500"

    return dcc.Link(
        html.Div([
            # left active bar
            html.Div(style={
                "width":        "3px",
                "borderRadius": "0 3px 3px 0",
                "background":   indicator_color,
                "alignSelf":    "stretch",
                "marginRight":  "14px",
                "flexShrink":   "0",
                "transition":   "background 0.2s",
            }),
            html.I(className=item["icon"], style={
                "fontSize":    "15px",
                "marginRight": "10px",
                "color":       icon_color,
                "transition":  "color 0.2s",
                "width":       "18px",
                "textAlign":   "center",
            }),
            html.Span(item["name"], style={
                "fontSize":   "13px",
                "fontWeight": font_weight,
                "color":      text_color,
                "transition": "color 0.2s",
            }),
        ], style={
            "display":       "flex",
            "alignItems":    "center",
            "padding":       "9px 16px 9px 0",
            "borderRadius":  "0 8px 8px 0",
            "marginBottom":  "2px",
            "cursor":        "pointer",
            "background":    bg_color,
            "marginRight":   "12px",
            "transition":    "background 0.2s",
        }),
        href=item["path"],
        style={"textDecoration": "none", "display": "block"},
    )


def make_sidebar(pathname="/"):
    nav_links = [make_nav_item(item, active=(pathname == item["path"])) for item in NAV_ITEMS]

    return html.Div([

        # top green accent line
        html.Div(style={
            "position":   "absolute",
            "top":        "0",
            "left":       "0",
            "right":      "0",
            "height":     "3px",
            "background": f"linear-gradient(90deg, {BRAND} 0%, {BRAND_DK} 100%)",
        }),

        # logo block
        html.Div([
            html.Div([
                html.Div(style={
                    "width":          "32px",
                    "height":         "32px",
                    "borderRadius":   "10px",
                    "background":     f"linear-gradient(135deg, {BRAND} 0%, {BRAND_DK} 100%)",
                    "display":        "flex",
                    "alignItems":     "center",
                    "justifyContent": "center",
                    "marginRight":    "10px",
                    "flexShrink":     "0",
                    "boxShadow":      f"0 4px 12px rgba(0,179,134,0.35)",
                }, children=[
                    html.Span("IQ", style={
                        "color":      "white",
                        "fontSize":   "12px",
                        "fontWeight": "800",
                        "letterSpacing": "-0.5px",
                    })
                ]),
                html.Div([
                    html.Span("Insur", style={
                        "color":      "rgba(255,255,255,0.90)",
                        "fontWeight": "700",
                        "fontSize":   "18px",
                        "letterSpacing": "-0.3px",
                    }),
                    html.Span("IQ", style={
                        "color":      BRAND,
                        "fontWeight": "800",
                        "fontSize":   "18px",
                        "letterSpacing": "-0.3px",
                    }),
                ]),
            ], style={"display": "flex", "alignItems": "center"}),

            html.P("Insurance Analytics", style={
                "fontSize":      "10px",
                "color":         "rgba(255,255,255,0.22)",
                "margin":        "6px 0 0 42px",
                "letterSpacing": "0.5px",
                "textTransform": "uppercase",
            }),
        ], style={
            "padding":      "24px 20px 18px",
            "borderBottom": "1px solid rgba(255,255,255,0.06)",
            "marginBottom": "16px",
        }),

        # nav section label
        html.P("NAVIGATION", style={
            "fontSize":      "9px",
            "fontWeight":    "700",
            "color":         "rgba(255,255,255,0.18)",
            "letterSpacing": "1.2px",
            "padding":       "0 20px",
            "marginBottom":  "6px",
            "marginTop":     "0",
        }),

        # nav links (no left padding — active bar goes flush to left edge)
        html.Nav(id="sidebar-nav", children=nav_links, style={"paddingRight": "0"}),

        # divider
        html.Hr(style={
            "borderColor": "rgba(255,255,255,0.06)",
            "margin":      "16px 16px 14px",
        }),

        # data source section
        html.P("DATA SOURCE", style={
            "fontSize":      "9px",
            "fontWeight":    "700",
            "color":         "rgba(255,255,255,0.18)",
            "letterSpacing": "1.2px",
            "padding":       "0 20px",
            "marginBottom":  "10px",
        }),

        dcc.Upload(
            id="sidebar-upload",
            children=html.Div([
                html.I(className="bi bi-cloud-upload", style={
                    "fontSize":    "13px",
                    "marginRight": "8px",
                    "color":       BRAND,
                }),
                html.Span("Upload CSV", style={
                    "fontSize":   "12px",
                    "fontWeight": "500",
                    "color":      BRAND,
                }),
            ], style={
                "display":      "flex",
                "alignItems":   "center",
                "padding":      "9px 14px",
                "borderRadius": "8px",
                "border":       f"1px solid rgba(0,179,134,0.30)",
                "cursor":       "pointer",
                "margin":       "0 14px",
                "background":   "rgba(0,179,134,0.07)",
            }),
            multiple=False,
        ),

        html.Div(id="sidebar-data-status", style={"padding": "8px 14px 4px", "fontSize": "10px"}),

        html.Div([
            html.Button(
                [html.I(className="bi bi-download me-1"), "Template"],
                id="sidebar-template-btn",
                style={
                    "background": "none", "border": "none",
                    "color":      "rgba(255,255,255,0.28)",
                    "fontSize":   "10px", "cursor": "pointer", "padding": "0",
                },
            ),
            html.Span("·", style={"color": "rgba(255,255,255,0.15)", "margin": "0 6px"}),
            html.Button(
                [html.I(className="bi bi-arrow-counterclockwise me-1"), "Reset"],
                id="sidebar-reset-btn",
                style={
                    "background": "none", "border": "none",
                    "color":      "rgba(255,255,255,0.28)",
                    "fontSize":   "10px", "cursor": "pointer", "padding": "0",
                },
            ),
        ], style={"display": "flex", "alignItems": "center", "padding": "4px 14px 16px"}),

        dcc.Download(id="sidebar-template-download"),

        # version footer
        html.Div([
            html.Div(style={
                "width":        "6px",
                "height":       "6px",
                "borderRadius": "50%",
                "background":   BRAND,
                "marginRight":  "8px",
                "flexShrink":   "0",
                "boxShadow":    f"0 0 6px rgba(0,179,134,0.6)",
            }),
            html.Span("InsurIQ v1.0", style={
                "fontSize": "10px",
                "color":    "rgba(255,255,255,0.20)",
            }),
        ], style={
            "position":   "absolute",
            "bottom":     "20px",
            "left":       "20px",
            "display":    "flex",
            "alignItems": "center",
        }),

    ], style={
        "width":      SIDEBAR_W,
        "minHeight":  "100vh",
        "background": f"linear-gradient(180deg, {SIDEBAR_BG} 0%, #0a1520 100%)",
        "position":   "fixed",
        "top":        "0",
        "left":       "0",
        "zIndex":     "200",
        "overflowY":  "auto",
        "overflowX":  "hidden",
    })


def make_header(pathname="/"):
    page_name = "Overview"
    page_icon = "bi-speedometer2"
    for item in NAV_ITEMS:
        if item["path"] == pathname:
            page_name = item["name"]
            page_icon = item["icon"]
            break

    today = date.today().strftime("%b %d, %Y")

    return html.Div([

        # left: page title
        html.Div([
            html.I(className=page_icon, style={
                "fontSize":    "16px",
                "color":       BRAND,
                "marginRight": "10px",
            }),
            html.Span(page_name, style={
                "fontSize":   "15px",
                "fontWeight": "700",
                "color":      DARK,
                "letterSpacing": "-0.2px",
            }),
        ], style={"display": "flex", "alignItems": "center"}),

        # right: date + data badge
        html.Div([
            html.Div(id="header-data-badge", children=[
                html.Div(style={
                    "width":        "7px",
                    "height":       "7px",
                    "borderRadius": "50%",
                    "background":   BRAND,
                    "marginRight":  "7px",
                    "boxShadow":    f"0 0 6px rgba(0,179,134,0.7)",
                }),
                html.Span("Synthetic Data", style={
                    "fontSize":   "11px",
                    "fontWeight": "500",
                    "color":      MUTED,
                }),
            ], style={
                "display":      "flex",
                "alignItems":   "center",
                "padding":      "5px 12px",
                "borderRadius": "20px",
                "background":   "#f0fdf4",
                "border":       "1px solid rgba(0,179,134,0.20)",
                "marginRight":  "16px",
            }),

            html.Div([
                html.I(className="bi bi-calendar3", style={
                    "fontSize":    "11px",
                    "color":       MUTED,
                    "marginRight": "6px",
                }),
                html.Span(today, style={
                    "fontSize":   "12px",
                    "color":      MUTED,
                    "fontWeight": "500",
                }),
            ], style={"display": "flex", "alignItems": "center"}),
        ], style={"display": "flex", "alignItems": "center"}),

    ], style={
        "position":       "fixed",
        "top":            "0",
        "left":           SIDEBAR_W,
        "right":          "0",
        "height":         HEADER_HEIGHT,
        "background":     CARD_BG,
        "borderBottom":   f"1px solid {BORDER}",
        "zIndex":         "199",
        "display":        "flex",
        "alignItems":     "center",
        "justifyContent": "space-between",
        "padding":        "0 28px",
        "boxShadow":      "0 1px 4px rgba(0,0,0,0.04)",
    })


app.layout = html.Div([
    dcc.Location(id="url", refresh=False),
    dcc.Store(id="data-source-store", data="synthetic"),

    # sidebar rendered once; nav updated via callback
    make_sidebar(),

    # top header bar — updated via callback
    html.Div(id="top-header"),

    # main content
    html.Div(
        dash.page_container,
        style={
            "marginLeft":  SIDEBAR_W,
            "paddingTop":  HEADER_HEIGHT,
            "minHeight":   "100vh",
            "background":  BG,
        },
    ),
], style={"fontFamily": "Inter, system-ui, sans-serif"})


# ── URL-driven updates ─────────────────────────────────────────────────────────

@app.callback(
    Output("sidebar-nav",  "children"),
    Output("top-header",   "children"),
    Input("url",           "pathname"),
)
def update_on_navigate(pathname):
    nav = [make_nav_item(item, active=(pathname == item["path"])) for item in NAV_ITEMS]
    header = make_header(pathname)
    return nav, header


# ── upload callback ────────────────────────────────────────────────────────────

@app.callback(
    Output("sidebar-data-status", "children"),
    Output("data-source-store",   "data"),
    Output("header-data-badge",   "children"),
    Input("sidebar-upload",       "contents"),
    State("sidebar-upload",       "filename"),
    prevent_initial_call=True,
)
def handle_upload(contents, filename):
    if not contents:
        return "", "synthetic", _synth_badge()
    try:
        _, content_string = contents.split(",")
        decoded = base64.b64decode(content_string)
        df = pd.read_csv(io.StringIO(decoded.decode("utf-8")))
        df["written_premium"] = pd.to_numeric(df.get("written_premium", 0), errors="coerce").fillna(0)
        df["incurred_loss"]   = pd.to_numeric(df.get("incurred_loss",   0), errors="coerce").fillna(0)
        df["fraud_flag"]      = pd.to_numeric(df.get("fraud_flag",       0), errors="coerce").fillna(0)
        write_upload_data(df)
        short = filename[:20] + "..." if len(filename) > 20 else filename
        sidebar_badge = html.Div([
            html.Div(style={
                "width": "6px", "height": "6px", "borderRadius": "50%",
                "background": BRAND, "marginRight": "6px", "flexShrink": "0", "marginTop": "2px",
            }),
            html.Span(short, style={"color": BRAND, "fontSize": "10px", "wordBreak": "break-all"}),
        ], style={"display": "flex", "alignItems": "flex-start"})
        header_badge = _upload_badge(short)
        return sidebar_badge, "upload", header_badge
    except Exception as e:
        err = html.Span(f"Failed: {str(e)[:30]}", style={"color": "#ef4444", "fontSize": "10px"})
        return err, "synthetic", _synth_badge()


@app.callback(
    Output("sidebar-data-status", "children", allow_duplicate=True),
    Output("data-source-store",   "data",     allow_duplicate=True),
    Output("header-data-badge",   "children", allow_duplicate=True),
    Input("sidebar-reset-btn",    "n_clicks"),
    prevent_initial_call=True,
)
def handle_reset(n):
    if n:
        reset_to_synthetic()
    sidebar_badge = html.Div([
        html.Div(style={
            "width": "6px", "height": "6px", "borderRadius": "50%",
            "background": "rgba(255,255,255,0.25)", "marginRight": "6px",
        }),
        html.Span("Synthetic data active", style={"color": "rgba(255,255,255,0.28)", "fontSize": "10px"}),
    ], style={"display": "flex", "alignItems": "center"})
    return sidebar_badge, "synthetic", _synth_badge()


@app.callback(
    Output("sidebar-template-download", "data"),
    Input("sidebar-template-btn",       "n_clicks"),
    prevent_initial_call=True,
)
def download_template(n):
    sample = pd.DataFrame([
        {"policy_id": "POL-0001", "line_of_business": "Auto",       "state": "CA", "written_premium": 1200.00, "claim_id": "CLM-0001", "incurred_loss": 840.00,  "status": "Closed", "peril": "Collision", "fraud_flag": 0},
        {"policy_id": "POL-0002", "line_of_business": "Homeowners", "state": "TX", "written_premium": 2400.00, "claim_id": "",         "incurred_loss": 0,       "status": "",       "peril": "",          "fraud_flag": 0},
    ])
    return dcc.send_data_frame(sample.to_csv, "insuriq_template.csv", index=False)


# ── badge helpers ──────────────────────────────────────────────────────────────

def _synth_badge():
    return [
        html.Div(style={
            "width": "7px", "height": "7px", "borderRadius": "50%",
            "background": BRAND, "marginRight": "7px",
            "boxShadow": "0 0 6px rgba(0,179,134,0.7)",
        }),
        html.Span("Synthetic Data", style={"fontSize": "11px", "fontWeight": "500", "color": MUTED}),
    ]


def _upload_badge(name):
    return [
        html.Div(style={
            "width": "7px", "height": "7px", "borderRadius": "50%",
            "background": "#f59e0b", "marginRight": "7px",
            "boxShadow": "0 0 6px rgba(245,158,11,0.7)",
        }),
        html.Span(name, style={"fontSize": "11px", "fontWeight": "500", "color": MUTED}),
    ]


if __name__ == "__main__":
    app.run(debug=True)
