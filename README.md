# The New Faces of Diversity in New York City (2000-2023)

**Final project – MDAN622** · Claudia Alejandra Fernandez

**Question:** what does New York City's diversity look like today, and where is the impact of new immigration most visible?

We compare three snapshots of every ZIP code in the city: 2000 (Census), 2007-2011 and 2019-2023 (American Community Survey, 5-year). The change in the immigrant population is related to neighborhood growth, construction, food businesses, language, rent and schools.

## Contents

| File / folder | What it is |
| --- | --- |
| `final_project_nyc_diversity.ipynb` | The notebook with the whole analysis, already run |
| `data/` | All the data the notebook uses (CSV and GeoJSON) |
| `CHANGES.md` | What was changed and added in the final version, and why (the parts marked with 🆕) |
| `presentation_nyc_diversity.pptx` | The project presentation |
| `data_preparation/` | Scripts used to build the files in `data/` from the original files (you do not need to run them) |
| `requirements.txt` | Python libraries needed |

## How to run it

```bash
pip install -r requirements.txt
jupyter notebook final_project_nyc_diversity.ipynb
```

Then: *Kernel → Restart & Run All*. The notebook reads everything from `data/`, so **no Census API key and no internet connection are needed** (the maps do need internet for the street background). If a Census file is deleted, the notebook downloads it again from the API, using the key stored in the `CENSUS_API_KEY` environment variable.

## Data (`data/`)

| File | Contents | Source |
| --- | --- | --- |
| `census_2000.csv` | Country of birth of immigrants (PCT019), population (P001), median rent (H063) and household language (P020), by ZIP code | Census 2000, Summary File 3 |
| `census_2007-2011.csv` | Country of birth (B05006), population (B01003), median rent (B25064) and household language (B16002) | American Community Survey 2007-2011, 5-year |
| `census_2019-2023.csv` | The same tables, for 2019-2023 | American Community Survey 2019-2023, 5-year |
| `recent_arrivals_2019_2023.csv` | Immigrants who arrived in the US in 2010 or later (B05005) | American Community Survey 2019-2023 |
| `zips_nyc.csv` | The 211 ZIP codes (ZCTAs) with more than half of their area in NYC: borough, neighborhood and center | Census (2020 ZCTA–county relationship) and NYC Planning (2020 NTA neighborhoods) |
| `zips_nyc.geojson` | Shape of each ZIP code, for the maps | Census, 2020 cartographic boundary files |
| `pluto_by_zip_and_year.csv` | Lots and housing units by ZIP code and year built | NYC Planning, PLUTO (NYC Open Data `64uk-42ks`) |
| `food_by_zip.csv` | Food businesses by type and ZIP code (2000, 2010, 2023) | Census, ZIP Code Business Patterns |
| `restaurants.csv` | Inspected restaurants and their cuisine type | NYC Health, Restaurant Inspection Results (`43nn-pn8j`) |
| `schools_2021_22.csv` | Students and English language learners per school, with its ZIP code | NYC DOE, Demographic Snapshot (`c7ru-d68s`) and School Locations |

The Census files have the same columns that the Census API returns, but they were built from the complete files the Census publishes at www2.census.gov.

## Note on the years

The assignment mentions the 2006-2010 survey. That survey does not publish data by ZIP code, so we use 2007-2011, the first one that does.
