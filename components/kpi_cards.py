"""
components/kpi_cards.py
InsurIQ -- Reusable KPI card row for the Overview page.
"""

import dash_bootstrap_components as dbc
from dash import html
from components.theme import BRAND, WARNING, DANGER, DARK, MUTED, CARD_BG


def fmt_currency(value):
    if value >= 1_000_000:
        return f"${value/1_000_000:.1f}M"
    if value >= 1_000:
        return f"${value/1_000:.1f}K"
    return f"${value:,.0f}"


def fmt_percent(value):
    return f"{value*100:.1f}%"


def fmt_number(value):
    return f"{value:,.0f}"


def loss_ratio_color(lr):
    if lr < 0.65:
        return BRAND
    if lr < 0.75:
        return WARNING
    return DANGER


def combined_ratio_color(cr):
    if cr < 0.95:
        return BRAND
    if cr < 1.00:
        return WARNING
    return DANGER


def kpi_card(title, value, subtitle="", color=BRAND, icon="bi-graph-up"):
    """Premium KPI card with icon badge, bold value and gradient accent bar."""
    return dbc.Card([
        dbc.CardBody([
            html.Div([
                # icon badge
                html.Div(
                    html.I(className=f"bi {icon}",
                           style={"fontSize": "16px", "color": "white"}),
                    style={
                        "width":          "40px",
                        "height":         "40px",
                        "borderRadius":   "10px",
                        "background":     f"linear-gradient(135deg, {color}, {color}bb)",
                        "display":        "flex",
                        "alignItems":     "center",
                        "justifyContent": "center",
                        "flexShrink":     "0",
                        "boxShadow":      f"0 4px 10px {color}40",
                    },
                ),
                html.Div([
                    html.Div(title, style={
                        "fontSize":      "10px",
                        "fontWeight":    "600",
                        "color":         MUTED,
                        "textTransform": "uppercase",
                        "letterSpacing": "0.5px",
                        "marginBottom":  "3px",
                    }),
                    html.Div(value, style={
                        "fontSize":      "22px",
                        "fontWeight":    "800",
                        "color":         DARK,
                        "lineHeight":    "1.1",
                        "letterSpacing": "-0.5px",
                    }),
                    html.Div(subtitle, style={
                        "fontSize":  "11px",
                        "color":     MUTED,
                        "marginTop": "3px",
                    }) if subtitle else None,
                ], style={"marginLeft": "12px", "flex": "1", "minWidth": "0"}),
            ], style={"display": "flex", "alignItems": "center"}),

            html.Div(style={
                "height":       "3px",
                "background":   f"linear-gradient(90deg, {color}, transparent)",
                "borderRadius": "2px",
                "marginTop":    "16px",
            }),
        ], style={"padding": "18px 20px"}),
    ], style={
        "background":   CARD_BG,
        "border":       "none",
        "borderRadius": "12px",
        "boxShadow":    "0 2px 12px rgba(0,0,0,0.06)",
        "height":       "100%",
        "overflow":     "hidden",
    })


def build_kpi_row(kpi: dict):
    if hasattr(kpi, "iloc"):
        kpi = kpi.iloc[0].to_dict()
    lr = kpi.get("loss_ratio", 0)
    cr = kpi.get("combined_ratio", 0)

    cards = [
        kpi_card("Written Premium",   fmt_currency(kpi.get("written_premium", 0)),  "Total policies written",  BRAND,               "bi-cash-stack"),
        kpi_card("Earned Premium",    fmt_currency(kpi.get("earned_premium",  0)),  "Recognized this period",  BRAND,               "bi-currency-dollar"),
        kpi_card("Loss Ratio",        fmt_percent(lr),                              "Target below 65%",        loss_ratio_color(lr), "bi-shield-exclamation"),
        kpi_card("Combined Ratio",    fmt_percent(cr),                              "Target below 95%",        combined_ratio_color(cr), "bi-pie-chart"),
        kpi_card("Policies in Force", fmt_number(kpi.get("policies_in_force", 0)), "Active policy count",     BRAND,               "bi-file-earmark-check"),
        kpi_card("Open Claims",       fmt_number(kpi.get("open_claims", 0)),       "Pending resolution",      DANGER,              "bi-exclamation-circle"),
    ]

    return dbc.Row(
        [dbc.Col(card, xs=12, sm=6, lg=2) for card in cards],
        className="g-3",
    )
