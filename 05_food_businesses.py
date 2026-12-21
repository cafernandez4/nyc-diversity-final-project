"""Step 5: food businesses by ZIP code, 2000, 2010 and 2023 (ZIP Business Patterns).

Counts establishments with paid employees:
  restaurants  = NAICS 722  (food services and drinking places)
  food_stores  = NAICS 4451 + 4452 (grocery and specialty food stores)
"""
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw" / "zbp", ROOT / "data"
zl = pd.read_csv(DATA / "nyc_zctas.csv", dtype=str)

rows = []
for yy, snap in [("00", "2000"), ("10", "2006-2010"), ("23", "2019-2023")]:
    d = pd.read_csv(RAW / f"zbp{yy}detail.txt", dtype={"zip": str, "naics": str},
                    usecols=["zip", "naics", "est"], encoding="latin-1")
    d = d[d.zip.isin(zl.zcta)]
    six = d[d.naics.str.fullmatch(r"\d{6}")]  # 6-digit industries, same level every year
    r = pd.DataFrame({
        "restaurants": six[six.naics.str.startswith("722")].groupby("zip").est.sum(),
        "food_stores": six[six.naics.str[:4].isin(["4451", "4452"])].groupby("zip").est.sum(),
        "all_establishments": d[d.naics.str.startswith("--")].set_index("zip").est,
    }).fillna(0)
    r["snapshot"], r["business_year"] = snap, "20" + yy
    rows.append(r.rename_axis("zcta").reset_index())

food = pd.concat(rows, ignore_index=True)
food.to_csv(DATA / "food_businesses.csv", index=False)
print(food.groupby("business_year")[["restaurants", "food_stores", "all_establishments"]].sum())
