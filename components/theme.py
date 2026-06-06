"""
components/theme.py
InsurIQ design system — green dominant brand.
"""

BRAND    = "#00b386"
BRAND_DK = "#007a5e"
BRAND_LT = "#e6f7f3"
GREEN_2  = "#34d399"
GREEN_3  = "#059669"
GREEN_4  = "#00cfaa"
GREEN_5  = "#6ee7b7"

WARNING  = "#f59e0b"
DANGER   = "#ef4444"
INFO     = "#0ea5e9"
PURPLE   = "#8b5cf6"

DARK     = "#1a2332"
MUTED    = "#6b7280"
BORDER   = "#e5e7eb"
BG       = "#f4f6f9"
CARD_BG  = "#ffffff"
GRID     = "#f0f2f5"

SIDEBAR_BG = "#0f1923"

# ── design tokens ──────────────────────────────────────────────────────────────

CHART_H = 320  # standard chart height across all pages

CARD_STYLE = {
    "background":   CARD_BG,
    "borderRadius": "12px",
    "boxShadow":    "0 2px 12px rgba(0,0,0,0.06)",
    "border":       "1px solid rgba(0,0,0,0.04)",
    "padding":      "20px",
    "height":       "100%",
}

TABLE_HEADER = {
    "backgroundColor": "#f8fafc",
    "fontWeight":      "700",
    "fontSize":        "11px",
    "padding":         "10px 14px",
    "borderBottom":    f"2px solid {BRAND}",
    "color":           MUTED,
    "textTransform":   "uppercase",
    "letterSpacing":   "0.5px",
}

TABLE_CELL = {
    "fontSize":     "13px",
    "padding":      "10px 14px",
    "borderBottom": f"1px solid {GRID}",
    "color":        DARK,
}

# ── LOB / expense colours ──────────────────────────────────────────────────────

LOB_COLORS = {
    "Auto":                BRAND,
    "Homeowners":          GREEN_3,
    "Commercial Property": INFO,
    "General Liability":   PURPLE,
    "Workers Comp":        DANGER,
}

EXPENSE_COLORS = {
    "Commission":  BRAND,
    "Salaries":    GREEN_3,
    "Technology":  INFO,
    "Marketing":   PURPLE,
    "Operations":  WARNING,
    "Overhead":    "#94a3b8",
}

# ── Plotly base layout ─────────────────────────────────────────────────────────

CHART_LAYOUT = dict(
    paper_bgcolor=CARD_BG,
    plot_bgcolor=CARD_BG,
    font=dict(
        family="Inter, system-ui, sans-serif",
        size=12,
        color="#374151",
    ),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1,
        bgcolor="rgba(0,0,0,0)",
        font=dict(size=11),
    ),
    hoverlabel=dict(
        bgcolor=DARK,
        bordercolor=DARK,
        font=dict(size=12, color="white"),
    ),
    margin=dict(l=48, r=24, t=32, b=48),
)
