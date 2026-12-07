from .models import (Restaurant,OrderMethod,Hour,Quarter,Combined_Orders)
import pandas as pd
from functools import lru_cache
from .data_pipeline import detect_interval_minutes

@lru_cache(maxsize=256)
def interval_length(value):
    return detect_interval_minutes(pd.DataFrame({"Time_Period": [value]}))

def get_lookup_tables():

    restaurants = {
        row.restaurant.strip().lower(): row.restaurant_id
        for row in Restaurant.objects.exclude(restaurant__isnull=True)
    }

    order_methods = {
        row.order_type.strip().lower(): row.order_id
        for row in OrderMethod.objects.all()
    }

    hours = {
        row.hour_interval.hour: row.hour
        for row in Hour.objects.all()
    }

    quarters = {
        int(row.quarter.lower): row.quarter_id
        for row in Quarter.objects.all()
    }

    return restaurants, order_methods, hours, quarters


# adding new restaurants to the database
def find_unknown_restaurants(cleaned_data):

    restaurants, _, _, _ = get_lookup_tables()

    uploaded_restaurants = (
        cleaned_data["Location"]
        .dropna()
        .str.strip()
        .unique()
    )

    unknown_restaurants = [
        name for name in uploaded_restaurants
        if name.lower() not in restaurants
    ]

    return sorted(unknown_restaurants)

def add_new_restaurants(restaurant_names):

    added_restaurants = []

    for name in restaurant_names:

        name = name.strip()

        if not name:
            continue

        existing = Restaurant.objects.filter(
            restaurant__iexact=name
        ).first()

        if existing is None:

            restaurant = Restaurant.objects.create(
                restaurant=name
            )

            added_restaurants.append({
                "restaurant_id": restaurant.restaurant_id,
                "restaurant": restaurant.restaurant
            })

    return added_restaurants

def prepare_order_records(cleaned_data, import_record):
    restaurants, order_methods, hours, quarters = get_lookup_tables()

    records = []
    seen = set()
    hour_types = {}

    for _, row in cleaned_data.iterrows():
        restaurant_name = str(row["Location"]).strip().lower()
        order_type = str(row["Order_Type"]).strip().lower()

        restaurant_id = restaurants[restaurant_name]
        order_method_id = order_methods[order_type]

        order_date = pd.to_datetime(row["Date"]).date()
        if pd.isna(order_date):
            raise ValueError("Missing order date.")

        start_time = str(row["Time_Period"]).split("-")[0].strip()
        hour, minute = map(int, start_time.split(":"))

        hour_id = hours[hour]
        interval_minutes = interval_length(str(row["Time_Period"]))

        if interval_minutes == 15 and minute in (0, 15, 30, 45):
            quarter_id = quarters[(minute // 15) * 15]
        elif interval_minutes == 60 and minute == 0:
            quarter_id = None
        else:
            raise ValueError(f"Invalid time interval: {row['Time_Period']}")

        hour_key = (restaurant_id, order_method_id, order_date, hour_id)
        key = (*hour_key, quarter_id)
        if key in seen or (hour_key in hour_types and hour_types[hour_key] != interval_minutes):
            raise ValueError("Duplicate or overlapping intervals in uploaded data.")
        seen.add(key)
        hour_types[hour_key] = interval_minutes
        number_of_orders = int(row["Number_Of_Orders"])
        if number_of_orders < 0:
            raise ValueError("Order counts cannot be negative.")

        low_bump = (
            round(float(row["Low_Bump"]) / 60, 2)
            if pd.notna(row["Low_Bump"]) else None
        )

        high_bump = (
            round(float(row["High_Bump"]) / 60, 2)
            if pd.notna(row["High_Bump"]) else None
        )

        avg_bump_time = (
            round(float(row["Avg_Bump_Time"]) / 60, 2)
            if pd.notna(row["Avg_Bump_Time"]) else None
        )

        avg_no_items = (
            round(float(row["Avg_No_Items"]), 2)
            if pd.notna(row.get("Avg_No_Items"))
            else None
)

        record = Combined_Orders(
            restaurant_id=restaurant_id,
            order_method_id=order_method_id,
            date=order_date,
            time_period_hour_id=hour_id,
            time_period_quarter_id=quarter_id,
            number_of_orders=number_of_orders,
            low_bump=low_bump,
            high_bump=high_bump,
            avg_no_items=avg_no_items,
            avg_bump_time=avg_bump_time,
            import_record=import_record
        )

        for value in (low_bump, high_bump, avg_bump_time, avg_no_items):
            if value is not None and not (0 <= value <= 9999.99):
                raise ValueError("A numeric measurement is outside the supported range.")
        records.append(record)

    return records