"""Step 7: relate immigration change to eight areas of city life, by ZCTA.

Unit: NYC ZCTAs with at least 2,000 residents in every snapshot.

Immigration measures
  fb_change_per100   change in foreign-born residents per 100 residents at the start
  turnover           dissimilarity between the origin mix at the start and at the end
                     (0 = same mix of countries, 1 = completely different)
  recent_share       share of residents born abroad who entered the US in 2010 or later
                     (2019-2023 only)

Each area is compared with the immigration measures using Spearman rank
correlation across ZCTAs: it says whether neighborhoods with more immigration
change also changed more in that area, not that immigration caused it.
"""
import json
import geopandas as gpd
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "output"
OUT.mkdir(exist_ok=True)
S0, S1, S2 = "2000", "2006-2010", "2019-2023"
MIN_POP = 2000

panel = pd.read_csv(DATA / "zcta_panel.csv", dtype={"zcta": str})
orig = pd.read_csv(DATA / "origins_long.csv", dtype={"zcta": str})
det = pd.read_csv(DATA / "origins_detail_1023.csv", dtype={"zcta": str})
food = pd.read_csv(DATA / "food_businesses.csv", dtype={"zcta": str})
cons = pd.read_csv(DATA / "construction.csv", dtype={"zcta": str})
cuis = pd.read_csv(DATA / "cuisine_by_zcta.csv", dtype={"zcta": str})
sch = pd.read_csv(DATA / "schools_by_zcta.csv", dtype={"zcta": str})
geo = gpd.read_file(DATA / "nyc_zctas.geojson")

# ------------------------------------------------------------ neighborhood names
nta = gpd.read_file(ROOT / "raw" / "geo" / "nta2020.geojson").to_crs(2263)
nta = nta[nta.ntatype == "0"][["ntaname", "geometry"]]
ov = gpd.overlay(geo[["zcta", "geometry"]], nta, how="intersection", keep_geom_type=True)
ov["a"] = ov.area
ov = ov.sort_values("a", ascending=False)
names = ov.groupby("zcta").ntaname.apply(lambda s: " / ".join(list(dict.fromkeys(s))[:2]))
geo["neighborhood"] = geo.zcta.map(names).fillna("")

# ------------------------------------------------------------ wide panel
w = panel.pivot(index="zcta", columns="snapshot")
def col(name, snap): return w[(name, snap)]

z = pd.DataFrame(index=w.index)
z["borough"] = col("borough", S2).fillna(col("borough", S0))
for tag, s in [("00", S0), ("10", S1), ("23", S2)]:
    z[f"pop_{tag}"] = col("population", s)
    z[f"fb_{tag}"] = col("foreign_born", s)
    z[f"fb_share_{tag}"] = col("fb_share", s)
    z[f"non_english_{tag}"] = col("lang_non_english_share", s)
    z[f"limited_english_{tag}"] = col("limited_english_share", s)
    z[f"rent_{tag}"] = col("median_gross_rent_2023usd", s)
    for g in ["spanish", "indo_european", "asian_pacific", "other"]:
        z[f"lang_{g}_{tag}"] = col(f"lang_{g}_share", s)
z = z[(z[["pop_00", "pop_10", "pop_23"]].min(axis=1) >= MIN_POP)].copy()
z.insert(0, "neighborhood", z.index.map(names).fillna(""))

# recent arrivals (2019-2023): foreign-born who entered 2010 or later
b5 = pd.read_csv(DATA / "acs2023_b05005_nyc.csv", dtype={"zcta": str}).set_index("zcta")
z["recent_arrivals_23"] = pd.to_numeric(b5.B05005_E004, errors="coerce")
z["recent_share_of_fb_23"] = z.recent_arrivals_23 / z.fb_23
z["recent_per100_23"] = z.recent_arrivals_23 / z.pop_23 * 100

# ------------------------------------------------------------ origins
named = orig[~orig.origin.str.startswith("Other")]
def largest(s):
    x = named[named.snapshot == s].sort_values("count", ascending=False).drop_duplicates("zcta").set_index("zcta")
    tot = orig[orig.snapshot == s].groupby("zcta")["count"].sum()
    return x.origin, x["count"] / tot
for tag, s in [("00", S0), ("10", S1), ("23", S2)]:
    z[f"largest_{tag}"], z[f"largest_share_{tag}"] = largest(s)
z["largest_changed"] = z.largest_00 != z.largest_23

def turnover(a, b):
    sh = orig[orig.snapshot.isin([a, b])].pivot_table(index="zcta", columns=["snapshot", "origin"],
                                                       values="count", aggfunc="sum").fillna(0)
    pa = sh[a].div(sh[a].sum(axis=1), axis=0)
    pb = sh[b].div(sh[b].sum(axis=1), axis=0)
    return (pa - pb).abs().sum(axis=1) / 2
z["turnover_00_23"] = turnover(S0, S2)
z["turnover_00_10"] = turnover(S0, S1)
z["turnover_10_23"] = turnover(S1, S2)

z["fb_change_per100_00_23"] = (z.fb_23 - z.fb_00) / z.pop_00 * 100
z["fb_change_per100_00_10"] = (z.fb_10 - z.fb_00) / z.pop_00 * 100
z["fb_change_per100_10_23"] = (z.fb_23 - z.fb_10) / z.pop_10 * 100

# ------------------------------------------------------------ areas (change)
z["pop_growth_00_23"] = z.pop_23 / z.pop_00 - 1
z["non_english_change_00_23"] = z.non_english_23 - z.non_english_00
z["rent_change_00_23"] = z.rent_23 / z.rent_00 - 1
f = food.pivot(index="zcta", columns="snapshot", values=["restaurants", "food_stores"])
for tag, s in [("00", S0), ("10", S1), ("23", S2)]:
    z[f"restaurants_{tag}"] = f[("restaurants", s)]
    z[f"food_stores_{tag}"] = f[("food_stores", s)]
    z[f"food_biz_{tag}"] = z[f"restaurants_{tag}"] + z[f"food_stores_{tag}"]
    z[f"food_biz_per1k_{tag}"] = z[f"food_biz_{tag}"] / z[f"pop_{tag}"] * 1000
z["food_biz_change_00_23"] = z.food_biz_23 / z.food_biz_00 - 1
c = cons.set_index("zcta")
z["units_2000_stock"] = c.units_built_to_2000
z["units_built_01_10"] = c.units_built_2001_2010
z["units_built_11_23"] = c.units_built_2011_2023
z["new_units_per100_01_23"] = (c.units_built_2001_2010 + c.units_built_2011_2023) / c.units_built_to_2000 * 100
s_ = sch.set_index("zcta")
z["school_enrollment"] = s_.enrollment
z["ell_share"] = s_.ell_share

# ------------------------------------------------------------ associations
def rho(x, y, mask=None):
    d = pd.DataFrame({"x": x, "y": y}).replace([np.inf, -np.inf], np.nan).dropna()
    if mask is not None:
        d = d[mask.reindex(d.index).fillna(False)]
    return round(d.x.rank().corr(d.y.rank()), 2), len(d)

areas = []
def add(area, kind, measure, ycol, xcol, period, note="", mask=None):
    r, n = rho(z[xcol], z[ycol], mask)
    unit = {"fb_share_change_00_23": "pts", "non_english_change_00_23": "pts", "asian_lang_change_00_23": "pts",
            "spanish_change_00_23": "pts", "pop_growth_00_23": "pct", "rent_change_00_23": "pct",
            "food_biz_change_00_23": "pct", "new_units_per100_01_23": "per100", "ell_share": "share"}[ycol]
    areas.append(dict(area=area, kind=kind, measure=measure, period=period, compared_with=xcol, y_col=ycol,
                      unit=unit, rho=r, n=n, note=note))

z["fb_share_change_00_23"] = z.fb_share_23 - z.fb_share_00
for x in ["fb_change_per100_00_23", "turnover_00_23"]:
    add("Population and origin", "change", "Foreign-born share of residents, change in points",
        "fb_share_change_00_23", x, "2000 → 2019-2023")
    add("Neighborhood growth", "change", "Population, % change", "pop_growth_00_23", x, "2000 → 2019-2023")
    add("Language at home", "change", "Residents 5+ speaking a language other than English, change in points",
        "non_english_change_00_23", x, "2000 → 2019-2023")
    add("Housing costs", "change", "Median gross rent in 2023 dollars, % change", "rent_change_00_23", x,
        "2000 → 2019-2023")
    add("Food businesses", "change", "Restaurants and food stores, % change", "food_biz_change_00_23", x,
        "2000 → 2023", mask=z.food_biz_00 >= 10)
    add("Construction", "change", "Housing units built 2001-2023 per 100 units standing in 2000",
        "new_units_per100_01_23", x, "2001 → 2023", mask=z.units_2000_stock >= 500)
add("Schools", "today", "English language learners, share of students in schools located there (2021-22)",
    "ell_share", "recent_per100_23", "2021-22 vs 2019-2023", mask=z.school_enrollment >= 300)
add("Schools", "today", "English language learners, share of students in schools located there (2021-22)",
    "ell_share", "fb_share_23", "2021-22 vs 2019-2023", mask=z.school_enrollment >= 300)
# language matched to origin: Asian/Pacific languages vs Asia-born, Spanish vs Spanish-speaking Latin America
reg = orig.copy()
reg["grp"] = np.where(reg.region == "Asia", "asia", np.where(reg.region.isin(["Central America", "South America"])
                      | reg.origin.isin(["Dominican Republic", "Cuba"]), "latam", "rest"))
rg = reg.groupby(["zcta", "snapshot", "grp"])["count"].sum().unstack([1, 2]).fillna(0)
z["asia_born_change_per100_00_23"] = (rg[(S2, "asia")] - rg[(S0, "asia")]).reindex(z.index) / z.pop_00 * 100
z["latam_born_change_per100_00_23"] = (rg[(S2, "latam")] - rg[(S0, "latam")]).reindex(z.index) / z.pop_00 * 100
z["asian_lang_change_00_23"] = z.lang_asian_pacific_23 - z.lang_asian_pacific_00
z["spanish_change_00_23"] = z.lang_spanish_23 - z.lang_spanish_00
add("Language at home", "change", "Asian and Pacific Island languages, change in points",
    "asian_lang_change_00_23", "asia_born_change_per100_00_23", "2000 → 2019-2023")
add("Language at home", "change", "Spanish at home, change in points",
    "spanish_change_00_23", "latam_born_change_per100_00_23", "2000 → 2019-2023")
areas = pd.DataFrame(areas)

# quartile view: median outcome where immigration grew most (top quarter) vs the rest
def quart(row):
    x = z[row.compared_with]
    y = z[{"Foreign-born share of residents, change in points": "fb_share_change_00_23",
           "Population, % change": "pop_growth_00_23",
           "Residents 5+ speaking a language other than English, change in points": "non_english_change_00_23",
           "Median gross rent in 2023 dollars, % change": "rent_change_00_23",
           "Restaurants and food stores, % change": "food_biz_change_00_23",
           "Housing units built 2001-2023 per 100 units standing in 2000": "new_units_per100_01_23",
           "English language learners, share of students in schools located there (2021-22)": "ell_share",
           "Asian and Pacific Island languages, change in points": "asian_lang_change_00_23",
           "Spanish at home, change in points": "spanish_change_00_23"}[row.measure]]
    d = pd.DataFrame({"x": x, "y": y}).replace([np.inf, -np.inf], np.nan).dropna()
    if row.area == "Food businesses":
        d = d[(z.food_biz_00 >= 10).reindex(d.index)]
    if row.area == "Construction":
        d = d[(z.units_2000_stock >= 500).reindex(d.index)]
    if row.area == "Schools":
        d = d[(z.school_enrollment >= 300).reindex(d.index)]
    hi = d.x >= d.x.quantile(0.75)
    return pd.Series({"median_top_quarter": d.y[hi].median(), "median_rest": d.y[~hi].median()})
areas = areas.join(areas.apply(quart, axis=1))

# ------------------------------------------------------------ cuisine vs origin (today)
PAIRS = [("Chinese", ["China"]), ("Mexican", ["Mexico"]), ("Caribbean", ["Jamaica", "Trinidad and Tobago", "Haiti", "Barbados", "Guyana", "Other Caribbean"]),
         ("Latin American", ["Dominican Republic", "Ecuador", "Colombia", "Peru", "El Salvador", "Honduras", "Guatemala", "Venezuela", "Other South America"]),
         ("Bangladeshi", ["Bangladesh"]), ("Indian", ["India"]), ("Korean", ["Korea"]), ("Russian", ["Russia", "Ukraine", "Belarus"]),
         ("Italian", ["Italy"]), ("Polish", ["Poland"]), ("Greek", ["Greece"]), ("Pakistani", ["Pakistan"]), ("Filipino", ["Philippines"]),
         ("Japanese", ["Japan"]), ("Peruvian", ["Peru"]), ("African", ["Ghana", "Nigeria", "Sierra Leone", "Other Africa", "Ethiopia"]),
         ("Middle Eastern", ["Israel", "Lebanon", "Syria", "Jordan", "Iraq", "Other Asia"]), ("Irish", ["Ireland"]),
         ("Thai", ["Thailand"]), ("Vietnamese/Cambodian/Malaysia", ["Vietnam", "Cambodia", "Malaysia"])]
o23 = orig[orig.snapshot == S2].pivot_table(index="zcta", columns="origin", values="count", aggfunc="sum").fillna(0)
ctot = cuis.groupby("zcta").restaurants.sum()
cw = cuis.pivot_table(index="zcta", columns="cuisine", values="restaurants", aggfunc="sum").fillna(0)
cm = []
keep = z[(ctot.reindex(z.index).fillna(0) >= 20)].index
for cuisine, origins in PAIRS:
    if cuisine not in cw.columns:
        continue
    resid = o23.reindex(columns=[o for o in origins if o in o23.columns]).sum(axis=1) / z.pop_23
    share = cw[cuisine] / ctot
    r, n = rho(resid.reindex(keep), share.reindex(keep))
    # share of the city's restaurants of this cuisine in the 20 ZCTAs where the origin is most present
    top = resid.reindex(keep).nlargest(20).index
    cm.append(dict(cuisine=cuisine, origins=", ".join(origins), rho=r, n=n,
                   restaurants=int(cw[cuisine].sum()),
                   share_in_top20=round(cw[cuisine].reindex(top).sum() / cw[cuisine].sum(), 3),
                   residents_share_in_top20=round(o23.reindex(columns=[o for o in origins if o in o23.columns]).sum(axis=1).reindex(top).sum()
                                                  / o23.reindex(columns=[o for o in origins if o in o23.columns]).sum(axis=1).sum(), 3)))
cm = pd.DataFrame(cm).sort_values("rho", ascending=False)

# ------------------------------------------------------------ citywide origins
city = orig.groupby(["snapshot", "origin"])["count"].sum().unstack(0).fillna(0)
city["change_00_23"] = city[S2] - city[S0]
city["pct_change_00_23"] = city[S2] / city[S0] - 1
dcity = det.groupby(["snapshot", "origin"])["count"].sum().unstack(0).fillna(0)
dcity["change_10_23"] = dcity[S2] - dcity[S1]
dcity["pct_change_10_23"] = dcity[S2] / dcity[S1] - 1

trans = z[z.largest_changed].groupby(["largest_00", "largest_23"]).size().sort_values(ascending=False)

# ------------------------------------------------------------ save
z.to_csv(OUT / "zcta_analysis.csv", index_label="zcta")
areas.to_csv(OUT / "area_associations.csv", index=False)
cm.to_csv(OUT / "cuisine_origin_match.csv", index=False)
city.to_csv(OUT / "origins_citywide.csv", index_label="origin")
dcity.to_csv(OUT / "origins_citywide_detail_2010_2023.csv", index_label="origin")
geo[geo.zcta.isin(z.index)].to_crs(4326).to_file(OUT / "zctas_analysis.geojson", driver="GeoJSON")

pd.set_option("display.width", 200)
print("ZCTAs analysed:", len(z), "| residents covered 2019-2023:", int(z.pop_23.sum()))
print("largest group changed:", int(z.largest_changed.sum()))
print(trans.head(15).to_string())
print(areas.to_string())
print(cm.to_string())
print(city.sort_values("change_00_23").round(2).to_string())
print(dcity[dcity[S2] > 5000].sort_values("pct_change_10_23", ascending=False).head(20).round(2).to_string())
print(z.groupby("largest_23").size().sort_values(ascending=False).to_string())
print(z.groupby("largest_00").size().sort_values(ascending=False).to_string())
