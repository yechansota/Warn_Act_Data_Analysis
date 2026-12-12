"""
Notice-timing model (December 2026).

Question: which filings are more likely to give at least 60 days of notice?

Sample : valid filings in warn_clean_v2.csv (run data_quality_v2.py first)
         with a non-missing layoff count.
Outcome: met_60 = 1 if lead_days >= 60.
Model  : logistic regression with industry (reference: Retail_Food),
         log layoff size, and notice-year fixed effects (reference: 2019).
         Standard errors are clustered by normalized company name.
Check  : the same model excluding 2020 (COVID year).

Writes:
  - 07a_notice_model_odds_ratios.csv           (all years)
  - 07b_notice_model_odds_ratios_excl2020.csv  (2020 excluded)

Short notice is not a legal finding of non-compliance: statutory
exceptions (29 U.S.C. 2102(b)) and pay in lieu of notice are not observed.

Usage:  python notice_timing_model.py
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

df = pd.read_csv("warn_clean_v2.csv", dtype=str)
v = df[df["flag_valid"] == "1"].copy()
v["met_60"] = (v["lead_days"].astype(float) >= 60).astype(int)
v["size"] = v["layoff_count"].astype(float)
v = v[v["size"].notna() & (v["size"] > 0)]
v["log_size"] = np.log(v["size"])
v["year"] = v["notice_year"]
v["industry"] = v["industry_final"]
v["cluster"] = pd.factorize(v["company_normalized"].fillna("NA"))[0]


def fit(data, year_ref):
    formula = ("met_60 ~ C(industry, Treatment('Retail_Food')) + log_size"
               f" + C(year, Treatment('{year_ref}'))")
    m = smf.logit(formula, data=data).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": data["cluster"]})
    ci = m.conf_int()
    terms = (m.params.index
             .str.replace(r"C\(industry, Treatment\('Retail_Food'\)\)\[T\.(.*)\]",
                          r"industry: \1 (vs Retail_Food)", regex=True)
             .str.replace(r"C\(year, Treatment\('\d+'\)\)\[T\.(.*)\]",
                          r"year: \1 (vs 2019)", regex=True))
    out = pd.DataFrame({
        "term": terms,
        "odds_ratio": np.exp(m.params.values),
        "ci95_low": np.exp(ci[0].values),
        "ci95_high": np.exp(ci[1].values),
        "p_value": m.pvalues.values,
    }).round(3)
    out["n"] = int(m.nobs)
    out["pseudo_r2"] = round(m.prsquared, 3)
    return out


full = fit(v, "2019")
full.to_csv("07a_notice_model_odds_ratios.csv", index=False)

no2020 = v[v["year"] != "2020"]
excl = fit(no2020, "2019")
excl.to_csv("07b_notice_model_odds_ratios_excl2020.csv", index=False)

print(f"n = {len(v)}, share meeting 60 days = {v['met_60'].mean():.3f}")
print(full.to_string(index=False))
print("\nExcluding 2020:")
print(excl.to_string(index=False))
