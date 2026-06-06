"""
components/filters.py
Global filter bar for InsurIQ.
Year, Line of Business and State dropdowns used across all pages.
"""

import dash_bootstrap_components as dbc
from dash import html, dcc
from data.db import get_available_years, get_available_states, get_available_lines


def build_filters(page_id="overview"):
    """
    Returns a filter bar with Year, LOB and State dropdowns.
    page_id is used to namespace component IDs so each page
    can have its own filter without ID conflicts.
    """
    years  = get_available_years()
    states = get_available_states()
    lines  = get_available_lines()

    year_options  = [{"label": y, "value": y} for y in years]
    state_options = [{"label": s, "value": s} for s in states]
    line_options  = [{"label": l, "value": l} for l in lines]

    filter_style = {
        "background":   "#ffffff",
        "border":       "none",
        "borderRadius": "8px",
        "boxShadow":    "0 1px 4px rgba(0,0,0,0.08)",
        "padding":      "12px 20px",
        "marginBottom": "20px",
    }

    label_style = {
        "fontSize":     "11px",
        "fontWeight":   "600",
        "color":        "#6c757d",
        "textTransform": "uppercase",
        "letterSpacing": "0.5px",
        "marginBottom": "4px",
    }

    return html.Div([
        dbc.Row([
            dbc.Col([
                html.P("Year", style=label_style),
                dcc.Dropdown(
                    id=f"{page_id}-filter-year",
                    options=year_options,
                    value=None,
                    multi=True,
                    placeholder="All Years",
                    clearable=True,
                    style={"fontSize": "13px"},
                ),
            ], xs=12, sm=4, lg=3),

            dbc.Col([
                html.P("Line of Business", style=label_style),
                dcc.Dropdown(
                    id=f"{page_id}-filter-lob",
                    options=line_options,
                    value=None,
                    multi=True,
                    placeholder="All Lines",
                    clearable=True,
                    style={"fontSize": "13px"},
                ),
            ], xs=12, sm=4, lg=5),

            dbc.Col([
                html.P("State", style=label_style),
                dcc.Dropdown(
                    id=f"{page_id}-filter-state",
                    options=state_options,
                    value=None,
                    multi=True,
                    placeholder="All States",
                    clearable=True,
                    style={"fontSize": "13px"},
                ),
            ], xs=12, sm=4, lg=4),
        ], className="g-3"),
    ], style=filter_style)