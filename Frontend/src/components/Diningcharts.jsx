import { useEffect, useMemo, useState } from "react";
import "chart.js/auto";
import { Bar, Line } from "react-chartjs-2";
import DateRangeSlider from "./Daterangeslider";
import "./Diningcharts.css";
import RestaurantHeatmap from "./RestaurantHeatmap";

const COLORS = ["#0F2439", "#2D6A9F", "#C69214", "#5B829E", "#8C6D31", "#6F8796", "#B7A16A"];

// Helper function to fetch JSON data from a given URL, handle errors, and return a JSON response
async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Data request failed (${response.status})`);
  return response.json();
}

const hourLabel = (hour) => {
  const value = Number(hour);
  if (!Number.isFinite(value)) return hour;
  const suffix = value >= 12 ? "PM" : "AM";
  const display = value % 12 || 12;
  return `${display} ${suffix}`;
};

const baseOptions = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: "index", intersect: false },
  plugins: {
    legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8, padding: 18 } },
    tooltip: { padding: 12, backgroundColor: "#102A43", titleFont: { weight: "600" }, bodySpacing: 5 },
  },
  scales: {
    x: { grid: { display: false }, ticks: { color: "#64748B" } },
    y: { beginAtZero: true, grid: { color: "#E8EDF2" }, ticks: { color: "#64748B" } },
  },
};

// These are the state declarations and the main component for the dining charts. It fetches data based on selected restaurants, date range, and order method, and renders three different charts: orders by hour, average bump time by hour, and order volume by day. The component also handles loading states, errors, and outlier exclusion toggling.
export default function DiningCharts({ days, restaurants, selected, orderMethod, onRowsChange }) { // selected is part of the props and can now be used in this file
  const [range, setRange] = useState(() => {
    const last = Math.max(0, days.length - 1);
    return [0, last];
  });
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [excludeOutliers, setExcludeOutliers] = useState(true);

  const start = days[range[0]];
  const end = days[range[1]];

  useEffect(() => {
    if (!start || !end) return undefined;
    let cancelled = false;
    const params = new URLSearchParams({ start, end, method: orderMethod, outliers: excludeOutliers ? "exclude" : "include" });
    if (selected.length) selected.forEach((name) => params.append("restaurants", name));
    else params.append("restaurants", "");

    fetchJson(`/api/order-data/?${params.toString()}`)
      .then((data) => {
        if (cancelled) return;
        setError("");
        setRows(data);
        onRowsChange(data);
        setLoading(false);
      })
      .catch((requestError) => {
        if (!cancelled) {
          setError(requestError.message);
          setRows([]);
          onRowsChange([]);
          setLoading(false);
        }
      });

    return () => { cancelled = true; };
  }, [start, end, orderMethod, selected, excludeOutliers, onRowsChange]); // selected is in the dependency array so it re-fetches data whenever the selected restaurants change

  const visibleRestaurants = useMemo( 
    () => restaurants.filter((name) => selected.includes(name)), // For every restaurant in the restaurants array, check whether its name is also in the selected array. If it is, keep it. If not, leave it out
    [restaurants, selected], // useMemo stores the computed value of visibleRestaurants and only recalculates it when restaurants or selected change, improving performance by avoiding unnecessary recalculations on every render.
  );

  const bumpChartData = useMemo(() => { // useMemo stores the computed value of bumpChartData and only recalculates it when rows or visibleRestaurants change, improving performance by avoiding unnecessary recalculations on every render.
    const hours = [...new Set(rows.map((row) => Number(row.hour)))].sort((a, b) => a - b);
    const datasets = visibleRestaurants.map((name, index) => {
      const buckets = new Map();
      rows.filter((row) => row.restaurant === name && row.bumpMinutes !== null)
        .forEach((row) => {
          const current = buckets.get(Number(row.hour)) || { orders: 0, weighted: 0 };
          current.orders += Number(row.orders) || 0;
          current.weighted += (Number(row.orders) || 0) * Number(row.bumpMinutes);
          buckets.set(Number(row.hour), current);
        });
      return {
        label: name,
        data: hours.map((hour) => {
          const bucket = buckets.get(hour);
          return bucket?.orders ? Number((bucket.weighted / bucket.orders).toFixed(2)) : null;
        }),
        borderColor: COLORS[index % COLORS.length],
        backgroundColor: COLORS[index % COLORS.length],
        tension: 0.3,
        pointRadius: 3,
        pointHoverRadius: 5,
        spanGaps: true,
      };
    });
    return { labels: hours.map(hourLabel), datasets };
  }, [rows, visibleRestaurants]);

  const ordersByHourData = useMemo(() => { // useMemo stores the result of this calculation
    const hours = [...new Set(rows.map((row) => Number(row.hour)))].sort((a, b) => a - b);
    const datasets = visibleRestaurants.map((name, index) => {
      const totals = new Map();
      rows.filter((row) => row.restaurant === name).forEach((row) => {
        const hour = Number(row.hour);
        totals.set(hour, (totals.get(hour) || 0) + (Number(row.orders) || 0));
      });
      return {
        label: name,
        data: hours.map((hour) => totals.get(hour) || 0),
        backgroundColor: COLORS[index % COLORS.length],
        borderColor: COLORS[index % COLORS.length],
        tension: 0.3,
        pointRadius: 3,
        pointHoverRadius: 5,
        borderWidth: 2,
        fill: true,
      };
    });
    return { labels: hours.map(hourLabel), datasets };
  }, [rows, visibleRestaurants]);

  const volumeByWeekData = useMemo(() => {

  // Find the Monday of the week for any given date
  const getWeekStart = (date) => {
    const d = new Date(date + "T00:00:00Z");
    const day = d.getUTCDay();

    d.setUTCDate(d.getUTCDate() - ((day + 6) % 7));

    return d.toISOString().slice(0, 10);
  };

  // Create a sorted list of unique weeks
  const weekLabels = [];

  if (start && end) {
    const current = new Date(
      getWeekStart(start) + "T00:00:00Z"
    );

    const last = new Date(
      getWeekStart(end) + "T00:00:00Z"
    );

    while (current <= last) {
      weekLabels.push(current.toISOString().slice(0, 10));

      current.setUTCDate(current.getUTCDate() + 7);
    }
  }

  // Calculate weekly totals for each restaurant
  const datasets = visibleRestaurants.map((name, index) => {
    const totals = new Map();

    rows.filter((row) => row.restaurant === name)
      .forEach((row) => {
        const week = getWeekStart(row.date);

        totals.set(
          week,
          (totals.get(week) || 0) + (Number(row.orders) || 0)
        );
      });

    return {
      label: name,
      data: weekLabels.map((week) => totals.get(week) || 0),
      backgroundColor: COLORS[index % COLORS.length],
      borderColor: COLORS[index % COLORS.length],
      tension: 0.2,
      pointRadius: 0,
      pointHoverRadius: 5,
      borderWidth: 2,
      fill: false,
    };
  });

  return { labels: weekLabels, datasets };

}, [rows, visibleRestaurants, start, end]);

  const bumpOptions = useMemo(() => ({
    ...baseOptions,
    scales: {
      ...baseOptions.scales,
      x: { ...baseOptions.scales.x, title: { display: true, text: "Hour of day" } },
      y: { ...baseOptions.scales.y, title: { display: true, text: "Average minutes" } },
    },
  }), []);

  const orderHourOptions = useMemo(() => ({
    ...baseOptions,
    scales: {
      ...baseOptions.scales,
      x: { ...baseOptions.scales.x, stacked: true, title: { display: true, text: "Hour of day" } },
      y: { ...baseOptions.scales.y, stacked: true, title: { display: true, text: "Orders" } },
    },
  }), []);

  const volumeOptions = useMemo(() => ({
  ...baseOptions,
  scales: {
    ...baseOptions.scales,
    x: {
      ...baseOptions.scales.x,
      ticks: {
        ...baseOptions.scales.x.ticks,
        autoSkip: false,
        maxRotation: 0,
        callback: function(value, index) {
          const date = new Date(
            this.getLabelForValue(value) + "T00:00:00Z"
          );

          const previousDate = index > 0
            ? new Date(this.getLabelForValue(value - 1) + "T00:00:00Z")
            : null;

          // Only display a label when the month changes
          if (!previousDate ||
              date.getUTCMonth() !== previousDate.getUTCMonth()) {
            return date.toLocaleDateString("en-US", {
              month: "short",
              timeZone: "UTC",
            });
          }

          return "";
        },
      },
    },
    y: {
      ...baseOptions.scales.y,
      title: {
        display: true,
        text: "Weekly orders"
      },
    },
  },
}), []);

  const noSelection = selected.length === 0;

  return (
    <section className="dining-charts">
      <div className="section-title-row">
        <div><p className="eyebrow">EXPLORE THE DATA</p><h2>Order activity</h2></div>
        <button
          type="button"
          className={`outlier-button ${excludeOutliers ? "is-active" : ""}`}
          onClick={() => setExcludeOutliers((current) => !current)}
          disabled={noSelection}
        >
          <span className="toggle-indicator" />
          {excludeOutliers ? "Outliers excluded" : "Exclude outliers"}
        </button>
      </div>

      <div className="date-filter-card">
        <div className="date-filter-heading"><div><h3>Date range</h3><p>Choose the period to include in your analysis.</p></div><span className="date-range-tag">{days.length} dates available</span></div>
        {days.length > 0 ? <DateRangeSlider days={days} value={range} onCommit={setRange} /> : <p className="empty">No dates were returned by the database.</p>}
      </div>

      {error && <div className="chart-alert" role="alert">Couldn't load dashboard data: {error}</div>}
      {noSelection && <div className="empty-state"><strong>No restaurants selected</strong><span>Choose at least one restaurant in the filters to see its data.</span></div>}
      {!error && !noSelection && !loading && rows.length === 0 && start && (
        <div className="empty-state"><strong>No orders found for these filters</strong><span>Try a wider date range or a different order method.</span></div>
      )}

      {rows.length > 0 && (
        <div className={`charts-grid ${loading ? "is-loading" : ""}`}>
          <article className="chart-card chart-card-wide">
            <div className="chart-card-heading"><div><h3>Orders by hour</h3><p>Order volume across the selected date range</p></div><span className="chart-unit">ORDERS</span></div>
            <div className="chart-canvas"><Bar data={ordersByHourData} options={orderHourOptions} /></div>
          </article>
          <article className="chart-card chart-card-wide">
            <div className="chart-card-heading"><div><h3>Average bump time by hour</h3><p>Weighted average by restaurant</p></div><span className="chart-unit">MINUTES</span></div>
            <div className="chart-canvas"><Line data={bumpChartData} options={bumpOptions} /></div>
          </article>
          <article className="chart-card chart-card-wide">
            <div className="chart-card-heading">
              <div>
                <h3>Order volume by week</h3>
                <p>Weekly totals by restaurant</p>
              </div>
              <span className="chart-unit">ORDERS</span>
            </div>

            <div className="chart-canvas">
              <Line
                data={volumeByWeekData}
                options={volumeOptions}
              />
            </div>
          </article>
          <RestaurantHeatmap
              rows={rows}
              restaurants={visibleRestaurants}
              start={start}
              end={end}
          />
        </div>
      )}
      {loading && <p className="refresh-note">Updating charts with your selected filters…</p>}
    </section>
  );
}
