"""Step 11: English copy of the notebook data (entrega/datos -> entrega_en/data), with English names."""
import shutil
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "entrega" / "datos", ROOT / "entrega_en" / "data"
OUT.mkdir(parents=True, exist_ok=True)

for f in ["census_2000.csv", "census_2007-2011.csv", "census_2019-2023.csv", "restaurants.csv",
          "schools_2021_22.csv", "zips_nyc.geojson"]:
    shutil.copy(SRC / f, OUT / f)

pd.read_csv(SRC / "zips_nyc.csv", dtype=str).rename(columns={"barrio": "neighborhood"}).to_csv(OUT / "zips_nyc.csv", index=False)
pd.read_csv(SRC / "pluto_por_zip_y_anio.csv", dtype={"zip": str}).rename(columns={"lotes": "lots"}).to_csv(OUT / "pluto_by_zip_and_year.csv", index=False)
pd.read_csv(SRC / "llegados_recientes_2019_2023.csv", dtype={"zip": str}).rename(
    columns={"llegados_2010_o_despues": "arrived_2010_or_later"}).to_csv(OUT / "recent_arrivals_2019_2023.csv", index=False)
food = pd.read_csv(SRC / "food_by_zip.csv", dtype={"zip": str}).rename(columns={"tipo": "type"})
food["type"] = food["type"].map({"Restaurantes con mesa": "Full-service restaurants", "Comida rápida": "Fast food",
                                 "Cafés, donas y helados": "Cafés, donuts and ice cream", "Bares": "Bars"})
assert food["type"].notna().all()
food.to_csv(OUT / "food_by_zip.csv", index=False)
for p in sorted(OUT.iterdir()):
    print(p.name)
