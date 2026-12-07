# -*- coding: utf-8 -*-

"""USU Dining Dashboard cleaning pipeline.
Accepts one CSV or Excel file and an explicit Mobile or Kiosk selection.
Returns a DataFrame; does not write to the database.
"""

import pandas as pd
import re
from pathlib import Path


# =========================================================
# DATABASE COLUMN FORMAT
# =========================================================

FINAL_COLUMNS = [
    "Date",
    "Time_Period",
    "Number_Of_Orders",
    "Avg_Bump_Time",
    "Low_Bump",
    "High_Bump",
    "Avg_No_Items",
    "Days",
    "Location",
    "Order_Type"
]


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def normalize_name(name):
    """Make column names easier to compare."""

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(name).strip().lower()
    )


def find_column(df, possible_names):
    """Find a column using several possible names."""

    normalized_columns = {
        normalize_name(column): column
        for column in df.columns
    }

    for name in possible_names:
        key = normalize_name(name)

        if key in normalized_columns:
            return normalized_columns[key]

    return None


def read_workbook(uploaded_file):
    """Read Excel worksheets or a single CSV table."""
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    path = Path(uploaded_file.name if hasattr(uploaded_file, "name") else uploaded_file)
    extension = path.suffix.lower()
    if extension == ".xlsx":
        sheets = pd.read_excel(uploaded_file, sheet_name=None)
    elif extension == ".csv":
        sheets = {path.stem: pd.read_csv(uploaded_file)}
    else:
        raise ValueError("Please upload an .xlsx or .csv file.")

    cleaned_sheets = {}

    for sheet_name, df in sheets.items():

        if df.empty:
            continue

        df.columns = df.columns.astype(str).str.strip()

        # Remove completely empty rows and columns
        df = df.dropna(how="all")
        df = df.dropna(axis=1, how="all")

        if df.empty:
            continue

        cleaned_sheets[sheet_name] = df

    if not cleaned_sheets:
        raise ValueError("No usable data was found in the file.")

    return cleaned_sheets


def format_date(date_value):
    """Convert a date into the dashboard's expected format."""

    if pd.isna(date_value):
        return None

    date_value = pd.to_datetime(date_value, errors="coerce")

    if pd.isna(date_value):
        return None

    return (
        f"{date_value.month}/"
        f"{date_value.day}/"
        f"{date_value.year}"
    )


def make_time_period(interval_start):
    """Create a 15-minute time-period label."""

    interval_end = (
        interval_start + pd.Timedelta(minutes=14)
    )

    return (
        f"{interval_start.hour}:"
        f"{interval_start.minute:02d}"
        f" - "
        f"{interval_end.strftime('%H:%M')}"
    )


def prepare_final_columns(df, order_type):
    """Standardize the final columns for the database."""

    df = df.copy()

    if "Order_Type" not in df.columns:
        df["Order_Type"] = order_type

    for column in FINAL_COLUMNS:
        if column not in df.columns:
            df[column] = None

    df = df[FINAL_COLUMNS].copy()

    # Standardize numeric values
    numeric_columns = [
        "Number_Of_Orders",
        "Avg_Bump_Time",
        "Low_Bump",
        "High_Bump"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    df["Number_Of_Orders"] = (
        df["Number_Of_Orders"]
        .fillna(0)
        .round()
        .astype(int)
    )

    return df


# =========================================================
# WORKSHEET IDENTIFICATION
# =========================================================

def is_kiosk_summary(df):
    """Identify aggregated kiosk data by its columns, not its filename."""
    return all(find_column(df, names) is not None for names in [
        ["Date"],
        ["Time_Period", "Time Period", "Time"],
        ["Number_Of_Orders", "Number Of Orders", "Order_Count"],
    ])

def is_kiosk_raw(df):
    """Identify potential raw kiosk data by its timestamp column."""

    return find_column(
        df,
        [
            "TransactionDateTime",
            "Transaction Date Time",
            "StartDateTime",
            "OrderDateTime",
            "OrderTimestamp",
            "DateTime",
            "Timestamp"
        ]
    ) is not None



def detect_interval_minutes(df):
    """Identify the interval length in a summarized worksheet."""

    time_col = find_column(
        df,
        ["Time_Period", "Time Period", "Time"]
    )

    if time_col is None:
        return None

    intervals = set()

    for value in df[time_col].dropna():

        parts = str(value).split("-")

        if len(parts) != 2:
            return None

        try:
            start = pd.to_datetime(parts[0].strip(), format="%H:%M")
            end = pd.to_datetime(parts[1].strip(), format="%H:%M")

            minutes = int((end - start).total_seconds() / 60) % 1440

            if minutes in (14, 15):
                intervals.add(15)
            elif minutes in (59, 60):
                intervals.add(60)
            else:
                return None

        except ValueError:
            return None

    if len(intervals) == 1:
        return intervals.pop()

    return None

def find_kiosk_worksheets(sheets):
    """Identify potential kiosk data worksheets."""

    candidates = []

    for sheet_name, df in sheets.items():

        if is_kiosk_summary(df):

            candidates.append({
                "name": sheet_name,
                "data": df,
                "type": "summary",
                "interval": detect_interval_minutes(df)
            })

        elif is_kiosk_raw(df):

            candidates.append({
                "name": sheet_name,
                "data": df,
                "type": "raw",
                "interval": None
            })

    if not candidates:
        raise ValueError(
            "No valid kiosk worksheets were found."
        )

    return candidates


def get_hourly_order_totals(cleaned_data):
    """Create hourly order totals for worksheet comparison."""

    data = cleaned_data.copy()

    data["Date"] = pd.to_datetime(
        data["Date"],
        errors="raise"
    ).dt.date

    data["Hour"] = pd.to_datetime(
        data["Time_Period"].str.split("-").str[0].str.strip(),
        format="%H:%M",
        errors="raise"
    ).dt.hour

    data["Location"] = (
        data["Location"].str.strip().str.lower()
    )

    data["Number_Of_Orders"] = pd.to_numeric(
        data["Number_Of_Orders"],
        errors="raise"
    )

    return (
        data.groupby(
            ["Date", "Location", "Hour"]
        )["Number_Of_Orders"]
        .sum()
        .sort_index()
    )


def select_kiosk_worksheet(sheets, restaurant_name=None):
    """Select a kiosk worksheet without importing duplicate summaries."""

    candidates = find_kiosk_worksheets(sheets)

    for candidate in candidates:

        if candidate["type"] == "summary":
            cleaned = clean_kiosk_summary(
                candidate["data"],
                restaurant_name
            )

            if candidate["interval"] is None:
                raise ValueError(
                    f"Unrecognized intervals in {candidate['name']}."
                )

        else:
            cleaned = clean_kiosk_raw(
                candidate["data"],
                restaurant_name
            )

            candidate["interval"] = 15

        if cleaned.empty:
            raise ValueError(
                f"No valid orders in {candidate['name']}."
            )

        candidate["cleaned"] = cleaned
        candidate["totals"] = get_hourly_order_totals(cleaned)

    if len(candidates) == 1:
        return candidates[0]["cleaned"]

    # Check whether all worksheets have matching hourly totals
    reference = candidates[0]["totals"]

    matching = all(
        reference.eq(candidate["totals"]).all()
        if reference.index.equals(candidate["totals"].index)
        else False
        for candidate in candidates
    )

    if matching:

        detailed = [
            candidate for candidate in candidates
            if candidate["interval"] == 15
        ]

        if len(detailed) == 1:
            selected = detailed[0]

            print("Selected worksheet:", selected["name"])

            return selected["cleaned"]

    names = ", ".join(
        candidate["name"] for candidate in candidates
    )

    raise ValueError(
        "Multiple possible kiosk worksheets were found. "
        "Please clarify which worksheet to import: " + names
    )

# =========================================================
# MOBILE DATA CLEANING
# =========================================================

def clean_mobile_sheet(df):

    df = df.copy()

    start_col = find_column(
        df,
        [
            "TransactionDateTime",
            "Transaction Date Time",
            "StartDateTime",
            "StartTime"
        ]
    )

    completion_col = find_column(
        df,
        [
            "Completed_Date_Time",
            "Completed Date_Time",
            "CompletedDateTime",
            "Completed Date Time",
            "FinishedTime"
        ]
    )

    location_col = find_column(
        df,
        ["Location", "Restaurant", "Restaurant_Name"]
    )

    if not start_col or not completion_col or not location_col:
        raise ValueError(
            "Mobile worksheet needs a start timestamp, "
            "completion timestamp, and location column."
        )

    # Convert timestamps
    start = pd.to_datetime(
        df[start_col],
        errors="coerce"
    )

    completion = pd.to_datetime(
        df[completion_col],
        errors="coerce"
    )

    # Calculate elapsed time in seconds
    elapsed = (completion - start).dt.total_seconds()

    cleaned = pd.DataFrame({
        "Interval_Start": start.dt.floor("15min"),
        "Location": df[location_col].astype(str).str.strip(),
        "Elapsed_Time": elapsed
    })

    # Remove invalid rows
    cleaned = cleaned.dropna(
        subset=["Interval_Start", "Elapsed_Time", "Location"]
    )

    cleaned = cleaned[
        (cleaned["Elapsed_Time"] >= 0)
        & (cleaned["Location"] != "")
        & (cleaned["Location"].str.lower() != "nan")
    ]

    return cleaned


def aggregate_mobile_data(df):

    grouped = (
        df.groupby(
            ["Interval_Start", "Location"],
            as_index=False
        )
        .agg(
            Number_Of_Orders=("Elapsed_Time", "size"),
            Avg_Bump_Time=("Elapsed_Time", "mean"),
            Low_Bump=("Elapsed_Time", "min"),
            High_Bump=("Elapsed_Time", "max")
        )
    )

    grouped["Date"] = grouped["Interval_Start"].apply(format_date)

    grouped["Time_Period"] = (
        grouped["Interval_Start"].apply(make_time_period)
    )

    grouped["Days"] = (
        grouped["Interval_Start"].dt.strftime("%a")
    )

    grouped["Order_Type"] = "Mobile"

    for column in [
        "Avg_Bump_Time",
        "Low_Bump",
        "High_Bump"
    ]:
        grouped[column] = grouped[column].round().astype(int)

    return prepare_final_columns(grouped, "Mobile")


# =========================================================
# KIOSK DATA: EXISTING INTERVAL SUMMARIES
# =========================================================

def clean_kiosk_summary(df, restaurant_name=None):

    df = df.copy()

    date_col = find_column(df, ["Date"])

    time_col = find_column(
        df,
        ["Time_Period", "Time Period", "Time"]
    )

    orders_col = find_column(
        df,
        ["Number_Of_Orders", "Number Of Orders", "Order_Count"]
    )

    location_col = find_column(
        df,
        ["Location", "Restaurant", "Restaurant_Name"]
    )

    avg_col = find_column(
        df,
        ["Avg_Bump_Time", "Average_Bump_Time", "Avg Bump Time"]
    )

    low_col = find_column(
        df,
        ["Low_Bump", "Low Bump", "Min_Bump"]
    )

    high_col = find_column(
        df,
        ["High_Bump", "High Bump", "Max_Bump"]
    )

    items_col = find_column(
    df,
    [
        "Avg_No_Items",
        "Avg No Items",
        "Average Number of Items",
        "Average Items",
        "Avg_Items"
    ]
)

    required = {
        "Date": date_col,
        "Time_Period": time_col,
        "Number_Of_Orders": orders_col,
    }

    missing = [
        name for name, column in required.items()
        if column is None
    ]

    if missing:
        raise ValueError(
            "Kiosk summary is missing columns: "
            + ", ".join(missing)
        )

    if location_col is not None:
        locations = df[location_col].astype("string").str.strip()
        locations = locations.replace("", pd.NA)
    else:
        locations = pd.Series(pd.NA, index=df.index, dtype="string")

    if restaurant_name:
        locations = locations.fillna(restaurant_name)

    if locations.isna().any():
        raise ValueError("Please provide a restaurant name.")

    cleaned = pd.DataFrame({
        "Date": df[date_col],
        "Time_Period": df[time_col],
        "Number_Of_Orders": df[orders_col],
        "Avg_Bump_Time": df[avg_col] if avg_col else None,
        "Low_Bump": df[low_col] if low_col else None,
        "High_Bump": df[high_col] if high_col else None,
        "Avg_No_Items": df[items_col] if items_col is not None else None,
        "Location": locations,
        "Order_Type": "Kiosk"
    })

    cleaned["Date"] = cleaned["Date"].apply(format_date)

    # Create day of week
    parsed_dates = pd.to_datetime(
        cleaned["Date"],
        errors="coerce"
    )

    cleaned["Days"] = parsed_dates.dt.strftime("%a")

    cleaned["Location"] = (
        cleaned["Location"].astype(str).str.strip()
    )

    return prepare_final_columns(cleaned, "Kiosk")


# =========================================================
# KIOSK DATA: RAW ORDER-LEVEL RECORDS
# =========================================================

def clean_kiosk_raw(df, restaurant_name=None):

    df = df.copy()

    start_col = find_column(
        df,
        [
            "TransactionDateTime",
            "Transaction Date Time",
            "StartDateTime",
            "OrderDateTime",
            "OrderTimestamp",
            "DateTime",
            "Timestamp"
        ]
    )

    completion_col = find_column(
        df,
        [
            "Completed_Date_Time",
            "CompletedDateTime",
            "Completed Date Time",
            "FinishedTime"
        ]
    )

    duration_col = find_column(
        df,
        [
            "Elapsed_Time",
            "Bump_Time",
            "BumpTime",
            "Ticket_Time",
            "TicketTime",
            "Duration_Seconds"
        ]
    )

    location_col = find_column(
        df,
        ["Location", "Restaurant", "Restaurant_Name"]
    )

    orders_col = find_column(
        df,
        ["Number_Of_Orders", "Order_Count"]
    )

    if not start_col:
        raise ValueError(
            "Raw kiosk data needs an order timestamp. "
            "I cannot create 15-minute intervals without one."
        )

    if location_col is not None:
        locations = df[location_col].astype("string").str.strip()
        locations = locations.replace("", pd.NA)
    else:
        locations = pd.Series(pd.NA, index=df.index, dtype="string")

    if restaurant_name:
        locations = locations.fillna(restaurant_name)

    if locations.isna().any():
        raise ValueError("Please provide a restaurant name.")

    start = pd.to_datetime(
        df[start_col],
        errors="coerce"
    )

    # Calculate bump time if a completion timestamp exists
    if completion_col:

        completion = pd.to_datetime(
            df[completion_col],
            errors="coerce"
        )

        elapsed = (
            completion - start
        ).dt.total_seconds()

    elif duration_col:

        elapsed = pd.to_numeric(
            df[duration_col],
            errors="coerce"
        )

    else:
        # Order counts can still be calculated without bump times
        elapsed = pd.Series(
            pd.NA,
            index=df.index,
            dtype="Float64"
        )

    if orders_col:
        order_counts = pd.to_numeric(
            df[orders_col],
            errors="coerce"
        ).fillna(0)
    else:
        order_counts = pd.Series(
            1,
            index=df.index
        )

    cleaned = pd.DataFrame({
    "Interval_Start": start.dt.floor("15min"),
    "Location": locations,
    "Elapsed_Time": elapsed,
    "Order_Count": order_counts
})

    cleaned = cleaned.dropna(
        subset=["Interval_Start", "Location"]
    )

    cleaned = cleaned[
        (cleaned["Elapsed_Time"].isna())
        | (cleaned["Elapsed_Time"] >= 0)
    ]

    cleaned = cleaned[
        (cleaned["Location"] != "")
        & (cleaned["Location"].str.lower() != "nan")
    ]

    # Aggregate raw kiosk orders into 15-minute intervals
    grouped = (
        cleaned.groupby(
            ["Interval_Start", "Location"],
            as_index=False
        )
        .agg(
            Number_Of_Orders=("Order_Count", "sum"),
            Avg_Bump_Time=("Elapsed_Time", "mean"),
            Low_Bump=("Elapsed_Time", "min"),
            High_Bump=("Elapsed_Time", "max")
        )
    )

    grouped["Date"] = grouped["Interval_Start"].apply(format_date)

    grouped["Time_Period"] = (
        grouped["Interval_Start"].apply(make_time_period)
    )

    grouped["Days"] = (
        grouped["Interval_Start"].dt.strftime("%a")
    )

    grouped["Order_Type"] = "Kiosk"

    for column in [
        "Avg_Bump_Time",
        "Low_Bump",
        "High_Bump"
    ]:
        grouped[column] = grouped[column].round()

    return prepare_final_columns(grouped, "Kiosk")


# =========================================================
# MAIN PIPELINE
# =========================================================

def process_pipeline(uploaded_file, order_type, restaurant_name=None):
    """Clean a single-method upload without writing to PostgreSQL."""
    order_type = str(order_type).strip().lower()
    restaurant_name = str(restaurant_name or "").strip()
    if order_type not in ("mobile", "kiosk"):
        raise ValueError("Order type must be Mobile or Kiosk.")

    sheets = read_workbook(uploaded_file)

    if order_type == "kiosk":

        combined = select_kiosk_worksheet(
            sheets,
            restaurant_name
        )

    else:

        results = []

        for sheet_name, df in sheets.items():

            try:
                results.append(clean_mobile_sheet(df))

            except ValueError as exc:
                raise ValueError(f"{sheet_name}: {exc}") from exc

        combined = pd.concat(results, ignore_index=True)
        combined = aggregate_mobile_data(combined)

        if combined.empty:
            raise ValueError("No valid orders were found in the file.")

        # Do not silently discard overlapping summaries; report them for review.
        duplicate_keys = combined.duplicated(
            subset=["Date", "Time_Period", "Location", "Order_Type"],
            keep=False
        )
        if duplicate_keys.any():
            print("Warning: rows sharing an interval key:", int(duplicate_keys.sum()))

        combined["_Sort_Date"] = pd.to_datetime(combined["Date"], errors="coerce")
        combined = (combined.sort_values(["_Sort_Date", "Location", "Time_Period"])
                    .drop(columns=["_Sort_Date"]).reset_index(drop=True))
        print("Order type:", order_type)
        print("Total records:", len(combined))
    return combined

