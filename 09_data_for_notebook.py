"""Step 9: builds the data folder read by the final-project notebook (Spanish names;
step 11, 11_data_en.py, makes the English copy used in this repository).

The Census files have the same columns the notebook would download from the
Census API (variable labels cleaned with clean_label), but they are built from the
Census bulk files, with no key, and only for the 211 ZIP codes (ZCTAs) that have
more than half of their area in the city.
"""
import csv
import io
import json
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA, OUT = ROOT / "raw", ROOT / "data", ROOT / "entrega" / "datos"
META = ROOT / "raw" / "api_labels"          # API variable metadata (no key required)
OUT.mkdir(parents=True, exist_ok=True)

zctas = pd.read_csv(DATA / "nyc_zctas.csv", dtype=str)
NYC = set(zctas.zcta)
BORO = {"Manhattan": "MN", "Brooklyn": "BK", "Queens": "QN", "Bronx": "BX", "Staten Island": "SI"}


def clean_label(label):
    # The same function the notebook uses
    label = label.replace("Estimate!!", "").replace(":", "")
    if label.startswith("Total!!"):
        label = label[len("Total!!"):]
    return label


def labels(file, group):
    v = json.load(open(META / file))["variables"]
    out = {}
    for name, info in v.items():
        if name.startswith(group) and (name.endswith("E") or name[len(group):].isdigit()):
            out[name] = clean_label(info["label"])
    return out


# ------------------------------------------------------------------ 2000 (SF3)
sf3 = pd.read_csv(DATA / "sf3_2000_tables_by_zcta_ny.csv", dtype={"zcta": str}).set_index("zcta")
# P020 (household language) was not in the step 3 extraction: it is read here
layout = json.load(open(RAW / "sf3_2000" / "layout.json"))
geo = {}
for l in open(RAW / "sf3_2000" / "nygeo.uf3", encoding="latin-1"):
    if l[8:11] == "871" and l[11:13] == "00":
        geo[l[18:25]] = l[160:165]
f, start, n = layout["P20"]
p20 = {}
with open(RAW / "sf3_2000" / f"ny{f:05d}.uf3", encoding="latin-1") as fh:
    for r in csv.reader(fh):
        if r[4] in geo:
            p20[geo[r[4]]] = (float(r[start - 1]), float(r[start]))
lab = labels("2000_PCT019.json", "PCT019")
c00 = sf3[sorted(lab)].rename(columns=lab)
c00["population"] = sf3["P001001"]
c00["median_rent"] = sf3["H063001"]
c00["households_total"] = [p20.get(z, (None, None))[0] for z in c00.index]
c00["households_english"] = [p20.get(z, (None, None))[1] for z in c00.index]
c00 = c00[c00.index.isin(NYC)]


# ------------------------------------------------------------------ 2007-2011 (ACS 5-year)
A11 = RAW / "acs2011"
geo11 = {}
with open(A11 / "g20115us.csv", encoding="latin-1") as fh:
    for r in csv.reader(fh):
        if r[2] == "860" and r[3] == "00":
            geo11[r[4]] = r[48][-5:]          # logrecno -> ZCTA


def seq11(seq, startpos, ncells):
    # Reads cells from a 2011 national sequence file (1-based positions, as in the lookup)
    out = {}
    with zipfile.ZipFile(A11 / f"20115us{seq}000.zip") as z:
        with z.open(f"e20115us{seq}000.txt") as fh:
            for r in csv.reader(io.TextIOWrapper(fh, encoding="latin-1")):
                if r[5] in geo11 and geo11[r[5]] in NYC:
                    vals = r[startpos - 1:startpos - 1 + ncells]
                    out[geo11[r[5]]] = [float(v) if v not in ("", ".") else None for v in vals]
    return out


lab = labels("2011_B05006.json", "B05006_")
b05006 = seq11("0010", 87, 161)
cols = [f"B05006_{i:03d}E" for i in range(1, 162)]
c11 = pd.DataFrame.from_dict(b05006, orient="index", columns=cols).rename(columns=lab)
c11["population"] = pd.Series({k: v[0] for k, v in seq11("0003", 130, 1).items()})
c11["median_rent"] = pd.Series({k: v[0] for k, v in seq11("0102", 54, 1).items()})
hh = seq11("0044", 126, 2)
c11["households_total"] = pd.Series({k: v[0] for k, v in hh.items()})
c11["households_english"] = pd.Series({k: v[1] for k, v in hh.items()})


# ------------------------------------------------------------------ 2019-2023 (ACS 5-year)
def acs23(table, cells):
    keep = set("860Z200US" + zctas.zcta)
    rows = {}
    with open(RAW / f"acsdt5y2023-{table}.dat") as fh:
        header = fh.readline().rstrip("\n").split("|")
        idx = [header.index(c) for c in cells]
        for line in fh:
            if line[:14] in keep:
                r = line.rstrip("\n").split("|")
                rows[r[0][-5:]] = [float(r[i]) if r[i] not in ("", "null") else None for i in idx]
    return pd.DataFrame.from_dict(rows, orient="index", columns=cells)


lab = labels("2023_B05006.json", "B05006_")
codes = sorted(lab)                                  # B05006_001E ...
c23 = acs23("b05006", [f"B05006_E{c[7:10]}" for c in codes])
c23.columns = [lab[c] for c in codes]
c23["population"] = acs23("b01003", ["B01003_E001"])["B01003_E001"]
c23["median_rent"] = acs23("b25064", ["B25064_E001"])["B25064_E001"]
hh = acs23("b16002", ["B16002_E001", "B16002_E002"])
c23["households_total"] = hh["B16002_E001"]
c23["households_english"] = hh["B16002_E002"]

for snap, df in {"2000": c00, "2007-2011": c11, "2019-2023": c23}.items():
    df = df.sort_index()
    df.index.name = "zip"
    df.to_csv(OUT / f"census_{snap}.csv")
    print(snap, df.shape, "population:", int(df["population"].sum()), "immigrants:", int(df["Total"].sum()))


# ------------------------------------------------------------------ ZIP codes: borough, center, neighborhood
g = gpd.read_file(DATA / "nyc_zctas.geojson").to_crs(2263)
cent = g.set_index("zcta").geometry.centroid.to_crs(4326)
names = pd.read_csv(ROOT / "output" / "zcta_analysis.csv", dtype={"zcta": str}).set_index("zcta")["neighborhood"]
zips = zctas.rename(columns={"zcta": "zip", "borough": "borough_name"})
zips["borough"] = zips["borough_name"].map(BORO)
zips["barrio"] = zips["zip"].map(names)
zips["lat"] = zips["zip"].map(cent.y).round(5)
zips["lon"] = zips["zip"].map(cent.x).round(5)
# ZIP codes not in the analysis (few residents): name from the overlap with the city's neighborhoods (NTA)
if zips["barrio"].isna().any():
    nta = gpd.read_file(RAW / "geo" / "nta2020.geojson").to_crs(2263)
    gi = g.set_index("zcta")
    for i in zips.index[zips["barrio"].isna()]:
        inter = nta.geometry.intersection(gi.loc[zips.at[i, "zip"], "geometry"]).area
        zips.at[i, "barrio"] = nta.loc[inter.idxmax(), "ntaname"]
zips[["zip", "borough", "borough_name", "barrio", "lat", "lon"]].to_csv(OUT / "zips_nyc.csv", index=False)

# ZIP code map, simplified to keep the file small
gs = gpd.read_file(DATA / "nyc_zctas.geojson").to_crs(2263)
gs["geometry"] = gs.geometry.simplify(60)
gs = gs.to_crs(4326).rename(columns={"zcta": "zip"})[["zip", "geometry"]]
gs.to_file(OUT / "zips_nyc.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)


# ------------------------------------------------------------------ construction (PLUTO, aggregated by ZIP code and year)
pl = pd.read_csv(RAW / "opendata" / "pluto_zip_year.csv", dtype={"zipcode": str})
pl = pl.dropna(subset=["zipcode", "yearbuilt"])
pl["zip"] = pl["zipcode"].str[:5].str.zfill(5)
pl = pl[pl["zip"].isin(NYC)]
pl = pl.groupby(["zip", "yearbuilt"], as_index=False).agg(lotes=("buildings", "sum"), unitsres=("units_res", "sum"))
pl["yearbuilt"] = pl["yearbuilt"].astype(int)
pl["borough"] = pl["zip"].map(zips.set_index("zip")["borough"])
pl[["zip", "borough", "yearbuilt", "lotes", "unitsres"]].to_csv(OUT / "pluto_por_zip_y_anio.csv", index=False)


# ------------------------------------------------------------------ food businesses (ZIP Code Business Patterns)
food_types = {
    "Restaurantes con mesa": {"old": "722110", "new": "722511"},
    "Comida rápida": {"old": "722211", "new": "722513"},
    "Cafés, donas y helados": {"old": "722213", "new": "722515"},
    "Bares": {"old": "722410", "new": "722410"},
}
frames = []
for year, file, version in [(2000, "zbp00detail.txt", "old"), (2010, "zbp10detail.txt", "old"), (2023, "zbp23detail.txt", "new")]:
    z = pd.read_csv(RAW / "zbp" / file, dtype={"zip": str, "naics": str}, usecols=["zip", "naics", "est"])
    z = z[z["zip"].isin(NYC)]
    for tipo, codes in food_types.items():
        d = z[z["naics"] == codes[version]][["zip", "est"]].rename(columns={"est": "ESTAB"})
        d["year"], d["tipo"] = year, tipo
        frames.append(d)
food = pd.concat(frames, ignore_index=True)
food.to_csv(OUT / "food_by_zip.csv", index=False)
print(food.pivot_table(index="tipo", columns="year", values="ESTAB", aggfunc="sum"))


# ------------------------------------------------------------------ today's restaurants and schools
rest = pd.read_csv(RAW / "opendata" / "restaurants.csv", dtype={"zipcode": str})
rest = rest.drop_duplicates(subset=["camis"])
rest[["camis", "dba", "boro", "zipcode", "cuisine_description"]].to_csv(OUT / "restaurants.csv", index=False)

loc = pd.read_csv(DATA / "schools_2021_22_located.csv", dtype=str)
zcol = loc.columns[-1]                                   # ZIP code of the school location
sch = pd.read_csv(RAW / "opendata" / "school_demo_2021_22.csv", dtype={"dbn": str})
sch = sch[["dbn", "school_name", "year", "total_enrollment", "english_language_learners"]]
sch = sch.merge(loc[["dbn", zcol]].rename(columns={zcol: "zip"}).drop_duplicates("dbn"), on="dbn", how="left")
sch.to_csv(OUT / "schools_2021_22.csv", index=False)


# ------------------------------------------------------------------ arrived since 2010 (ACS 2019-2023, table B05005)
b = pd.read_csv(DATA / "acs2023_b05005_nyc.csv", dtype={"zcta": str}).set_index("zcta")
# line 004: foreign-born who entered the US in 2010 or later
rec = pd.DataFrame({"zip": b.index, "llegados_2010_o_despues": pd.to_numeric(b["B05005_E004"], errors="coerce").values})
rec.to_csv(OUT / "llegados_recientes_2019_2023.csv", index=False)

for p in sorted(OUT.iterdir()):
    print(f"{p.name:40s} {p.stat().st_size / 1e6:6.2f} MB")
