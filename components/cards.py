"""
components/cards.py
InsurIQ — shared card builder functions used across all pages.
"""

import dash_bootstrap_components as dbc
from dash import html, dcc
from components.theme import BRAND, DARK, MUTED, CARD_BG, GRID, CHART_H


# ── reusable card wrappers ────────────────────────────────────────────────────

def kpi_card(title, value, subtitle="", color=BRAND, icon="bi-graph-up", width=3):
    """
    Premium KPI card: coloured icon badge on the left, big value text,
    contextual subtitle, and a gradient accent bar at the bottom.
    """
    return dbc.Col(
        html.Div([
            html.Div([
                # coloured icon badge
                html.Div(
                    html.I(className=f"bi {icon}",
                           style={"fontSize": "17px", "color": "white"}),
                    style={
                        "width":          "44px",
                        "height":         "44px",
                        "borderRadius":   "12px",
                        "background":     f"linear-gradient(135deg, {color}, {color}bb)",
                        "display":        "flex",
                        "alignItems":     "center",
                        "justifyContent": "center",
                        "flexShrink":     "0",
                        "boxShadow":      f"0 4px 12px {color}40",
                    },
                ),
                # text block
                html.Div([
                    html.Div(title, style={
                        "fontSize":      "11px",
                        "fontWeight":    "600",
                        "color":         MUTED,
                        "textTransform": "uppercase",
                        "letterSpacing": "0.5px",
                        "marginBottom":  "4px",
                    }),
                    html.Div(value, style={
                        "fontSize":      "24px",
                        "fontWeight":    "800",
                        "color":         DARK,
                        "lineHeight":    "1.1",
                        "letterSpacing": "-0.5px",
                    }),
                    html.Div(subtitle, style={
                        "fontSize":  "11px",
                        "color":     MUTED,
                        "marginTop": "4px",
                    }) if subtitle else None,
                ], style={"marginLeft": "14px", "flex": "1", "minWidth": "0"}),
            ], style={"display": "flex", "alignItems": "center"}),

            # bottom gradient accent
            html.Div(style={
                "height":       "3px",
                "background":   f"linear-gradient(90deg, {color}, transparent)",
                "borderRadius": "2px",
                "marginTop":    "18px",
            }),
        ], style={
            "background":   CARD_BG,
            "borderRadius": "12px",
            "padding":      "20px",
            "boxShadow":    "0 2px 12px rgba(0,0,0,0.06)",
            "border":       "1px solid rgba(0,0,0,0.04)",
            "height":       "100%",
        }),
        width=width,
    )


def chart_card(title, figure_id, height=CHART_H, subtitle=None, width=6):
    """
    Consistent chart card: gradient top accent, title + optional subtitle,
    dcc.Graph with loading spinner.
    """
    return dbc.Col(
        html.Div([
            # top accent bar
            html.Div(style={
                "height":       "3px",
                "background":   f"linear-gradient(90deg, {BRAND}, transparent)",
                "borderRadius": "2px",
                "marginBottom": "14px",
            }),
            # title block
            html.P(title, style={
                "fontSize":     "13px",
                "fontWeight":   "700",
                "color":        DARK,
                "marginBottom": "2px" if subtitle else "4px",
                "marginTop":    "0",
            }),
            html.P(subtitle, style={
                "fontSize":     "11px",
                "color":        MUTED,
                "marginBottom": "4px",
                "marginTop":    "0",
            }) if subtitle else None,
            # graph
            dcc.Loading(
                dcc.Graph(
                    id=figure_id,
                    config={"displayModeBar": False},
                    style={"height": f"{height}px"},
                ),
                type="circle",
                color=BRAND,
            ),
        ], style={
            "background":   CARD_BG,
            "borderRadius": "12px",
            "padding":      "20px",
            "boxShadow":    "0 2px 12px rgba(0,0,0,0.06)",
            "border":       "1px solid rgba(0,0,0,0.04)",
            "height":       "100%",
        }),
        width=width,
    )


def content_card(title, content_id, subtitle=None, width=12, max_height=None):
    """
    Card for non-graph HTML content (tables, ranked lists, etc.).
    Renders an html.Div with `id=content_id` inside the card body.
    """
    inner = {"overflowY": "auto"}
    if max_height:
        inner["maxHeight"] = f"{max_height}px"

    return dbc.Col(
        html.Div([
            html.Div(style={
                "height":       "3px",
                "background":   f"linear-gradient(90deg, {BRAND}, transparent)",
                "borderRadius": "2px",
                "marginBottom": "14px",
            }),
            html.P(title, style={
                "fontSize":     "13px",
                "fontWeight":   "700",
                "color":        DARK,
                "marginBottom": "2px" if subtitle else "12px",
                "marginTop":    "0",
            }),
            html.P(subtitle, style={
                "fontSize":     "11px",
                "color":        MUTED,
                "marginBottom": "12px",
                "marginTop":    "0",
            }) if subtitle else None,
            html.Div(id=content_id, style=inner),
        ], style={
            "background":   CARD_BG,
            "borderRadius": "12px",
            "padding":      "20px",
            "boxShadow":    "0 2px 12px rgba(0,0,0,0.06)",
            "border":       "1px solid rgba(0,0,0,0.04)",
            "height":       "100%",
        }),
        width=width,
    )
