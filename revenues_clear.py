import pandas as pd
from datetime import datetime

MIN_DATE = pd.Timestamp("1895-12-28")
MAX_DATE = pd.Timestamp(datetime.now().date())

def check_dates(df: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(df["date"], errors="coerce")
    mask_invalid = (dates < MIN_DATE) | (dates > MAX_DATE) | dates.isna()

    bad_rows = mask_invalid.sum()

    if bad_rows > 0:
        print(f"Found {bad_rows} rows with invalid dates. They will be removed.")
    else:
        print("All dates are within the valid range.")

    return df[~mask_invalid].copy()

def clean_distributor(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    report = {}
    rows_before = len(df)

    nan_mask = df.isna().any(axis=1)
    report["nan_rows"] = nan_mask.sum()
    df = df[~nan_mask]

    dash_mask = df["distributor"].astype(str).str.strip() == "-"
    report["dash_rows"] = dash_mask.sum()
    df = df[~dash_mask]

    rows_after = len(df)
    report["rows_before"] = rows_before
    report["rows_after"] = rows_after
    report["removed_total"] = rows_before - rows_after

    return df.copy(), report

def main():
    df = pd.read_csv("dataset/revenues_per_day.csv")
    df_clean, report = clean_distributor(df)
    df_clean = check_dates(df_clean)
    df_clean.to_csv("dataset/cleaned_revenues_per_day.csv", index=False)

    onlyfilms = (
        df_clean[["title"]]
        .drop_duplicates()
        .sort_values("title")
    )
    onlyfilms.to_csv("dataset/onlyfilms.csv", index=False)

    print("Report:")
    for k, v in report.items():
        print(f"{k}: {v}")

if __name__ == "__main__":
    main()
