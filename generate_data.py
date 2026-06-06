"""
InsurIQ -- Synthetic Insurance Data Generator
Run: py generate_data.py
"""

import random
from datetime import date, timedelta
import numpy as np
import pandas as pd
from faker import Faker
from sqlalchemy import create_engine

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
Faker.seed(SEED)
fake = Faker("en_US")

DB_PATH       = "insuriq.db"
NUM_AGENCIES  = 200
NUM_CUSTOMERS = 40_000
NUM_POLICIES  = 50_000
CLAIM_FREQ    = 0.36

LINES = ["Auto", "Homeowners", "Commercial Property", "General Liability", "Workers Comp"]

STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]

PREMIUM_RANGES = {
    "Auto":                (800,    2_500),
    "Homeowners":          (1_200,  4_000),
    "Commercial Property": (3_000, 15_000),
    "General Liability":   (2_000,  8_000),
    "Workers Comp":        (1_500,  6_000),
}

BASE_LR_2021 = {
    "Auto":                0.700,
    "Homeowners":          0.615,
    "Commercial Property": 0.585,
    "General Liability":   0.640,
    "Workers Comp":        0.740,
}
YOY_DRIFT = 0.025

PERILS = {
    "Auto":                ["Collision", "Comprehensive", "Liability"],
    "Homeowners":          ["Fire", "Water", "Wind", "Theft", "Liability"],
    "Commercial Property": ["Fire", "Water", "Wind", "Vandalism", "Business Interruption"],
    "General Liability":   ["Bodily Injury", "Property Damage", "Personal Injury", "Advertising Injury"],
    "Workers Comp":        ["Injury", "Occupational Disease", "Death", "Disability"],
}

CHANNELS   = ["Independent Agent", "Captive", "Direct", "Broker"]
CHAN_W      = [0.40, 0.25, 0.20, 0.15]
AGE_BANDS  = ["18-25", "26-35", "36-50", "51-65", "65+"]
AGE_W      = [0.10, 0.20, 0.35, 0.25, 0.10]
EXPENSE_TYPES = ["Commission", "Salaries", "Technology", "Marketing", "Operations", "Overhead"]
LOB_W      = [0.35, 0.30, 0.15, 0.12, 0.08]

TARGET_RANGES = {
    "Auto":                "68-72%",
    "Homeowners":          "58-65%",
    "Commercial Property": "55-62%",
    "General Liability":   "60-68%",
    "Workers Comp":        "70-78%",
}


def rand_date(start, end):
    span = (end - start).days
    return start + timedelta(days=random.randint(0, max(span, 0)))


def build_agencies():
    print("  Building agencies...")
    rows = []
    for i in range(1, NUM_AGENCIES + 1):
        rows.append({
            "agency_id":   f"AGY-{i:04d}",
            "agency_name": fake.company() + " Insurance",
            "state":       random.choice(STATES),
            "channel":     random.choices(CHANNELS, weights=CHAN_W)[0],
            "active_since": rand_date(date(2010, 1, 1), date(2020, 12, 31)).isoformat(),
        })
    return pd.DataFrame(rows)


def build_customers():
    print("  Building customers...")
    rows = []
    for i in range(1, NUM_CUSTOMERS + 1):
        tenure = round(random.uniform(0.5, 15.0), 1)
        rows.append({
            "customer_id":   f"CUS-{i:05d}",
            "state":         random.choice(STATES),
            "age_band":      random.choices(AGE_BANDS, weights=AGE_W)[0],
            "tenure_years":  tenure,
            "renewal_count": int(tenure),
            "churned":       int(random.random() < 0.15),
        })
    return pd.DataFrame(rows)


def build_policies(agencies, customers):
    print("  Building policies...")
    agency_ids   = agencies["agency_id"].tolist()
    customer_ids = customers["customer_id"].tolist()
    ref_today    = date(2025, 1, 1)
    rows = []
    for i in range(1, NUM_POLICIES + 1):
        lob      = random.choices(LINES, weights=LOB_W)[0]
        eff_date = rand_date(date(2021, 1, 1), date(2024, 12, 31))
        exp_date = eff_date + timedelta(days=365)
        if exp_date > ref_today:
            status = "Active"
        else:
            status = random.choices(
                ["Expired", "Non-renewed", "Cancelled"],
                weights=[0.70, 0.15, 0.15],
            )[0]
        lo, hi = PREMIUM_RANGES[lob]
        rows.append({
            "policy_id":        f"POL-{i:05d}",
            "line_of_business": lob,
            "state":            random.choice(STATES),
            "agency_id":        random.choice(agency_ids),
            "effective_date":   eff_date.isoformat(),
            "expiration_date":  exp_date.isoformat(),
            "written_premium":  round(random.uniform(lo, hi), 2),
            "status":           status,
            "customer_id":      random.choice(customer_ids),
            "territory_code":   f"{random.randint(10, 99)}",
        })
    return pd.DataFrame(rows)


def calibrate_losses(claims, policies):
    claims   = claims.copy()
    policies = policies.copy()
    claims["_acc_yr"]   = pd.to_datetime(claims["accident_date"]).dt.year
    policies["_eff_yr"] = pd.to_datetime(policies["effective_date"]).dt.year
    ep = policies.groupby(["line_of_business", "_eff_yr"])["written_premium"].sum()
    for lob in LINES:
        for yr in [2021, 2022, 2023, 2024]:
            target_lr = BASE_LR_2021[lob] + YOY_DRIFT * (yr - 2021)
            try:
                earned = ep.loc[(lob, yr)]
            except KeyError:
                continue
            target_loss = target_lr * earned
            mask        = (claims["line_of_business"] == lob) & (claims["_acc_yr"] == yr)
            cur_loss    = claims.loc[mask, "incurred_loss"].sum()
            if cur_loss > 0:
                scale = target_loss / cur_loss
                claims.loc[mask, "incurred_loss"] = (
                    claims.loc[mask, "incurred_loss"] * scale
                ).round(2)
    claims.drop(columns=["_acc_yr"], inplace=True)
    return claims


def build_claims(policies):
    print("  Sampling claimable policies...")
    rng = np.random.default_rng(SEED)
    claimable = policies.sample(frac=CLAIM_FREQ, random_state=SEED).reset_index(drop=True)
    n = len(claimable)

    eff_dates = pd.to_datetime(claimable["effective_date"])
    exp_dates = pd.to_datetime(claimable["expiration_date"])
    cap       = pd.Timestamp("2024-12-31")
    exp_dates = exp_dates.clip(upper=cap)

    eff_ord = eff_dates.map(lambda d: d.toordinal()).to_numpy()
    exp_ord = exp_dates.map(lambda d: d.toordinal()).to_numpy()
    yr_end_ord = np.array([
    date(eff_dates.iloc[i].year, 12, 31).toordinal() for i in range(n)
    ])
    cap_ord = np.minimum(exp_ord, yr_end_ord)
    spans   = np.maximum(cap_ord - eff_ord, 1)
    acc_ord = eff_ord + (rng.random(n) * spans).astype(int)
    acc_dates = pd.to_datetime([date.fromordinal(int(o)).isoformat() for o in acc_ord])

    rep_deltas = rng.integers(0, 31, n)
    rep_dates  = acc_dates + pd.to_timedelta(rep_deltas, unit="D")

    ref_ts   = pd.Timestamp("2025-01-01")
    days_ago = (ref_ts - rep_dates).days

    print("  Generating claim statuses...")
    statuses    = []
    close_dates = []
    for i in range(n):
        ds = int(days_ago[i])
        rd = rep_dates[i]
        if ds > 540:
            s = random.choices(["Closed", "Reopened"], weights=[0.90, 0.10])[0]
        elif ds > 90:
            s = random.choices(["Open", "Closed", "Litigation"], weights=[0.30, 0.60, 0.10])[0]
        else:
            s = random.choices(["Open", "Litigation"], weights=[0.85, 0.15])[0]
        statuses.append(s)
        if s in ("Closed", "Reopened"):
            cd = rd + timedelta(days=random.randint(30, 540))
            close_dates.append(pd.Timestamp(cd).strftime("%Y-%m-%d"))
        else:
            close_dates.append(None)

    statuses_arr = np.array(statuses)
    raw_loss     = rng.lognormal(mean=8.5, sigma=1.1, size=n)
    raw_loss     = np.clip(raw_loss, 500, 600_000)

    lob_arr  = claimable["line_of_business"].to_numpy()
    perils   = [random.choice(PERILS[lob]) for lob in lob_arr]
    adj_pool = [f"ADJ-{j:03d}" for j in range(1, 51)]
    adj_idx  = rng.integers(0, 50, n)
    adjs     = [adj_pool[k] for k in adj_idx]
    fraud    = (rng.random(n) < 0.03).astype(int)

    df = pd.DataFrame({
        "claim_id":       [f"CLM-{i+1:05d}" for i in range(n)],
        "policy_id":      claimable["policy_id"].values,
        "accident_date":  acc_dates.strftime("%Y-%m-%d"),
        "report_date":    rep_dates.strftime("%Y-%m-%d"),
        "close_date":     close_dates,
        "status":         statuses_arr,
        "peril":          perils,
        "incurred_loss":  raw_loss.round(2),
        "paid_loss":      0.0,
        "reserve_amount": 0.0,
        "allocated_loss_adjustment_expense": 0.0,
        "salvage_recovery": 0.0,
        "fraud_flag":     fraud,
        "adjuster_id":    adjs,
        "state":          claimable["state"].values,
        "line_of_business": lob_arr,
    })

    auto_mask    = df["line_of_business"] == "Auto"
    salvage_mask = (rng.random(n) < 0.15) & auto_mask.to_numpy()
    salvage_cnt  = salvage_mask.sum()
    df.loc[salvage_mask, "salvage_recovery"] = (
        df.loc[salvage_mask, "incurred_loss"] * rng.uniform(0.02, 0.10, salvage_cnt)
    ).round(2)

    print("  Calibrating losses to target loss ratios...")
    df = calibrate_losses(df, policies)

    rng2 = np.random.default_rng(SEED + 1)
    m    = len(df)
    pr   = np.where(
        df["status"].to_numpy() == "Closed",
        rng2.uniform(0.85, 1.00, m),
        rng2.uniform(0.00, 0.70, m),
    )
    df["paid_loss"]      = (df["incurred_loss"] * pr).round(2)
    df["reserve_amount"] = np.where(
        df["status"].to_numpy() == "Closed",
        0.0,
        (df["incurred_loss"] - df["paid_loss"]).round(2),
    )
    df["allocated_loss_adjustment_expense"] = (
        df["incurred_loss"] * rng2.uniform(0.08, 0.12, m)
    ).round(2)

    return df


def build_expenses():
    print("  Building expenses...")
    BASE = {
        "Auto":                {"Commission": 50_000, "Salaries": 80_000, "Technology": 20_000, "Marketing": 30_000, "Operations": 25_000, "Overhead": 15_000},
        "Homeowners":          {"Commission": 45_000, "Salaries": 70_000, "Technology": 18_000, "Marketing": 25_000, "Operations": 20_000, "Overhead": 12_000},
        "Commercial Property": {"Commission": 60_000, "Salaries": 90_000, "Technology": 25_000, "Marketing": 20_000, "Operations": 30_000, "Overhead": 18_000},
        "General Liability":   {"Commission": 40_000, "Salaries": 65_000, "Technology": 15_000, "Marketing": 15_000, "Operations": 18_000, "Overhead": 10_000},
        "Workers Comp":        {"Commission": 35_000, "Salaries": 60_000, "Technology": 12_000, "Marketing": 10_000, "Operations": 15_000, "Overhead": 8_000},
    }
    rng  = np.random.default_rng(SEED + 99)
    rows = []
    eid  = 1
    for yr in range(2021, 2025):
        for mo in range(1, 13):
            period = date(yr, mo, 1).isoformat()
            for lob in LINES:
                for et in EXPENSE_TYPES:
                    base   = BASE[lob][et]
                    growth = 1 + 0.03 * (yr - 2021)
                    noise  = rng.uniform(0.85, 1.15)
                    rows.append({
                        "expense_id":       eid,
                        "period":           period,
                        "line_of_business": lob,
                        "expense_type":     et,
                        "amount":           round(base * growth * noise, 2),
                    })
                    eid += 1
    return pd.DataFrame(rows)


def print_verification(agencies, customers, policies, claims, expenses):
    print("\n" + "=" * 65)
    print("VERIFICATION SUMMARY")
    print("=" * 65)
    print(f"\nRow Counts")
    print(f"  Agencies  : {len(agencies):>8,}")
    print(f"  Customers : {len(customers):>8,}")
    print(f"  Policies  : {len(policies):>8,}")
    print(f"  Claims    : {len(claims):>8,}")
    print(f"  Expenses  : {len(expenses):>8,}")

    freq = len(claims) / len(policies) * 100
    print(f"\nClaim Frequency : {freq:.1f}%   (target 35 to 38%)")

    policies = policies.copy()
    claims   = claims.copy()
    policies["_yr"] = pd.to_datetime(policies["effective_date"]).dt.year
    claims["_yr"]   = pd.to_datetime(claims["accident_date"]).dt.year

    ep   = policies.groupby(["line_of_business", "_yr"])["written_premium"].sum()
    loss = claims.groupby(["line_of_business", "_yr"])["incurred_loss"].sum()

    print("\nLoss Ratio by LOB and Accident Year")
    hdr = f"{'LOB':<25} {'2021':>7} {'2022':>7} {'2023':>7} {'2024':>7}   Target"
    print(hdr)
    print("-" * len(hdr))
    for lob in LINES:
        row = f"{lob:<25}"
        for yr in [2021, 2022, 2023, 2024]:
            try:
                lr = loss.loc[(lob, yr)] / ep.loc[(lob, yr)] * 100
                row += f"  {lr:>5.1f}%"
            except KeyError:
                row += f"  {'N/A':>6}"
        row += f"   {TARGET_RANGES[lob]}"
        print(row)

    print("\nPolicy Status Mix")
    for status, cnt in policies["status"].value_counts().items():
        print(f"  {status:<15} {cnt:>7,}  ({cnt/len(policies)*100:.1f}%)")

    print("\nClaim Status Mix")
    for status, cnt in claims["status"].value_counts().items():
        print(f"  {status:<12} {cnt:>7,}  ({cnt/len(claims)*100:.1f}%)")

    fraud_cnt = claims["fraud_flag"].sum()
    print(f"\nFraud Flags : {fraud_cnt:,}  ({fraud_cnt/len(claims)*100:.1f}%)   (target ~3%)")

    print("\n" + "=" * 65)


def main():
    print("InsurIQ Data Generator")
    print("=" * 40)
    agencies  = build_agencies()
    customers = build_customers()
    policies  = build_policies(agencies, customers)
    claims    = build_claims(policies)
    expenses  = build_expenses()

    print(f"\nWriting to {DB_PATH}...")
    engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
    agencies.to_sql("agencies",   engine, if_exists="replace", index=False)
    customers.to_sql("customers", engine, if_exists="replace", index=False)
    policies.to_sql("policies",   engine, if_exists="replace", index=False)
    claims.to_sql("claims",       engine, if_exists="replace", index=False)
    expenses.to_sql("expenses",   engine, if_exists="replace", index=False)
    print("Database written successfully.")

    print_verification(agencies, customers, policies, claims, expenses)


if __name__ == "__main__":
    main()