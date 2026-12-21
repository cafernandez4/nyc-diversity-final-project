"""Step 6: construction, cuisine and school indicators by ZCTA.

construction  PLUTO (current tax lots): buildings and residential units by year
              built, grouped into 2001-2010 (between snapshots 1 and 2) and
              2011-2023 (between snapshots 2 and 3), plus the housing stock.
cuisine       DOHMH restaurant inspections: one row per restaurant (CAMIS) with
              a real inspection date; cuisine type as recorded by DOHMH.
schools       DOE Demographic Snapshot 2021-22 (English language learners),
              located with the 2019-20 school locations file.
"""
import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw" / "opendata", ROOT / "data"
zl = pd.read_csv(DATA / "nyc_zctas.csv", dtype=str)

# ---------------------------------------------------------------- boundaries
g = gpd.read_file(ROOT / "raw" / "geo" / "cb_2020_us_zcta520_500k.shp")
g = g[g.ZCTA5CE20.isin(zl.zcta)][["ZCTA5CE20", "geometry"]].rename(columns={"ZCTA5CE20": "zcta"})
g = g.merge(zl, on="zcta").to_crs(2263)  # NY State Plane (feet)
g.to_file(DATA / "nyc_zctas.geojson", driver="GeoJSON")

# ---------------------------------------------------------------- construction
p = pd.read_csv(RAW / "pluto_zip_year.csv", dtype={"zipcode": str})
p = p[p.zipcode.isin(zl.zcta)].fillna({"units_res": 0})
p["period"] = pd.cut(p.yearbuilt, [-1, 2000, 2010, 2023, 9999],
                     labels=["built_to_2000", "built_2001_2010", "built_2011_2023", "built_2024_plus"])
units = p.pivot_table(index="zipcode", columns="period", values="units_res", aggfunc="sum",
                      observed=False).add_prefix("units_")
bldg = p.pivot_table(index="zipcode", columns="period", values="buildings", aggfunc="sum",
                     observed=False).add_prefix("bldgs_")
cons = units.join(bldg).fillna(0).rename_axis("zcta").reset_index()
cons.to_csv(DATA / "construction.csv", index=False)

# ---------------------------------------------------------------- cuisine
r = pd.read_csv(RAW / "restaurants.csv", dtype={"zipcode": str, "camis": str})
r = r[r.last_insp.str[:4].astype(int) >= 2000]          # 1900-01-01 = not yet inspected
r = r.sort_values("last_insp").drop_duplicates("camis", keep="last")
r = r[r.zipcode.isin(zl.zcta)]
r.to_csv(DATA / "restaurants_current.csv", index=False)
cz = r.groupby(["zipcode", "cuisine_description"]).size().rename("restaurants").reset_index()
cz.rename(columns={"zipcode": "zcta", "cuisine_description": "cuisine"}).to_csv(
    DATA / "cuisine_by_zcta.csv", index=False)

# ---------------------------------------------------------------- schools
dem = pd.read_csv(RAW / "school_demo_2021_22.csv", dtype=str)
loc = pd.read_csv(RAW / "school_locations_2019_20.csv", dtype=str).dropna(subset=["latitude"])
loc = loc.drop_duplicates("system_code")
s = dem.merge(loc, left_on="dbn", right_on="system_code", how="left")
print("schools with a location:", s.latitude.notna().sum(), "of", len(s))
s = s.dropna(subset=["latitude"])
pts = gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.longitude.astype(float), s.latitude.astype(float)),
                       crs=4326).to_crs(2263)
pts = gpd.sjoin(pts, g[["zcta", "geometry"]], predicate="within", how="inner")
for c in ["total_enrollment", "english_language_learners"]:
    pts[c] = pd.to_numeric(pts[c], errors="coerce")
sc = pts.groupby("zcta").agg(schools=("dbn", "count"), enrollment=("total_enrollment", "sum"),
                             ell=("english_language_learners", "sum")).reset_index()
sc["ell_share"] = sc.ell / sc.enrollment
sc.to_csv(DATA / "schools_by_zcta.csv", index=False)
pts.drop(columns="geometry").to_csv(DATA / "schools_2021_22_located.csv", index=False)

print(cons[[c for c in cons.columns if c.startswith("units")]].sum())
print("restaurants:", len(r), "| cuisines:", r.cuisine_description.nunique())
print("schools:", sc.schools.sum(), "| enrollment:", sc.enrollment.sum(), "| ELL share:",
      round(sc.ell.sum() / sc.enrollment.sum(), 3))
