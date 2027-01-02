import numpy as np
import pandas as pd

def exponential_growth(population_df: pd.DataFrame, year: int) -> float:
    positive_population_df = population_df[population_df["value"] > 0]

    if len(positive_population_df) < 2:
        raise ValueError("At least two positive population observations are required")

    log_population_model = np.poly1d(
        np.polyfit(
            positive_population_df["year"],
            np.log(positive_population_df["value"]),
            deg=1,
        )
    )

    with np.errstate(over="ignore"):
        predicted_population = float(np.exp(log_population_model(year)))

    if not np.isfinite(predicted_population):
        raise ValueError("The requested year produces an estimate outside the supported range")

    return round(predicted_population)

def linear_interpolation(population_df: pd.DataFrame, year: int):
    lower_records = population_df.loc[population_df["year"] < year]
    upper_records = population_df.loc[population_df["year"] > year]

    if lower_records.empty or upper_records.empty:
        return None

    lower_record = lower_records.iloc[-1]
    upper_record = upper_records.iloc[0]

    lower_year = float(lower_record["year"])
    upper_year = float(upper_record["year"])
    lower_value = float(lower_record["value"])
    upper_value = float(upper_record["value"])

    fraction = (year - lower_year) / (upper_year - lower_year)
    return round(lower_value + (upper_value - lower_value) * fraction)
