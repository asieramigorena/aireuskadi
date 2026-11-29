// The series of a pollutant at a station, in its block of the panel: the last 24 hours (the value of
// each hour) or the last 7 or 30 days (the mean of each day), with the WHO guideline as a line. The
// same numbers go in a table that only screen readers read.
import { CategoryScale, Chart, Legend, LinearScale, LineController, LineElement, PointElement, Tooltip, type ChartDataset } from "chart.js";
import { el, fillSelect, labelled } from "./dom";
import { formatHour, formatMeasure, pollutantName } from "./format";
import { texts } from "./i18n";
import type { StationSeries, UnitStation } from "./types";

Chart.register(LineController, LineElement, PointElement, CategoryScale, LinearScale, Legend, Tooltip);

export type Period = "day" | "week" | "month";
const PERIODS: Period[] = ["day", "week", "month"];
const HOUR = 3600 * 1000;
const DAY = 24 * HOUR;

export interface SeriesRange {
  from: string;
  to: string;
  interval: "hour" | "day";
}

/** Asks the series of a pollutant at a station for a range (GET /stations/{id}/measurements). */
export type SeriesFn = (stationId: number, pollutant: string, range: SeriesRange) => Promise<StationSeries>;

/** The range of a period up to `now`: from the start of the hour a day before, by the hour (so 24
 * hours and the minutes of this one); 7 or 30 UTC days (today is the last one, partial) by the day,
 * whose mean is what the WHO guideline of 24 hours is about. */
export function seriesRange(period: Period, now: Date): SeriesRange {
  const to = now.toISOString();
  if (period === "day") {
    const from = new Date(Math.floor(now.getTime() / HOUR) * HOUR - 24 * HOUR);
    return { from: from.toISOString(), to, interval: "hour" };
  }
  const days = period === "week" ? 7 : 30;
  const today = Math.floor(now.getTime() / DAY) * DAY;
  return { from: new Date(today - (days - 1) * DAY).toISOString(), to, interval: "day" };
}

type SeriesPoint = StationSeries["points"][number];

/** "25 Nov" for a day; "25 Nov, 14:00 UTC" for an hour. */
function label(ts: string, interval: "hour" | "day"): string {
  if (interval === "hour") return formatHour(ts);
  const date = new Date(ts);
  return `${date.getUTCDate()} ${texts().months[date.getUTCMonth()]}`;
}

/** The button that opens the series and, once opened, the choice of pollutant and period, the chart,
 * the notes and the hidden table. `names` are the names of the pollutants of the card; the series
 * starts with the pollutant of the map if the station measures it. */
export function seriesSection(
  station: UnitStation,
  names: ReadonlyMap<string, string>,
  mapPollutant: string,
  load: SeriesFn,
): HTMLElement {
  const t = texts();
  const section = el("div", undefined, "series");
  const open = el("button", t.seriesButton, "open-series");
  open.type = "button";
  section.append(open);

  const readings = station.readings;
  const pollutant = el("select", undefined, "pollutant");
  const first = readings.some((reading) => reading.pollutant === mapPollutant) ? mapPollutant : readings[0].pollutant;
  fillSelect(pollutant, readings.map((reading) => [reading.pollutant, pollutantName(reading.pollutant, names.get(reading.pollutant))]), first);
  const period = el("select", undefined, "period");
  fillSelect(period, PERIODS.map((item) => [item, t.seriesPeriods[item]]), "day");
  const box = el("div", undefined, "series-chart");
  const canvas = el("canvas");
  box.append(canvas);
  const guideline = el("p", undefined, "note");
  const note = el("p", undefined, "note");
  const status = el("p");
  status.setAttribute("role", "status");
  // There from the start, so that a screen reader announces what is written in it later.
  section.append(status);
  const hidden = el("div", undefined, "visually-hidden");
  // Only the answer of the last choice is shown: an older one that arrives later is left out.
  let asked = 0;

  const clear = () => {
    Chart.getChart(canvas)?.destroy();
    guideline.textContent = note.textContent = "";
    hidden.replaceChildren();
  };

  const show = async () => {
    const reading = readings.find((item) => item.pollutant === pollutant.value);
    if (!reading) return;
    const mine = ++asked;
    const range = seriesRange(period.value as Period, new Date());
    status.textContent = t.loading;
    try {
      const { points } = await load(station.id, reading.pollutant, range);
      if (mine !== asked) return;
      clear();
      // The WHO guideline of the pollutant, if it has one. An 8-hour guideline is about the worst 8
      // hours of a day: it is not drawn against the means of the days.
      const limit = reading.who_guideline_ugm3;
      const limitPeriod = reading.who_period;
      const drawn = limitPeriod === "8h" && range.interval === "day" ? null : limit;
      status.textContent = points.length ? "" : t.seriesEmpty;
      if (limit === null || limitPeriod === null) {
        guideline.textContent = t.seriesNoGuideline;
      } else {
        guideline.textContent = t.seriesGuideline(limitPeriod, formatMeasure(limit, "µg/m3"));
        if (drawn === null) guideline.textContent += ` ${t.seriesEightHourDaily}`;
      }
      note.textContent = range.interval === "day" ? t.seriesDailyNote : limit !== null ? t.seriesHourlyNote : "";
      hidden.replaceChildren(seriesTable(points, range.interval, pollutantName(reading.pollutant, names.get(reading.pollutant))));
      // A panel drawn again while the answer came has a canvas that is no longer on the page.
      if (canvas.isConnected) drawSeriesChart(canvas, points, range.interval, drawn);
    } catch {
      if (mine !== asked) return;
      clear();
      status.textContent = t.serviceUnavailable;
    }
  };

  open.addEventListener("click", () => {
    open.hidden = true;
    status.before(labelled(t.seriesPollutantLabel, pollutant), labelled(t.seriesPeriodLabel, period), box, guideline, note);
    section.append(hidden);
    pollutant.focus();
    void show();
  });
  pollutant.addEventListener("change", () => void show());
  period.addEventListener("change", () => void show());
  return section;
}

/** The numbers of the chart, for the screen readers. */
function seriesTable(points: SeriesPoint[], interval: "hour" | "day", name: string): HTMLTableElement {
  const t = texts();
  const table = el("table");
  const head = el("tr");
  for (const title of [t.seriesTime, t.seriesValue]) {
    const cell = el("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  const body = el("tbody");
  for (const point of points) {
    const row = el("tr");
    const time = el("th", label(point.ts, interval));
    time.scope = "row";
    row.append(time, el("td", formatMeasure(point.value, "µg/m3")));
    body.append(row);
  }
  const thead = el("thead");
  thead.append(head);
  table.append(el("caption", t.seriesTableCaption(name)), thead, body);
  return table;
}

/** The line of the values and, if there is one, the WHO guideline as a dashed line. A day with fewer
 * than 18 hours measured (`coverage_ok` false) is a hollow point. */
function drawSeriesChart(canvas: HTMLCanvasElement, points: SeriesPoint[], interval: "hour" | "day", guideline: number | null): void {
  // Without a 2D context (an old browser, the tests) there is only the table.
  if (!canvas.getContext?.("2d")) return;
  const t = texts();
  const datasets: ChartDataset<"line", number[]>[] = [
    {
      label: t.seriesValue,
      data: points.map((point) => point.value),
      borderColor: "#1d6f8a",
      backgroundColor: points.map((point) => (point.coverage_ok === false ? "#ffffff" : "#1d6f8a")),
      pointRadius: 3,
      tension: 0.2,
    },
  ];
  if (guideline !== null) {
    datasets.push({
      label: t.seriesWhoLabel,
      data: points.map(() => guideline),
      borderColor: "#d1374e",
      backgroundColor: "#d1374e",
      pointRadius: 0,
      tension: 0,
      borderDash: [6, 4],
    });
  }
  new Chart(canvas, {
    type: "line",
    data: { labels: points.map((point) => label(point.ts, interval)), datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: { y: { beginAtZero: true, ticks: { callback: (value) => formatMeasure(Number(value), "µg/m3") } } },
      plugins: { legend: { display: false } },
    },
  });
}
