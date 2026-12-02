"""Reproduce the GDP per capita and adult obesity portfolio analysis.

Run from the repository root:
    python notebooks/analysis.py

Add --refresh to download the current OWID chart export again. Without that
flag, the archived CSV in data/ is used so the reported results are stable.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
FIGURE_DIR = ROOT / "visualizations"
RAW_PATH = DATA_DIR / "obesity_vs_gdp.csv"
DATA_URL = "https://ourworldindata.org/grapher/obesity-vs-gdp.csv"
SOURCE_URL = "https://ourworldindata.org/grapher/obesity-vs-gdp"
START_YEAR = 1990
END_YEAR = 2024
REGIONS = ["Africa", "Asia", "Europe", "North America", "Oceania", "South America"]
COLORS = dict(zip(REGIONS, sns.color_palette("colorblind", len(REGIONS))))
SOURCE_NOTE = "Source: WHO GHO and World Bank via Our World in Data (downloaded 2 Dec 2026)."


def download_data() -> None:
    """Download the public OWID chart export, which includes OWID world regions."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    request = Request(DATA_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=60) as response:
        RAW_PATH.write_bytes(response.read())


def load_and_clean() -> pd.DataFrame:
    """Return country-year observations with both indicators and a named region."""
    if not RAW_PATH.exists():
        download_data()

    raw = pd.read_csv(RAW_PATH)
    expected = {"Entity", "Code", "Year", "Obesity prevalence", "GDP per capita", "World region according to OWID"}
    missing = expected.difference(raw.columns)
    if missing:
        raise ValueError(f"The source schema changed; missing columns: {sorted(missing)}")

    df = raw.rename(
        columns={
            "Entity": "country",
            "Code": "iso_code",
            "Year": "year",
            "Obesity prevalence": "obesity_pct",
            "GDP per capita": "gdp_per_capita_2021_ppp",
            "World region according to OWID": "region",
        }
    )
    df = df.loc[df["year"].between(START_YEAR, END_YEAR)].copy()
    df = df.dropna(subset=["iso_code", "obesity_pct", "gdp_per_capita_2021_ppp", "region"])
    df = df.loc[df["iso_code"].str.fullmatch(r"[A-Z]{3}")].copy()
    df = df.loc[df["region"].isin(REGIONS)].copy()
    df = df.loc[(df["gdp_per_capita_2021_ppp"] > 0) & df["obesity_pct"].between(0, 100)].copy()

    duplicated = df.duplicated(["iso_code", "year"], keep=False)
    if duplicated.any():
        raise ValueError("Duplicate country-year rows require manual review before analysis.")

    df["year"] = df["year"].astype(int)
    df["log10_gdp_per_capita"] = np.log10(df["gdp_per_capita_2021_ppp"])
    return df.sort_values(["country", "year"]).reset_index(drop=True)


def safe_correlations(frame: pd.DataFrame) -> dict[str, float | int]:
    """Calculate correlations only when a year has enough paired observations."""
    n = len(frame)
    if n < 3 or frame[["obesity_pct", "gdp_per_capita_2021_ppp"]].nunique().min() < 2:
        return {"n_countries": n, "pearson_raw_gdp": np.nan, "pearson_log10_gdp": np.nan, "spearman_rank": np.nan}
    return {
        "n_countries": n,
        "pearson_raw_gdp": pearsonr(frame["gdp_per_capita_2021_ppp"], frame["obesity_pct"]).statistic,
        "pearson_log10_gdp": pearsonr(frame["log10_gdp_per_capita"], frame["obesity_pct"]).statistic,
        "spearman_rank": spearmanr(frame["gdp_per_capita_2021_ppp"], frame["obesity_pct"]).statistic,
    }


def build_tables(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    annual = pd.DataFrame(
        [{"year": int(year), **safe_correlations(group)} for year, group in df.groupby("year")]
    )

    latest = df.loc[df["year"] == END_YEAR]
    regional_latest = (
        latest.groupby("region")
        .agg(
            countries=("iso_code", "count"),
            mean_obesity_pct=("obesity_pct", "mean"),
            median_obesity_pct=("obesity_pct", "median"),
            median_gdp_per_capita_2021_ppp=("gdp_per_capita_2021_ppp", "median"),
        )
        .reindex(REGIONS)
        .reset_index()
    )

    benchmark = df.loc[df["year"].isin([START_YEAR, END_YEAR])]
    regional_change = (
        benchmark.groupby(["region", "year"])["obesity_pct"]
        .median()
        .unstack("year")
        .reindex(REGIONS)
        .rename(columns={START_YEAR: "median_obesity_1990_pct", END_YEAR: "median_obesity_2024_pct"})
    )
    regional_change["median_change_percentage_points"] = (
        regional_change["median_obesity_2024_pct"] - regional_change["median_obesity_1990_pct"]
    )
    regional_change = regional_change.reset_index()

    country_change = (
        df.loc[df["year"].isin([START_YEAR, END_YEAR])]
        .pivot(index=["country", "iso_code", "region"], columns="year", values=["obesity_pct", "gdp_per_capita_2021_ppp"])
        .dropna()
    )
    country_change.columns = [f"{metric}_{year}" for metric, year in country_change.columns]
    country_change = country_change.reset_index()
    country_change["obesity_change_percentage_points"] = (
        country_change[f"obesity_pct_{END_YEAR}"] - country_change[f"obesity_pct_{START_YEAR}"]
    )
    country_change["log10_gdp_change"] = np.log10(country_change[f"gdp_per_capita_2021_ppp_{END_YEAR}"]) - np.log10(
        country_change[f"gdp_per_capita_2021_ppp_{START_YEAR}"]
    )
    return annual, regional_latest, regional_change, country_change


def money_tick(value: float, _position: int) -> str:
    if value >= 1000:
        return f"${value / 1000:.0f}k"
    return f"${value:.0f}"


def plot_latest_cross_section(df: pd.DataFrame, annual: pd.DataFrame) -> None:
    latest = df.loc[df["year"] == END_YEAR]
    result = annual.loc[annual["year"] == END_YEAR].iloc[0]

    fig, ax = plt.subplots(figsize=(12, 7.5))
    for region in REGIONS:
        group = latest.loc[latest["region"] == region]
        ax.scatter(
            group["gdp_per_capita_2021_ppp"],
            group["obesity_pct"],
            s=48,
            alpha=0.76,
            color=COLORS[region],
            edgecolor="white",
            linewidth=0.35,
            label=region,
        )

    slope, intercept = np.polyfit(latest["log10_gdp_per_capita"], latest["obesity_pct"], 1)
    x_grid = np.linspace(latest["log10_gdp_per_capita"].min(), latest["log10_gdp_per_capita"].max(), 250)
    ax.plot(10**x_grid, intercept + slope * x_grid, color="#202124", linewidth=2.2, label="Linear fit on log10 GDP")

    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(money_tick))
    ax.set_xlabel("GDP per capita, PPP (constant 2021 international dollars, log scale)", fontsize=11)
    ax.set_ylabel("Adult obesity prevalence (% of adults aged 18+)", fontsize=11)
    ax.set_title("Economic Development and Adult Obesity Across Countries, 2024", fontsize=16, weight="bold", pad=16)
    ax.text(
        0.015,
        0.97,
        f"Pearson r (log10 GDP) = {result['pearson_log10_gdp']:.2f}\nCountries = {int(result['n_countries'])}",
        transform=ax.transAxes,
        va="top",
        fontsize=11,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "white", "edgecolor": "#bbbbbb", "alpha": 0.92},
    )
    ax.grid(axis="y", alpha=0.2)
    ax.set_ylim(bottom=0)
    ax.legend(loc="lower right", frameon=True, fontsize=9, title="OWID region / fit")
    fig.text(0.01, 0.01, SOURCE_NOTE + " Association does not establish causation.", fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIGURE_DIR / "gdp_obesity_2024.svg", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_annual_correlations(annual: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11, 6.5))
    ax.plot(annual["year"], annual["pearson_log10_gdp"], marker="o", markersize=3.5, linewidth=2, label="Pearson r: log10 GDP")
    ax.plot(annual["year"], annual["spearman_rank"], marker="o", markersize=3.2, linewidth=1.8, label="Spearman rank correlation")
    ax.axhline(0, color="#666666", linewidth=0.8)
    ax.set_xticks(np.arange(START_YEAR, END_YEAR + 1, 5))
    ax.set_xlim(START_YEAR, END_YEAR)
    ax.set_xlabel("Year")
    ax.set_ylabel("Cross-country correlation with adult obesity prevalence")
    ax.set_title("How the GDP–Obesity Association Changed, 1990–2024", fontsize=16, weight="bold", pad=14)
    ax.grid(alpha=0.22)
    ax.legend(loc="best")
    fig.text(0.01, 0.01, SOURCE_NOTE + " Each year uses available paired country observations.", fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIGURE_DIR / "annual_correlation_1990_2024.svg", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_regional_change(regional_change: pd.DataFrame) -> None:
    plot_data = regional_change.melt(
        id_vars="region",
        value_vars=["median_obesity_1990_pct", "median_obesity_2024_pct"],
        var_name="year",
        value_name="median_obesity_pct",
    )
    plot_data["year"] = plot_data["year"].map({"median_obesity_1990_pct": "1990", "median_obesity_2024_pct": "2024"})

    fig, ax = plt.subplots(figsize=(11, 6.5))
    sns.barplot(data=plot_data, x="region", y="median_obesity_pct", hue="year", palette=["#9aa5b1", "#2a6f97"], ax=ax)
    ax.set_xlabel("OWID world region")
    ax.set_ylabel("Median adult obesity prevalence (%)")
    ax.set_title("Median Adult Obesity Prevalence by Region, 1990 and 2024", fontsize=16, weight="bold", pad=14)
    ax.grid(axis="y", alpha=0.2)
    ax.legend(title="Year")
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f", padding=2, fontsize=9)
    fig.text(0.01, 0.01, SOURCE_NOTE + " Medians are unweighted across countries with available data.", fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIGURE_DIR / "regional_obesity_1990_2024.svg", dpi=180, bbox_inches="tight")
    plt.close(fig)


def rounded_records(frame: pd.DataFrame, digits: int = 4) -> list[dict]:
    clean = frame.copy()
    for column in clean.select_dtypes(include=[np.floating]).columns:
        clean[column] = clean[column].round(digits)
    return json.loads(clean.to_json(orient="records"))


def main(refresh: bool = False) -> None:
    for directory in [DATA_DIR, OUTPUT_DIR, FIGURE_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
    if refresh:
        download_data()

    sns.set_theme(style="whitegrid", context="notebook")
    df = load_and_clean()
    annual, regional_latest, regional_change, country_change = build_tables(df)

    df.to_csv(DATA_DIR / "processed_country_year.csv", index=False)
    annual.to_csv(OUTPUT_DIR / "annual_correlations.csv", index=False)
    regional_latest.to_csv(OUTPUT_DIR / "regional_summary_2024.csv", index=False)
    regional_change.to_csv(OUTPUT_DIR / "regional_change_1990_2024.csv", index=False)
    country_change.to_csv(OUTPUT_DIR / "country_change_1990_2024.csv", index=False)

    plot_latest_cross_section(df, annual)
    plot_annual_correlations(annual)
    plot_regional_change(regional_change)

    latest = annual.loc[annual["year"] == END_YEAR].iloc[0]
    first = annual.loc[annual["year"] == START_YEAR].iloc[0]
    highest_region = regional_latest.loc[regional_latest["median_obesity_pct"].idxmax()]
    lowest_region = regional_latest.loc[regional_latest["median_obesity_pct"].idxmin()]
    summary = {
        "source": SOURCE_URL,
        "study_period": f"{START_YEAR}-{END_YEAR}",
        "analysis_sample": "Available country-year observations with both indicators and an OWID region",
        "total_country_year_observations": int(len(df)),
        "countries_in_2024": int(latest["n_countries"]),
        "pearson_raw_gdp_2024": round(float(latest["pearson_raw_gdp"]), 3),
        "pearson_log10_gdp_2024": round(float(latest["pearson_log10_gdp"]), 3),
        "spearman_2024": round(float(latest["spearman_rank"]), 3),
        "pearson_log10_gdp_1990": round(float(first["pearson_log10_gdp"]), 3),
        "spearman_1990": round(float(first["spearman_rank"]), 3),
        "countries_in_1990": int(first["n_countries"]),
        "highest_median_obesity_region_2024": highest_region["region"],
        "highest_median_obesity_pct_2024": round(float(highest_region["median_obesity_pct"]), 2),
        "lowest_median_obesity_region_2024": lowest_region["region"],
        "lowest_median_obesity_pct_2024": round(float(lowest_region["median_obesity_pct"]), 2),
        "countries_with_both_1990_and_2024": int(len(country_change)),
        "annual_correlations": rounded_records(annual, 4),
        "regional_summary_2024": rounded_records(regional_latest, 3),
        "regional_change": rounded_records(regional_change, 3),
    }
    (OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("Analysis complete.")
    print(f"Country-year observations: {len(df):,}")
    print(f"2024: n={int(latest['n_countries'])}, Pearson log10 GDP r={latest['pearson_log10_gdp']:.3f}, Spearman rho={latest['spearman_rank']:.3f}")
    print(f"1990: n={int(first['n_countries'])}, Pearson log10 GDP r={first['pearson_log10_gdp']:.3f}, Spearman rho={first['spearman_rank']:.3f}")
    print("\nRegional medians, 2024:")
    print(regional_latest[["region", "countries", "median_obesity_pct"]].round(2).to_string(index=False))
    print("\nFigures written to", FIGURE_DIR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Download the latest OWID export before analysing")
    args = parser.parse_args()
    main(refresh=args.refresh)
