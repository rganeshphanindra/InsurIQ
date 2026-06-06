"""
data/db.py
InsurIQ -- SQLAlchemy data access layer.
"""

import sys
sys.path.insert(0, r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ")

import os
import pandas as pd
from sqlalchemy import create_engine, text

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "insuriq.db")

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(f"sqlite:///{os.path.abspath(DB_PATH)}")
    return _engine


# ── data source management ────────────────────────────────────────────────────

def _init_config():
    with get_engine().connect() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS app_config (key TEXT PRIMARY KEY, value TEXT)"))
        conn.execute(text("INSERT OR IGNORE INTO app_config (key, value) VALUES ('data_source', 'synthetic')"))
        conn.commit()


def get_data_source():
    _init_config()
    with get_engine().connect() as conn:
        row = conn.execute(text("SELECT value FROM app_config WHERE key='data_source'")).fetchone()
    return row[0] if row else "synthetic"


def set_data_source(source):
    _init_config()
    with get_engine().connect() as conn:
        conn.execute(text("UPDATE app_config SET value=:v WHERE key='data_source'"), {"v": source})
        conn.commit()


def write_upload_data(df):
    df.to_sql("upload_data", get_engine(), if_exists="replace", index=False)
    set_data_source("upload")


def reset_to_synthetic():
    set_data_source("synthetic")


# ── dropdown helpers ──────────────────────────────────────────────────────────

def get_available_years():
    if get_data_source() == "upload":
        return []
    with get_engine().connect() as conn:
        return pd.read_sql(
            text("SELECT DISTINCT strftime('%Y', effective_date) AS yr FROM policies ORDER BY yr"),
            conn,
        )["yr"].tolist()


def get_available_lines():
    if get_data_source() == "upload":
        with get_engine().connect() as conn:
            return pd.read_sql(
                text("SELECT DISTINCT line_of_business FROM upload_data ORDER BY line_of_business"),
                conn,
            )["line_of_business"].dropna().tolist()
    with get_engine().connect() as conn:
        return pd.read_sql(
            text("SELECT DISTINCT line_of_business FROM policies ORDER BY line_of_business"),
            conn,
        )["line_of_business"].tolist()


def get_available_states():
    if get_data_source() == "upload":
        with get_engine().connect() as conn:
            return pd.read_sql(
                text("SELECT DISTINCT state FROM upload_data ORDER BY state"),
                conn,
            )["state"].dropna().tolist()
    with get_engine().connect() as conn:
        return pd.read_sql(
            text("SELECT DISTINCT state FROM policies ORDER BY state"),
            conn,
        )["state"].tolist()


# ── WHERE builders ────────────────────────────────────────────────────────────

def build_where(years=None, lines=None, states=None, **kwargs):
    """
    WHERE clause for queries joining policies (p).
    State filters on p.state directly since policies has state column.
    Accepts extra kwargs so pages that pass table/date_col do not TypeError.
    """
    conditions, params = [], {}
    if years:
        ph = ", ".join(f":yr{i}" for i in range(len(years)))
        conditions.append(f"strftime('%Y', p.effective_date) IN ({ph})")
        for i, y in enumerate(years):
            params[f"yr{i}"] = str(y)
    if lines:
        ph = ", ".join(f":ln{i}" for i in range(len(lines)))
        conditions.append(f"p.line_of_business IN ({ph})")
        for i, l in enumerate(lines):
            params[f"ln{i}"] = l
    if states:
        ph = ", ".join(f":st{i}" for i in range(len(states)))
        conditions.append(f"p.state IN ({ph})")
        for i, s in enumerate(states):
            params[f"st{i}"] = s
    return ("WHERE " + " AND ".join(conditions)) if conditions else "", params


def build_claims_where(years=None, lines=None, states=None, **kwargs):
    """
    WHERE clause for queries running directly on the claims table.
    Claims has accident_date, line_of_business and state directly.
    """
    conditions, params = [], {}
    if years:
        ph = ", ".join(f":yr{i}" for i in range(len(years)))
        conditions.append(f"strftime('%Y', accident_date) IN ({ph})")
        for i, y in enumerate(years):
            params[f"yr{i}"] = str(y)
    if lines:
        ph = ", ".join(f":ln{i}" for i in range(len(lines)))
        conditions.append(f"line_of_business IN ({ph})")
        for i, l in enumerate(lines):
            params[f"ln{i}"] = l
    if states:
        ph = ", ".join(f":st{i}" for i in range(len(states)))
        conditions.append(f"state IN ({ph})")
        for i, s in enumerate(states):
            params[f"st{i}"] = s
    return ("WHERE " + " AND ".join(conditions)) if conditions else "", params


def build_upload_where(lines=None, states=None):
    conditions, params = [], {}
    if lines:
        ph = ", ".join(f":ln{i}" for i in range(len(lines)))
        conditions.append(f"line_of_business IN ({ph})")
        for i, l in enumerate(lines):
            params[f"ln{i}"] = l
    if states:
        ph = ", ".join(f":st{i}" for i in range(len(states)))
        conditions.append(f"state IN ({ph})")
        for i, s in enumerate(states):
            params[f"st{i}"] = s
    return ("WHERE " + " AND ".join(conditions)) if conditions else "", params


def build_where_expenses(years=None, lines=None):
    """
    WHERE clause for the expenses table.
    Expenses uses a 'period' column — extract year via SUBSTR.
    """
    conditions, params = [], {}
    if years:
        ph = ", ".join(f":yr{i}" for i in range(len(years)))
        conditions.append(f"SUBSTR(CAST(e.period AS TEXT), 1, 4) IN ({ph})")
        for i, y in enumerate(years):
            params[f"yr{i}"] = str(y)
    if lines:
        ph = ", ".join(f":ln{i}" for i in range(len(lines)))
        conditions.append(f"e.line_of_business IN ({ph})")
        for i, l in enumerate(lines):
            params[f"ln{i}"] = l
    return ("WHERE " + " AND ".join(conditions)) if conditions else "", params


def add_conditions(where, params, extra):
    if where:
        return where + f" AND {extra}", params
    return f"WHERE {extra}", params


# ── overview ──────────────────────────────────────────────────────────────────

def get_kpi_summary(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT COUNT(DISTINCT policy_id)                                         AS policies_in_force,
                   SUM(written_premium)                                              AS written_premium,
                   SUM(written_premium) * 0.97                                       AS earned_premium,
                   SUM(incurred_loss)                                                AS incurred_loss,
                   COUNT(DISTINCT CASE WHEN incurred_loss > 0 THEN claim_id END)    AS claim_count,
                   SUM(CASE WHEN fraud_flag = 1 THEN 1 ELSE 0 END)                 AS open_claims,
                   SUM(incurred_loss) / NULLIF(SUM(written_premium), 0)             AS loss_ratio,
                   (SUM(incurred_loss) / NULLIF(SUM(written_premium), 0)) + 0.28   AS combined_ratio
            FROM upload_data {where}
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)

    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT COUNT(DISTINCT p.policy_id)                                          AS policies_in_force,
               SUM(p.written_premium)                                               AS written_premium,
               SUM(p.written_premium) * 0.97                                        AS earned_premium,
               SUM(cl.incurred_loss)                                                AS incurred_loss,
               COUNT(DISTINCT cl.claim_id)                                          AS claim_count,
               SUM(CASE WHEN cl.status = 'Open' THEN 1 ELSE 0 END)                AS open_claims,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0)           AS loss_ratio,
               (SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0)) + 0.28 AS combined_ratio
        FROM policies p
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_monthly_premium_loss(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["month", "earned_premium", "incurred_loss", "loss_ratio"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y-%m', p.effective_date)                        AS month,
               SUM(p.written_premium)                                     AS earned_premium,
               SUM(cl.incurred_loss)                                      AS incurred_loss,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0) AS loss_ratio
        FROM policies p
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY month ORDER BY month
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_premium_by_lob(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT line_of_business, SUM(written_premium) AS premium
            FROM upload_data {where}
            GROUP BY line_of_business ORDER BY premium DESC
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT p.line_of_business, SUM(p.written_premium) AS premium
        FROM policies p
        {where} GROUP BY p.line_of_business ORDER BY premium DESC
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_combined_ratio_by_quarter(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["quarter", "line_of_business", "loss_ratio", "expense_ratio", "combined_ratio"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y', p.effective_date) || '-Q' ||
               ((CAST(strftime('%m', p.effective_date) AS INTEGER) - 1) / 3 + 1)  AS quarter,
               p.line_of_business,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0)           AS loss_ratio,
               0.28                                                                  AS expense_ratio,
               (SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0)) + 0.28  AS combined_ratio
        FROM policies p
        LEFT JOIN claims cl
               ON p.policy_id = cl.policy_id
              AND strftime('%Y', cl.accident_date) = strftime('%Y', p.effective_date)
        {where} GROUP BY quarter, p.line_of_business ORDER BY quarter
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_top_states(years=None, lines=None, states=None, n=5):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT state,
                   SUM(written_premium) AS written_premium,
                   SUM(incurred_loss)   AS incurred_loss,
                   COUNT(claim_id)      AS claim_count
            FROM upload_data {where}
            GROUP BY state ORDER BY written_premium DESC LIMIT {n}
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT p.state,
               SUM(p.written_premium) AS written_premium,
               SUM(cl.incurred_loss)  AS incurred_loss,
               COUNT(cl.claim_id)     AS claim_count
        FROM policies p
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY p.state ORDER BY written_premium DESC LIMIT {n}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_claims_by_status(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT status,
                   COUNT(claim_id)    AS claim_count,
                   SUM(incurred_loss) AS incurred
            FROM upload_data {where}
            GROUP BY status ORDER BY claim_count DESC
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT cl.status,
               COUNT(cl.claim_id)    AS claim_count,
               SUM(cl.incurred_loss) AS incurred
        FROM policies p
        JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY cl.status ORDER BY claim_count DESC
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── profitability ─────────────────────────────────────────────────────────────

def get_loss_ratio_trend(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["year", "line_of_business", "premium", "incurred", "loss_ratio"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y', p.effective_date)                           AS year,
               p.line_of_business,
               SUM(p.written_premium)                                     AS premium,
               SUM(cl.incurred_loss)                                      AS incurred,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0) AS loss_ratio
        FROM policies p
        LEFT JOIN claims cl
               ON p.policy_id = cl.policy_id
              AND strftime('%Y', cl.accident_date) = strftime('%Y', p.effective_date)
        {where} GROUP BY year, p.line_of_business ORDER BY year
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_expense_ratio_by_type(years=None, lines=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["year", "expense_type", "amount"])
    where, params = build_where_expenses(years, lines)
    sql = f"""
        SELECT SUBSTR(CAST(e.period AS TEXT), 1, 4) AS year,
               e.expense_type,
               SUM(e.amount)                        AS amount
        FROM expenses e {where}
        GROUP BY year, e.expense_type ORDER BY year
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_profitability_matrix(years=None, lines=None):
    if get_data_source() == "upload":
        with get_engine().connect() as conn:
            df = pd.read_sql(text("""
                SELECT state,
                       AVG(written_premium)                                        AS avg_premium,
                       SUM(incurred_loss) / NULLIF(SUM(written_premium), 0)       AS loss_ratio,
                       COUNT(DISTINCT policy_id)                                   AS policy_count
                FROM upload_data GROUP BY state
            """), conn)
        df["profitable"] = df["loss_ratio"] < 0.65
        return df
    where, params = build_where(years, lines, None)
    sql = f"""
        SELECT p.state,
               AVG(p.written_premium)                                            AS avg_premium,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0)        AS loss_ratio,
               COUNT(DISTINCT p.policy_id)                                       AS policy_count
        FROM policies p
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY p.state
    """
    with get_engine().connect() as conn:
        df = pd.read_sql(text(sql), conn, params=params)
    df["profitable"] = df["loss_ratio"] < 0.65
    return df


# ── triangles ─────────────────────────────────────────────────────────────────

def get_loss_triangle_data(lob=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["accident_date", "incurred_loss"])
    params = {}
    where = "WHERE p.line_of_business = :lob" if lob else ""
    if lob:
        params["lob"] = lob
    sql = f"""
        SELECT cl.accident_date,
               cl.incurred_loss
        FROM claims cl
        JOIN policies p ON cl.policy_id = p.policy_id
        {where}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── claims ────────────────────────────────────────────────────────────────────

def get_cycle_time(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["quarter", "avg_days"])
    where, params = build_claims_where(years, lines, states)
    where, params = add_conditions(where, params, "close_date IS NOT NULL")
    sql = f"""
        SELECT strftime('%Y', accident_date) || '-Q' ||
               ((CAST(strftime('%m', accident_date) AS INTEGER) - 1) / 3 + 1) AS quarter,
               AVG(julianday(close_date) - julianday(report_date))             AS avg_days
        FROM claims
        {where} GROUP BY quarter ORDER BY quarter
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_severity_by_peril(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT peril,
                   AVG(incurred_loss) AS avg_severity,
                   COUNT(claim_id)    AS claim_count
            FROM upload_data {where} GROUP BY peril ORDER BY avg_severity DESC
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_claims_where(years, lines, states)
    sql = f"""
        SELECT peril,
               AVG(incurred_loss) AS avg_severity,
               COUNT(claim_id)    AS claim_count
        FROM claims
        {where} GROUP BY peril ORDER BY avg_severity DESC
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_claims_aging(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["claim_id", "age_days"])
    where, params = build_claims_where(years, lines, states)
    where, params = add_conditions(where, params, "close_date IS NULL")
    sql = f"""
        SELECT claim_id,
               julianday('now') - julianday(report_date) AS age_days
        FROM claims
        {where}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_reserve_redundancy(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["claim_id", "redundancy"])
    where, params = build_claims_where(years, lines, states)
    sql = f"""
        SELECT claim_id,
               reserve_amount - paid_loss AS redundancy
        FROM claims
        {where}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_fraud_trend(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["year", "total_claims", "fraud_claims"])
    where, params = build_claims_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y', accident_date)                     AS year,
               COUNT(claim_id)                                   AS total_claims,
               SUM(CASE WHEN fraud_flag = 1 THEN 1 ELSE 0 END)  AS fraud_claims
        FROM claims
        {where} GROUP BY year ORDER BY year
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── geography ─────────────────────────────────────────────────────────────────

def get_state_metrics(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT state,
                   SUM(written_premium) AS premium,
                   SUM(incurred_loss)   AS incurred,
                   COUNT(claim_id)      AS claim_count
            FROM upload_data {where} GROUP BY state ORDER BY premium DESC
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT p.state,
               SUM(p.written_premium) AS premium,
               SUM(cl.incurred_loss)  AS incurred,
               COUNT(cl.claim_id)     AS claim_count
        FROM policies p
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY p.state ORDER BY premium DESC
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── distribution ──────────────────────────────────────────────────────────────

def get_channel_performance(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["channel", "premium", "incurred", "policy_count"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT a.channel,
               SUM(p.written_premium) AS premium,
               SUM(cl.incurred_loss)  AS incurred,
               COUNT(p.policy_id)     AS policy_count
        FROM policies p
        JOIN agencies a ON p.agency_id = a.agency_id
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY a.channel ORDER BY premium DESC
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_agency_leaderboard(years=None, lines=None, states=None, n=20):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["agency_id", "agency_name", "channel", "premium", "incurred", "policy_count"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT a.agency_id, a.agency_name, a.channel,
               SUM(p.written_premium) AS premium,
               SUM(cl.incurred_loss)  AS incurred,
               COUNT(p.policy_id)     AS policy_count
        FROM policies p
        JOIN agencies a ON p.agency_id = a.agency_id
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY a.agency_id, a.agency_name, a.channel
        ORDER BY premium DESC LIMIT {n}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── portfolio ─────────────────────────────────────────────────────────────────

def get_pif_trend(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["year", "pif"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y', p.effective_date) AS year,
               COUNT(p.policy_id)               AS pif
        FROM policies p
        {where} GROUP BY year ORDER BY year
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_retention_by_year(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        return pd.DataFrame(columns=["year", "retention_rate"])
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT strftime('%Y', p.effective_date)      AS year,
               1.0 - AVG(CAST(c.churned AS REAL))   AS retention_rate
        FROM policies p
        JOIN customers c ON p.customer_id = c.customer_id
        {where}
        GROUP BY year ORDER BY year
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def get_churn_loss_ratio(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        sql = f"""
            SELECT line_of_business,
                   0.20 AS churn_rate,
                   SUM(incurred_loss) / NULLIF(SUM(written_premium), 0) AS loss_ratio
            FROM upload_data {where} GROUP BY line_of_business
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_where(years, lines, states)
    sql = f"""
        SELECT p.line_of_business,
               AVG(CASE WHEN c.churned = 1 THEN 1.0 ELSE 0.0 END)      AS churn_rate,
               SUM(cl.incurred_loss) / NULLIF(SUM(p.written_premium), 0) AS loss_ratio
        FROM policies p
        JOIN customers c ON p.customer_id = c.customer_id
        LEFT JOIN claims cl ON p.policy_id = cl.policy_id
        {where} GROUP BY p.line_of_business
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# ── anomaly ───────────────────────────────────────────────────────────────────

def get_claims_for_anomaly(years=None, lines=None, states=None):
    if get_data_source() == "upload":
        where, params = build_upload_where(lines, states)
        w = ("AND " + where[6:]) if where else ""
        sql = f"""
            SELECT claim_id, incurred_loss, fraud_flag, status, peril,
                   line_of_business, state, 30.0 AS cycle_days
            FROM upload_data WHERE incurred_loss > 0 {w}
        """
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    where, params = build_claims_where(years, lines, states)
    where, params = add_conditions(where, params, "incurred_loss > 0")
    sql = f"""
        SELECT claim_id, incurred_loss, fraud_flag, status, peril,
            line_of_business, state,
            julianday(COALESCE(close_date, '2025-01-01')) - julianday(report_date) AS cycle_days
        FROM claims
        {where}
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)