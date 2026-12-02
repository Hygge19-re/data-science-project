# Economic Development and Obesity

**A global cross-country and regional analysis from 1990 to 2024**

**Course:** CISC7204 Data Science and Data Visualization, Class B, Team 04

**Author:** HUANG LINJIE

**Project status:** Ongoing. The core descriptive and correlation analysis is complete; fixed-effects and additional sensitivity analyses are planned for the final semester-project stage.

## Problem and research question

How has the relationship between GDP per capita and adult obesity prevalence across countries changed from 1990 to 2024, and how does this relationship vary across world regions?

GDP per capita is used as an operational indicator of economic development, not as a complete measure of social or institutional development. Adult obesity means BMI greater than or equal to 30 kg/m² among adults aged 18 or above. This observational study investigates associations and does not claim that national income causes obesity.

## Dataset source and usage permissions

The archived input file is `data/obesity_vs_gdp.csv`. It is the public chart export from [Our World in Data: Share of adults who are obese vs. GDP per capita](https://ourworldindata.org/grapher/obesity-vs-gdp), downloaded on **2 December 2026**. The export contains country names, ISO codes, years, both indicators, and OWID world regions. No personal identifiers or restricted records are included.

- **Adult obesity prevalence:** World Health Organization, Global Health Observatory (2026), with minor processing by Our World in Data. The provider metadata identifies the licence as [CC BY-NC-SA 4.0](https://www.who.int/about/policies/publishing/copyright). This repository uses the aggregate data for non-commercial educational analysis with attribution.
- **GDP per capita, PPP (constant 2021 international dollars):** Eurostat, OECD, IMF, and World Bank (2026), World Development Indicators, with minor processing by Our World in Data. The provider metadata identifies the licence as [CC BY 4.0](https://datacatalog.worldbank.org/search/dataset/0037712/World-Development-Indicators).
- **Region labels and chart compilation:** Our World in Data. The original chart and source metadata are linked above and archived in `data/source_metadata.json`.

The relevant provider licences and attribution requirements remain with the reused data. Redistribution for commercial purposes is outside the intended use of this educational project.

## Methods and tools

The analysis uses Python, pandas, NumPy, SciPy, Matplotlib, and Seaborn to:

1. retain observations from 1990 to 2024 with valid country codes, named OWID regions, and paired non-missing indicators;
2. validate required columns, numeric ranges, and country-year uniqueness;
3. calculate annual Pearson correlations using raw GDP and log10-transformed GDP, plus Spearman rank correlations;
4. compare the 2024 cross-country relationship across six OWID regions;
5. calculate unweighted regional medians for 1990 and 2024 and changes in percentage points; and
6. save the cleaned data, statistical tables, summary JSON, and three labelled visualisations.

The annual analysis uses available paired observations rather than a balanced panel. The number of countries ranges from 182 to 188 per year.

## Key findings

### 1. GDP and obesity are positively associated, but the relationship is moderate

In 2024, 186 countries had paired observations. Pearson's correlation between obesity prevalence and raw GDP per capita was **0.204**. Using log10 GDP increased the correlation to **0.381**, while Spearman's rank correlation was **0.428**. Higher-income countries therefore tend to have higher adult obesity prevalence, but GDP alone leaves substantial variation unexplained.

![Scatter plot of GDP per capita and adult obesity prevalence in 2024](visualizations/gdp_obesity_2024.svg)

### 2. The strength of the cross-country association weakened over time

Pearson's log-GDP correlation was **0.418 in 1990** and **0.381 in 2024**, after reaching **0.449 in 2005**. Spearman's rank correlation declined more clearly, from **0.630 in 1990** to **0.428 in 2024**. These changes describe cross-country associations in each year, not within-country causal effects.

![Annual GDP and obesity correlations from 1990 to 2024](visualizations/annual_correlation_1990_2024.svg)

### 3. Regional differences remain substantial

The unweighted median adult obesity prevalence in 2024 was highest in **Oceania (41.62%)**, followed by **North America (34.92%)**, **South America (30.77%)**, **Europe (25.05%)**, **Asia (21.99%)**, and **Africa (12.03%)**. Every region's median was higher than in 1990. North America and South America recorded the largest median increases, approximately **23.66** and **22.29 percentage points** respectively.

![Regional median adult obesity in 1990 and 2024](visualizations/regional_obesity_1990_2024.svg)

## Limitations

- The observational, country-level design cannot establish causation or describe individual-level risk. This is an ecological limitation.
- GDP per capita does not capture income distribution, food environments, urbanisation, healthcare, culture, or other social determinants of obesity.
- Regional medians are unweighted, so small and large countries contribute equally. Oceania's results are strongly influenced by Pacific island countries.
- The available-country sample changes slightly across years, which can affect comparisons. A balanced-panel sensitivity check remains necessary.
- WHO prevalence estimates are modelled and harmonised; measurement quality and underlying survey availability can vary by country and year.

## Repository structure

```text
data-science-project/
├── README.md
├── requirements.txt
├── data/
│   ├── obesity_vs_gdp.csv
│   └── source_metadata.json
├── notebooks/
│   └── analysis.py
├── outputs/                 # Created by running the analysis
└── visualizations/
    ├── gdp_obesity_2024.svg
    ├── annual_correlation_1990_2024.svg
    └── regional_obesity_1990_2024.svg
```

## Instructions for running the analysis

### Prerequisites

Use Python 3.10 or later and pip. Run all commands from the repository root.

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate

# 2. Install the listed dependencies
python -m pip install -r requirements.txt

# 3. Reproduce the tables and visualisations from the archived CSV
python notebooks/analysis.py
```

To obtain the source data again instead of using the archived file, run:

```bash
python notebooks/analysis.py --refresh
```

The source CSV is also available directly from <https://ourworldindata.org/grapher/obesity-vs-gdp.csv>. Refreshing may retrieve revised provider data and therefore change the numerical results.

### Expected outputs

The script prints the main results and creates:

- `data/processed_country_year.csv`
- `outputs/annual_correlations.csv`
- `outputs/regional_summary_2024.csv`
- `outputs/regional_change_1990_2024.csv`
- `outputs/country_change_1990_2024.csv`
- `outputs/summary.json`
- the three figures in `visualizations/`

## Verification and responsible sharing

The analysis was executed successfully from the repository root on 2 December 2026. The script checks the source schema, ISO-code format, valid indicator ranges, and duplicate country-year rows. The reported 2024 sample count and coefficients were checked against `outputs/annual_correlations.csv`, and the regional statements were checked against `outputs/regional_summary_2024.csv` and `outputs/regional_change_1990_2024.csv`. All visual axes include units where relevant and every figure cites the source. No passwords, API keys, personal data, or restricted datasets are used.
