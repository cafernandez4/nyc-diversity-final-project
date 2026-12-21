"""Step 2: ACS 2006-2010 5-year tables by tract -> 2010 ZCTA.

ZCTA tables were not published in the 2006-2010 summary file, so tract counts
are allocated to ZCTAs with the 2010 ZCTA-tract relationship file, using the
share of each tract's population that lives in each ZCTA (TRPOPPCT).
Median gross rent is a renter-weighted average of tract medians.
"""
import csv
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw" / "acs2010", ROOT / "data"
NYC_COUNTIES = {"005", "047", "061", "081", "085"}

lookup = pd.read_csv(RAW / "Sequence_Number_and_Table_Number_Lookup.txt", dtype=str,
                     encoding="latin-1")
lookup.columns = ["file", "table", "seq", "line", "start", "cells", "seqcells", "title", "subject"]


def table_meta(t):
    rows = lookup[lookup.table == t]
    heads = rows[rows.start.notna()]
    head = heads.iloc[0]
    if len(heads) > 1:  # the table is listed twice: keep the first block only
        rows = rows.loc[:heads.index[1] - 1]
    lines = rows[rows.line.notna() & (rows.line.str.strip() != "")]
    lines = lines[~lines.line.str.contains(r"\.")]  # drop half-line headers
    return int(head.seq), int(head.start), list(zip(lines.line.astype(int), lines.title))


geo = {}
with open(RAW / "g20105ny.csv", encoding="latin-1") as fh:
    for r in csv.reader(fh):
        if r[2] == "140" and r[10] in NYC_COUNTIES:
            geo[r[4]] = "36" + r[10] + r[13]  # LOGRECNO -> tract GEOID


def load(t):
    seq, start, lines = table_meta(t)
    recs = []
    with open(RAW / f"e20105ny{seq:04d}000.txt", encoding="latin-1") as fh:
        for r in csv.reader(fh):
            if r[5] in geo:
                vals = r[start - 1:start - 1 + len(lines)]
                recs.append([geo[r[5]]] + [float(v) if v not in ("", ".") else None for v in vals])
    cols = ["tract"] + [f"{t}_{n:03d}" for n, _ in lines]
    return pd.DataFrame(recs, columns=cols).set_index("tract"), dict(
        (f"{t}_{n:03d}", lab) for n, lab in lines)


rel = pd.read_csv(RAW / "zcta_tract_rel_10.txt", dtype={"ZCTA5": str, "GEOID": str})
rel = rel[rel.GEOID.str[:5].isin({"36" + c for c in NYC_COUNTIES})]
rel["w"] = rel.TRPOPPCT / 100.0

labels = {}
out = []
for t in ["B01003", "B05002", "B05006", "B16001", "B25063", "B25064"]:
    df, lab = load(t)
    labels.update(lab)
    if t == "B25064":
        renters = load("B25063")[0]["B25063_002"]
        m = rel.join(df, on="GEOID").join(renters, on="GEOID")
        m["wt"] = m.w * m.B25063_002
        m = m[m.B25064_001.notna() & (m.wt > 0)]
        med = (m.B25064_001 * m.wt).groupby(m.ZCTA5).sum() / m.wt.groupby(m.ZCTA5).sum()
        out.append(med.rename("B25064_001").to_frame())
        continue
    m = rel.join(df, on="GEOID")
    cols = list(df.columns)
    m[cols] = m[cols].mul(m.w, axis=0)
    out.append(m.groupby("ZCTA5")[cols].sum())

res = pd.concat(out, axis=1)
res.index.name = "zcta"
res.to_csv(DATA / "acs2010_tables_by_zcta.csv")
pd.Series(labels).rename("label").to_csv(DATA / "acs2010_labels.csv", index_label="column")
print(res.shape, "ZCTAs x columns;  NYC pop:", round(res.B01003_001.sum()))
