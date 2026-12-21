# Changes to the notebook and new methods

This document goes with `final_project_nyc_diversity.ipynb`. The notebook keeps the structure and the coding style of the original version: pandas with `groupby`, `merge`, `pivot` and `melt`, `for` loops, plotly express and scipy. New parts are marked with **🆕** in the text and with `# 🆕 NEW` in the code.

For each change, this document explains **what** was done, **why** it improves what we want to say, and **where** it is in the notebook.

---

## 1. Changes to the data

### 1.1 The data is in the `data/` folder (no key needed)
- **What:** every file the notebook uses is in `data/`. The Census files (`census_2000.csv`, `census_2007-2011.csv`, `census_2019-2023.csv`) have **the same columns the API returns**, but they were built from the complete files the Census publishes on its website (www2.census.gov), which do not require a key.
- **Why:** the instructor can run the notebook without a key and without internet, and the API key is no longer written in the code. If a file is missing, the notebook downloads it from the API and reads the key from the `CENSUS_API_KEY` environment variable.
- **Where:** section 1 (`API_KEY = os.environ.get(...)`) and section 2.

### 1.2 Accurate list of the city's ZIP codes
- **What:** before, the ZIP codes came from PLUTO (217). Now they come from the Census table that relates ZIP codes to counties: the **211** that have more than half of their area in the five boroughs are included (file `zips_nyc.csv`).
- **Why:** PLUTO includes some ZIP codes on the border with Nassau and Westchester that have only a few lots in the city, and the Census counts **all** of their population. With the old list, the 2000 total came out at **8.11 million**. With the new list it is **8.00 million**, the same as the official figure (8,008,278). Immigrants in 2000 come out at 2.87 million, also matching the official figure.
- **Where:** section 2.1. Section 3 has a cell that compares the result with the official totals.

### 1.3 PLUTO aggregated by ZIP code and year
- **What:** instead of storing the 856,000 lots (a very heavy file for Git), `pluto_by_zip_and_year.csv` has the lots and housing units **added up by ZIP code and year built**.
- **Why:** that is all the analysis uses (housing units built between snapshots), so the results are the same.
- **Where:** section 2.2.

### 1.4 Each school's ZIP code
- **What:** `schools_2021_22.csv` has a `zip` column. It was built by matching each school's code (DBN) with the Department of Education's *School Locations* dataset (latitude and longitude) and finding which ZIP code each point falls in. 1,830 of the 1,881 schools have a location.
- **Why:** before, the comparison could only be made by borough, that is, with 5 points, and 5 points are not enough for a reliable correlation. Now it is made across about 170 ZIP codes.
- **Where:** sections 2.6 and 4.7.

### 1.5 Recently arrived immigrants (table B05005)
- **What:** file `recent_arrivals_2019_2023.csv`, with the immigrants in each ZIP code who **arrived in the US in 2010 or later**.
- **Why:** the question is about the impact of *new* immigration, and this is the most direct measure: 27% of today's immigrants (846,000 people) arrived after 2010.
- **Where:** sections 2.3, 4.3 (map) and 4.7 (schools).

### 1.6 Shape of each ZIP code and neighborhood name
- **What:** `zips_nyc.geojson` has the shape of each ZIP code for drawing maps, and `zips_nyc.csv` has the neighborhood name (based on NYC Planning's official neighborhoods, *Neighborhood Tabulation Areas* 2020).
- **Why:** area maps are easier to read than point maps, and neighborhood names ("Elmhurst", "Corona") are easier to understand than a ZIP code number.
- **Where:** section 2.1, the maps in 4.3, the charts with `hover_name="neighborhood"` and the selector in section 7.

### 1.7 Middle snapshot: 2007-2011
- The assignment asked for the **2006-2010** survey, but that survey **does not publish data by ZIP code** (ZIP-code data started with 2007-2011). That is why 2007-2011 is kept, as in the original version, and this is noted in the limitations.

---

## 2. Changes to the cleaning (section 3)

### 2.1 The same countries in all three snapshots
- **What:**
  1. Country names that changed between years were unified (dictionary `SAME_COUNTRY`, for example *Burma* → *Burma (Myanmar)*).
  2. The diversity index is computed only with the **92 countries that appear in all three snapshots**, and the rest are grouped into "Others".
- **Why:** the Census kept adding countries to the table (about 100 in 2000, more than 150 in 2019-2023). With more categories, the index goes up even if the neighborhood does not change, so the comparison between years was not fair.
- **New code:** `common_countries = common_countries & names` is a **set intersection**: it keeps the elements that are in both sets.

### 2.2 Rent in 2023 dollars
- **What:** new column `median_rent_2023`, which multiplies rent by `CPI[2023] / CPI[year]`. The CPI is the consumer price index (CPI-U) from the US Bureau of Labor Statistics.
- **Why:** comparing 800 dollars in 2000 with 1,800 in 2023 mixes the rent increase with inflation. This way the **real** increase is measured.

---

## 3. New analyses

### 3.1 Growth in % and new origins (section 4.2)
- One table with the countries that grew the most **in percentage** (Bangladesh +143%, Ghana +113%) and another with the countries the Census started counting separately after 2000 (Uzbekistan, Nepal, Georgia, Senegal…).
- **Why:** the chart in people only shows the large groups, and the "new face" is also in the small groups that grew fast.

### 3.2 Area maps (section 4.3)
- Two maps where each ZIP code is painted with its shape: the **change in the % of immigrants** and **arrivals since 2010 per 100 residents**.
- **New code:** the `show_area_map` function works like the original `show_map` but uses `px.choropleth_map` with `geojson=` (the shapes), `locations="zip"` (the column that links them) and `featureidkey="properties.zip"` (where the ZIP code is inside the geojson).

### 3.3 Schools by ZIP code (section 4.7)
- Correlation between arrivals since 2010 and the % of English language learners, across 166 ZIP codes: **r = 0.57**.

### 3.4 A second immigration measure (section 5)
- **What:** besides the *change in the % of immigrants*, we use the **increase in immigrants per 100 residents in 2000**.
- **Why:** the % can stay the same in a neighborhood that received a lot of immigrants if other residents arrived at the same time. With the %, the relationship with population growth was 0. Counting people, it is **r = 0.79**: immigration is what best explains neighborhood growth.
- **Code:** a `for` loop inside another `for` loop (one pass per measure and per area).

### 3.5 Spearman correlation (sections 4.7, 5 and 5.2)
- **What:** next to Pearson, `stats.spearmanr(x, y)`.
- **How it works:** it ranks the neighborhoods from lowest to highest on each variable and computes the correlation of those **ranks**. It measures whether "more of one thing goes with more of the other", even if the relationship is not a straight line, and a few extreme neighborhoods do not move it as much.
- **Why:** we use it to see how solid each relationship is.
  - For Chinese cuisine, Pearson is 0.64 and Spearman 0.07: the relationship comes from Chinatown, Flushing and Sunset Park.
  - For construction, Pearson is 0.61 and Spearman 0.33: it comes from a few neighborhoods with a lot of new building.
  - When both are similar (growth: 0.79 and 0.74), the relationship holds across the whole city.

### 3.6 Cuisine concentration (section 5.2)
- What % of each cuisine's restaurants is in the 20 ZIP codes with the most residents of that origin (`nlargest(20)`).

### 3.7 Wilcoxon test (section 6)
- **What:** `stats.wilcoxon(after, before)`, the version of the paired t-test that **does not assume the differences are normally distributed**. It compares the ranks of the differences instead of their averages.
- **Why:** the t-test finds no difference (p = 0.20), but Wilcoxon does (p = 0.003). In the typical neighborhood diversity **went down slightly** (it only went up in 67 of 175). The average is moved by a few neighborhoods where diversity went up a lot.

### 3.8 Complete conclusions (section 8)
- The conclusions now have the numbers from the analysis, and new limitations were added (rent, 2006-2010 survey).

---

## 4. New concepts to review

| Concept | In one sentence | Where |
| --- | --- | --- |
| Environment variable (`os.environ.get`) | Reads a value stored on the computer, so the key is not written in the code | Section 1 |
| CPI / constant dollars | Converts amounts from different years into dollars of the same year | Section 3 |
| Set intersection (`a & b`) | The elements that are in both sets | Section 3 |
| GeoJSON and area map (`choropleth_map`) | A file with the shape of each area, and a map that colors each area by a value | Section 4.3 |
| Spearman correlation | Correlation of the ranks, less sensitive to extreme values | Sections 4.7, 5 and 5.2 |
| Wilcoxon test | Paired test that does not assume normality | Section 6 |

## 5. Results that changed from the original version

| Result | Before | Now | Why it changed |
| --- | --- | --- | --- |
| Population in 2000 | 8,106,018 | 8,003,513 | Accurate list of ZIP codes (1.2) |
| % immigrants 2000 / 2019-2023 | 35.7% / 36.4% | 35.9% / 36.5% | Same |
| Neighborhoods where the main country of birth changed | 85 of 181 (47%) | 81 of 175 (46%) | Unified names and the same 1,000-resident filter as section 5 |
| Average diversity 2000 → 2019-2023 | 0.877 → 0.880 | 0.875 → 0.869 | Same countries in both snapshots (2.1) |
| Relationship % immigrants – rent | r = −0.21 (dollars of each period) | r = −0.20 (2023 dollars) | Rent without inflation (2.2) |
| Schools | Only by borough | r = 0.57 across 166 ZIP codes | Each school's ZIP code (1.4) |
