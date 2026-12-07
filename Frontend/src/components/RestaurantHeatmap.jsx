import { useMemo, useState } from "react";
import "./RestaurantHeatmap.css";

const WEEKDAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

const HEAT_COLORS = [
  "#EDF3F8",
  "#D6E5F0",
  "#A9C9DF",
  "#73A3C5",
  "#38749F",
  "#0F426B",
];

export default function RestaurantHeatmap({
  rows,
  restaurants,
  start,
  end,
}) {
  const [restaurant, setRestaurant] = useState("");

  // Default to all if the chosen restaurant is deselected
  const activeRestaurant = restaurants.includes(restaurant)
    ? restaurant
    : "";

  const { months, cells, maxValue } = useMemo(() => {

    // 1. Filter rows by restaurant
    const filteredRows = rows.filter((row) =>
      restaurants.includes(row.restaurant) &&
      (!activeRestaurant || row.restaurant === activeRestaurant)
    );

    // 2. Calculate total orders for each individual date
    const dailyTotals = new Map();

    filteredRows.forEach((row) => {
      dailyTotals.set(
        row.date,
        (dailyTotals.get(row.date) || 0) +
          (Number(row.orders) || 0)
      );
    });

    // 3. Generate every month in the selected date range
    const months = [];

    if (start && end) {
      const current = new Date(
        start.slice(0, 7) + "-01T00:00:00Z"
      );

      const last = new Date(
        end.slice(0, 7) + "-01T00:00:00Z"
      );

      while (current <= last) {
        months.push(current.toISOString().slice(0, 7));

        current.setUTCMonth(current.getUTCMonth() + 1);
      }
    }

    // 4. Group daily totals by month and weekday
    const buckets = new Map();

    dailyTotals.forEach((orders, date) => {
      const d = new Date(date + "T00:00:00Z");

      const month = date.slice(0, 7);
      const weekday = (d.getUTCDay() + 6) % 7;

      const key = `${month}-${weekday}`;

      const bucket = buckets.get(key) || {
        orders: 0,
        days: 0,
      };

      bucket.orders += orders;
      bucket.days += 1;

      buckets.set(key, bucket);
    });

    // 5. Calculate average daily orders
    const cells = WEEKDAYS.map((day, weekday) =>
      months.map((month) => {
        const bucket = buckets.get(`${month}-${weekday}`);

        return bucket
          ? bucket.orders / bucket.days
          : null;
      })
    );

    // 6. Find the highest value for the color scale
    const maxValue = Math.max(0, ...cells.flat());

    return { months, cells, maxValue };

  }, [rows, restaurants, activeRestaurant, start, end]);

  // Convert an average order count into a color index
  const getColorIndex = (value) => {
    if (!maxValue || value === null) return 0;

    return Math.min(
      HEAT_COLORS.length - 1,
      Math.floor((value / maxValue) * HEAT_COLORS.length)
    );
  };

  // Format month labels
  const monthLabel = (month) =>
    new Date(month + "-01T00:00:00Z").toLocaleDateString(
      "en-US",
      {
        month: "short",
        timeZone: "UTC",
      }
    );

  return (
    <article className="chart-card chart-card-wide">

      <div className="chart-card-heading">
        <div>
          <h3>Restaurant activity</h3>
          <p>Average daily orders by month and weekday</p>
        </div>

        <select
          className="heatmap-select"
          aria-label="Select restaurant"
          value={activeRestaurant}
          onChange={(e) => setRestaurant(e.target.value)}
        >
          <option value="">All restaurants</option>

          {restaurants.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
      </div>

      <div className="heatmap-container">
        <table className="restaurant-heatmap">
          <thead>
            <tr>
              <th></th>

              {months.map((month) => (
                <th key={month}>
                  {monthLabel(month)}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {WEEKDAYS.map((day, dayIndex) => (
              <tr key={day}>
                <th scope="row">{day}</th>

                {months.map((month, monthIndex) => {
                  const value = cells[dayIndex][monthIndex];
                  const colorIndex = getColorIndex(value);

                  return (
                    <td
                      key={month}
                      className="heatmap-cell"
                      style={{
                        backgroundColor:
                          value === null
                            ? "#E5E7EB"
                            : HEAT_COLORS[colorIndex],

                        color:
                          value !== null && colorIndex >= 4
                            ? "#FFFFFF"
                            : "#0F2439",
                      }}
                      title={
                        value === null
                          ? `${day}, ${monthLabel(month)}: No data`
                          : `${day}, ${monthLabel(month)}: ${value.toFixed(1)} average orders`
                      }
                    >
                      {value === null
                        ? "—"
                        : Math.round(value)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="heatmap-legend">
        <span>0 orders</span>

        {HEAT_COLORS.map((color) => (
          <div
            key={color}
            style={{ backgroundColor: color }}
          />
        ))}

        <span>{Math.round(maxValue)} orders</span>
      </div>

    </article>
  );
}