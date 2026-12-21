"""Step 3: Census 2000 Summary File 3 tables for New York State ZCTAs.

Tables: P1 total population, P21 place of birth, PCT19 country of birth of the
foreign-born, P19 language spoken at home, H63 median gross rent.
Field positions come from the Census Bureau's SF3 table matrix document.
"""
import csv, json, re
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "raw" / "sf3_2000", ROOT / "data"
layout = json.load(open(RAW / "layout.json"))

# ZCTA records (summary level 871, geographic component 00)
geo = {}
for l in open(RAW / "nygeo.uf3", encoding="latin-1"):
    if l[8:11] == "871" and l[11:13] == "00":
        geo[l[18:25]] = l[160:165]

# cell labels from the matrix document: "label   PCT019001 22 9"
labels = {}
for l in open(RAW / "matrix.txt", encoding="latin-1"):
    m = re.match(r"\s*(.+?)\s{2,}((?:PCT|P|H)\d{6})\s+\d\d", l)
    if m:
        labels[m.group(2)] = m.group(1).strip()

frames = []
for tab, prefix in [("P1", "P001"), ("P21", "P021"), ("PCT19", "PCT019"), ("P19", "P019"), ("H63", "H063")]:
    f, start, n = layout[tab]
    rows = []
    with open(RAW / f"ny{f:05d}.uf3", encoding="latin-1") as fh:
        for r in csv.reader(fh):
            if r[4] in geo:
                rows.append([geo[r[4]]] + [float(v) for v in r[start - 1:start - 1 + n]])
    cols = ["zcta"] + [f"{prefix}{i:03d}" for i in range(1, n + 1)]
    frames.append(pd.DataFrame(rows, columns=cols).set_index("zcta"))

df = pd.concat(frames, axis=1)
df.to_csv(DATA / "sf3_2000_tables_by_zcta_ny.csv")
pd.Series({c: labels.get(c, "") for c in df.columns}).rename("label").to_csv(
    DATA / "sf3_2000_labels.csv", index_label="column")
print(df.shape)
