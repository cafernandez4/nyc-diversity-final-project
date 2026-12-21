"""Step 1: list NYC ZCTAs and extract 2019-2023 ACS tables for them.

A ZCTA counts as NYC when most of its land area lies in the five NYC counties
(Bronx 36005, Kings 36047, New York 36061, Queens 36081, Richmond 36085).
"""
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw", ROOT / "data"
NYC = {"36005": "Bronx", "36047": "Brooklyn", "36061": "Manhattan",
       "36081": "Queens", "36085": "Staten Island"}

rel = pd.read_csv(RAW / "tab20_zcta520_county20_natl.txt", sep="|", dtype=str,
                  encoding="utf-8-sig")
rel = rel[rel.GEOID_ZCTA5_20.notna() & (rel.GEOID_ZCTA5_20 != "")]
rel["land"] = rel.AREALAND_PART.astype(float)
tot = rel.groupby("GEOID_ZCTA5_20").land.sum()
nyc = rel[rel.GEOID_COUNTY_20.isin(NYC)].copy()
nyc["share"] = nyc.land / nyc.GEOID_ZCTA5_20.map(tot)
# borough = county with the largest land part
best = nyc.sort_values("share", ascending=False).drop_duplicates("GEOID_ZCTA5_20")
shr = nyc.groupby("GEOID_ZCTA5_20").share.sum()
best = best[best.GEOID_ZCTA5_20.map(shr) > 0.5]
zctas = pd.DataFrame({"zcta": best.GEOID_ZCTA5_20,
                      "borough": best.GEOID_COUNTY_20.map(NYC)}).sort_values("zcta")
zctas.to_csv(DATA / "nyc_zctas.csv", index=False)
print(len(zctas), "NYC ZCTAs")
print(zctas.borough.value_counts())

keep = set("860Z200US" + zctas.zcta)
for t in ["b01003", "b05002", "b05005", "b05006", "c16001", "b25064"]:
    rows = []
    with open(RAW / f"acsdt5y2023-{t}.dat") as fh:
        header = fh.readline().rstrip("\n").split("|")
        for line in fh:
            if line[:14] in keep:
                rows.append(line.rstrip("\n").split("|"))
    df = pd.DataFrame(rows, columns=header)
    df.insert(0, "zcta", df.GEO_ID.str[-5:])
    df.to_csv(DATA / f"acs2023_{t}_nyc.csv", index=False)
    print(t, df.shape)
