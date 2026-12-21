"""Step 4: harmonize the three Census snapshots into one ZCTA panel.

Outputs (data/):
  origins_long.csv        zcta, snapshot, origin, region, count (common country list)
  origins_detail_1023.csv zcta, snapshot, origin, count (full 2010/2023 country detail)
  zcta_panel.csv          one row per zcta x snapshot: population, foreign-born,
                          language groups, limited English, median gross rent
"""
import re
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SNAPS = ["2000", "2006-2010", "2019-2023"]
CPI = {"2000": 172.2, "2006-2010": 218.056, "2019-2023": 304.702}  # CPI-U, US city avg

zl = pd.read_csv(DATA / "nyc_zctas.csv", dtype=str)
NYC = set(zl.zcta)

# ---------------------------------------------------------------- labels
l00 = pd.read_csv(DATA / "sf3_2000_labels.csv").set_index("column").label
l10 = pd.read_csv(DATA / "acs2010_labels.csv").set_index("column").label
sh = pd.read_csv(ROOT / "raw" / "ACS20235YR_Table_Shells.txt", sep="|", dtype=str)
sh = sh[sh["Table ID"].isin(["B05006", "C16001"])]
l23 = pd.Series(sh.Label.values,
                index=[f"{t}_E{int(float(n)):03d}" for t, n in zip(sh["Table ID"], sh.Line)])

# ---------------------------------------------------------------- data
d00 = pd.read_csv(DATA / "sf3_2000_tables_by_zcta_ny.csv", dtype={"zcta": str}).set_index("zcta")
d00 = d00[d00.index.isin(NYC)]
d10 = pd.read_csv(DATA / "acs2010_tables_by_zcta.csv", dtype={"zcta": str}).set_index("zcta")
d10 = d10[d10.index.isin(NYC)]
d23 = None
for t in ["b01003", "b05002", "b05006", "c16001", "b25064"]:
    x = pd.read_csv(DATA / f"acs2023_{t}_nyc.csv", dtype={"zcta": str}).set_index("zcta")
    x = x[[c for c in x.columns if "_E" in c]].apply(pd.to_numeric, errors="coerce")
    d23 = x if d23 is None else d23.join(x)

# ---------------------------------------------------------------- origins
REGIONS = {  # subregion header -> broad group used for "Other ..." buckets
    "Northern Europe": "Europe", "Western Europe": "Europe", "Southern Europe": "Europe",
    "Eastern Europe": "Europe", "Europe": "Europe",
    "Eastern Asia": "Asia", "South Central Asia": "Asia", "South Eastern Asia": "Asia",
    "Western Asia": "Asia", "Asia": "Asia",
    "Eastern Africa": "Africa", "Middle Africa": "Africa", "Northern Africa": "Africa",
    "Southern Africa": "Africa", "Western Africa": "Africa", "Africa": "Africa",
    "Oceania": "Oceania", "Australia and New Zealand Subregion": "Oceania",
    "Caribbean": "Caribbean", "Central America": "Central America",
    "Other Central America": "Central America", "South America": "South America",
    "Northern America": "Northern America", "Americas": "Americas", "Latin America": "Americas",
}
ALIAS = {
    "Slovakia)": "Czechoslovakia", "Czechoslovakia (includes Czech Republic and Slovakia)": "Czechoslovakia",
    "Yugoslavia": "Former Yugoslavia", "Bosnia and Herzegovina": "Former Yugoslavia",
    "Serbia": "Former Yugoslavia", "Croatia": "Former Yugoslavia", "Macedonia": "Former Yugoslavia",
    "North Macedonia (Macedonia)": "Former Yugoslavia", "Azores Islands": "Portugal",
    "China, excluding Hong Kong and Taiwan": "China", "Hong Kong": "China", "Taiwan": "China",
    "United Kingdom, excluding England and Scotland": "United Kingdom", "England": "United Kingdom",
    "Scotland": "United Kingdom", "Burma": "Burma (Myanmar)", "Cape Verde": "Cabo Verde",
    "Asia,n.e.c.": "Asia, n.e.c.",
}


def leaves(labels, prefix):
    """Yield (column, clean label, broad region) for leaf cells of a place-of-birth table."""
    region = None
    for col, lab in labels.items():
        if not str(col).startswith(prefix) or lab in ("Total:", "Born at sea"):
            continue
        lab = lab.strip()
        if lab.endswith(":"):
            head = lab[:-1]
            if head in REGIONS:
                region = REGIONS[head]
            continue
        yield col, ALIAS.get(lab, lab), region


base = {name for _, name, _ in leaves(l00, "PCT019")}
base = {b for b in base if not re.match(r"(Other|.*n\.e\.c\.|Middle Africa|Melanesia|Micronesia|Polynesia)", b)}


def common(name, region):
    return name if name in base else f"Other {region}"


long, detail = [], []
for snap, d, labels, prefix in [("2000", d00, l00, "PCT019"), ("2006-2010", d10, l10, "B05006_"),
                                ("2019-2023", d23, l23, "B05006_E")]:
    for col, name, region in leaves(labels, prefix):
        if col not in d.columns:
            continue
        s = d[col].fillna(0)
        long.append(pd.DataFrame({"zcta": s.index, "snapshot": snap, "origin": common(name, region),
                                  "region": region, "count": s.values}))
        if snap != "2000":
            detail.append(pd.DataFrame({"zcta": s.index, "snapshot": snap, "origin": name,
                                        "region": region, "count": s.values}))

origins = pd.concat(long).groupby(["zcta", "snapshot", "origin", "region"], as_index=False)["count"].sum()
origins.to_csv(DATA / "origins_long.csv", index=False)
det = pd.concat(detail).groupby(["zcta", "snapshot", "origin", "region"], as_index=False)["count"].sum()
det.to_csv(DATA / "origins_detail_1023.csv", index=False)

# ---------------------------------------------------------------- language
AP = {"Chinese", "Japanese", "Korean", "Mon-Khmer, Cambodian", "Hmong", "Thai", "Laotian",
      "Vietnamese", "Other Asian languages", "Tagalog", "Other Pacific Island languages",
      "Chinese (incl. Mandarin, Cantonese)", "Tagalog (incl. Filipino)",
      "Other Asian and Pacific Island languages"}
OTHER = {"Navajo", "Other Native North American languages", "Hungarian", "Arabic", "Hebrew",
         "African languages", "Other and unspecified languages"}


def lang_group(name):
    name = name.rstrip(":")
    if name.startswith("Spanish"):
        return "spanish"
    if name in AP:
        return "asian_pacific"
    if name in OTHER:
        return "other"
    return "indo_european"


def language(d, labels, prefix, total_col):
    out = pd.DataFrame(index=d.index)
    out["pop5"] = d[total_col]
    groups = {"spanish": 0, "indo_european": 0, "asian_pacific": 0, "other": 0}
    groups = {k: pd.Series(0.0, index=d.index) for k in groups}
    limited = pd.Series(0.0, index=d.index)
    lang = None
    for col, lab in labels.items():
        if not str(col).startswith(prefix) or col not in d.columns:
            continue
        lab = lab.strip()
        if re.search(r"years|Total:|only English", lab):
            continue
        if not lab.startswith("Speak English"):
            lang = lang_group(re.sub(r"^Speak ", "", lab).replace("Other languages", "Other and unspecified languages"))
            continue
        groups[lang] = groups[lang] + d[col].fillna(0)
        if "less than" in lab or "very well" not in lab:
            limited = limited + d[col].fillna(0)
    for k, v in groups.items():
        out[f"lang_{k}"] = v
    out["lang_non_english"] = sum(groups.values())
    out["limited_english"] = limited
    return out


# 2000 P19 uses broad labels ("Speak Spanish:", "Speak other Indo-European languages:" ...)
P19_MAP = {"Spanish": "Spanish", "other Indo-European languages": "French",
           "Asian and Pacific Island languages": "Chinese", "other languages": "Other languages"}
l00_lang = l00.copy()
for c, lab in l00_lang.items():
    m = re.match(r"Speak (.+):$", str(lab))
    if c.startswith("P019") and m and m.group(1) in P19_MAP:
        l00_lang[c] = P19_MAP[m.group(1)] + ":"

lang = {
    "2000": language(d00, l00_lang, "P019", "P019001"),
    "2006-2010": language(d10, l10, "B16001_", "B16001_001"),
    "2019-2023": language(d23, l23, "C16001_E", "C16001_E001"),
}

# ---------------------------------------------------------------- panel
rows = []
for snap, d, pop, fb, rent in [("2000", d00, "P001001", "P021013", "H063001"),
                               ("2006-2010", d10, "B01003_001", "B05002_013", "B25064_001"),
                               ("2019-2023", d23, "B01003_E001", "B05002_E013", "B25064_E001")]:
    p = pd.DataFrame({"zcta": d.index, "snapshot": snap, "population": d[pop].values,
                      "foreign_born": d[fb].values,
                      "median_gross_rent": d[rent].where(d[rent] > 0).values})
    p["median_gross_rent_2023usd"] = p.median_gross_rent * CPI["2019-2023"] / CPI[snap]
    p = p.join(lang[snap].reset_index(drop=True))
    rows.append(p)
panel = pd.concat(rows, ignore_index=True)
panel = panel.merge(zl, on="zcta")
panel["fb_share"] = panel.foreign_born / panel.population
for c in ["lang_spanish", "lang_indo_european", "lang_asian_pacific", "lang_other",
          "lang_non_english", "limited_english"]:
    panel[c + "_share"] = panel[c] / panel.pop5
panel.to_csv(DATA / "zcta_panel.csv", index=False)

tot = panel.groupby("snapshot")[["population", "foreign_born", "pop5", "lang_non_english",
                                 "limited_english"]].sum()
tot["fb_share"] = tot.foreign_born / tot.population
tot["non_english_share"] = tot.lang_non_english / tot.pop5
print(tot.round(3).to_string())
print(origins.groupby(["snapshot", "origin"])["count"].sum().unstack(0)
      .sort_values("2019-2023", ascending=False).head(20).round(0).to_string())
