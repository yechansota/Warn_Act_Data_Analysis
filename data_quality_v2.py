"""
Data quality revision (December 2026).

Reads warn_clean.csv (left unchanged) and writes:
  - warn_clean_v2.csv        : analysis file after the three removals below
  - data_quality_log.csv     : every removed row with the reason
  - 01_kpi_summary_v2.csv    : headline KPIs recomputed on warn_clean_v2.csv

Removals:
  1. Exact duplicate records (same worksite, notice date, layoff date,
     layoff count, city, county, and TWC received date). The first
     occurrence is kept.
  2. Year-typo records already flagged in warn_clean.csv (flag_year_typo = 1).
  3. Implausible layoff dates: layoff date more than 5 years before the
     notice date (for example, a 2020 notice with a 2010 layoff date).

Usage:  python data_quality_v2.py
"""
import numpy as np
import pandas as pd

SRC = "warn_clean.csv"
DUP_KEYS = ["JOB_SITE_NAME", "NOTICE_DATE", "LayOff_Date", "layoff_count",
            "CITY_NAME", "COUNTY_NAME", "WFDD_RECEIVED_DATE"]
MAX_GAP_DAYS = 5 * 365

df = pd.read_csv(SRC, dtype=str)
log = []

# 1. Exact duplicates
dup_mask = df.duplicated(subset=DUP_KEYS, keep="first")
log.append(df[dup_mask].assign(removal_reason="exact duplicate record"))
df = df[~dup_mask]

# 2. Year typos flagged upstream
typo_mask = df["flag_year_typo"] == "1"
log.append(df[typo_mask].assign(removal_reason="year typo (flag_year_typo = 1)"))
df = df[~typo_mask]

# 3. Implausible layoff dates
notice = pd.to_datetime(df["NOTICE_DATE"], errors="coerce")
layoff = pd.to_datetime(df["LayOff_Date"], errors="coerce")
gap = (notice - layoff).dt.days
bad_mask = gap > MAX_GAP_DAYS
log.append(df[bad_mask].assign(removal_reason="layoff date more than 5 years before notice date"))
df = df[~bad_mask]

df.to_csv("warn_clean_v2.csv", index=False)
log_df = pd.concat(log)
log_df[["removal_reason"] + [c for c in log_df.columns if c != "removal_reason"]].to_csv(
    "data_quality_log.csv", index=False)

# Recomputed KPIs
valid = df[df["flag_valid"] == "1"]
lead = valid["lead_days"].astype(float)
kpi = pd.DataFrame({
    "metric": [
        "Total WARN filings",
        "Valid filings (used in compliance analysis)",
        "Retroactive filings (exception clause)",
        "Total workers displaced",
        "Average notice lead time (days, valid only)",
        "% filed under 60-day legal threshold",
        "% of filings with a classified industry",
    ],
    "value": [
        len(df),
        len(valid),
        int((df["flag_retroactive"] == "1").sum()),
        df["layoff_count"].astype(float).sum(),
        round(lead.mean(), 1),
        round((lead < 60).mean() * 100, 1),
        round((df["industry_final"] != "Unknown").mean() * 100, 1),
    ],
})
kpi.to_csv("01_kpi_summary_v2.csv", index=False)

print(log_df["removal_reason"].value_counts().to_string())
print(kpi.to_string(index=False))
