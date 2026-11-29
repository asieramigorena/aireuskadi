// The trend of the inventory 1990-2024 in the panel: the tonnes of a pollutant in the whole Basque
// Country, year by year, split by sector. Chart.js draws it; what it says in words (the title, the
// totals of the first and the last year, the notes) is written here, so that it can be read without
// seeing the chart.
import { BarController, BarElement, CategoryScale, Chart, Legend, LinearScale, Tooltip } from "chart.js";
import { ApiError } from "./api";
import { appLink, el, fillSelect } from "./dom";
import { formatDay, formatTonnes, pollutantName } from "./format";
import { texts } from "./i18n";
import { trendUrl, type Classification, type Selection } from "./router";
import type { Inventory } from "./types";

// Only the pieces of Chart.js that a bar chart uses: the rest stays out of the bundle.
Chart.register(BarController, BarElement, CategoryScale, LinearScale, Legend, Tooltip);

/** The pollutants of the inventory, in the order of its sheets; methane is only a total. */
const INVENTORY_POLLUTANTS = ["NOX", "SOX", "NH3", "NMVOC", "CO", "TSP", "PM10", "PM25", "CH4"];

interface TrendSeries {
  years: number[];
  /** One per sector, with its tonnes in each year of `years` (0 if it has none that year). */
  sectors: { code: string; name: string; values: number[] }[];
}

const own = (table: Record<string, string>, key: string) => (Object.hasOwn(table, key) ? table[key] : undefined);

/** The chart's data: every year once, and one line per sector in the order the API gives them. */
export function trendSeries(inventory: Inventory): TrendSeries {
  const years = [...new Set(inventory.series.map((point) => point.year))].sort((a, b) => a - b);
  const sectors: TrendSeries["sectors"] = [];
  for (const point of inventory.series) {
    let sector = sectors.find((known) => known.code === point.sector.code);
    if (!sector) {
      const name = own(texts().sectors, `${inventory.classification}-${point.sector.code}`) ?? point.sector.name;
      sector = { code: point.sector.code, name, values: years.map(() => 0) };
      sectors.push(sector);
    }
    sector.values[years.indexOf(point.year)] = point.value;
  }
  return { years, sectors };
}

/** The inventory of the pollutant by the sectors that are chosen; methane is only published as a
 * total. null when the inventory has nothing of the pollutant (the API answers 404). */
export async function loadTrend(
  api: { inventory: (pollutant: string, classification: string, signal?: AbortSignal) => Promise<Inventory> },
  pollutant: string,
  classification: Classification,
  signal?: AbortSignal,
): Promise<Inventory | null> {
  try {
    return await api.inventory(pollutant, pollutant === "CH4" ? "TOTAL" : classification, signal);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/** The title of the panel: the pollutant and the years that the inventory has. */
export function trendTitle(pollutant: string, inventory: Inventory | null): string {
  const name = pollutantName(pollutant);
  if (!inventory || inventory.series.length === 0) return name;
  const { years } = trendSeries(inventory);
  return texts().trendTitle(name, years[0], years[years.length - 1]);
}

/** What goes in the panel under its title: the choice of the pollutant and of the sectors, the
 * notes, the place of the chart (a canvas that `drawTrendChart` fills) and the credit. */
export function trendSection(
  inventory: Inventory | null,
  selection: Selection,
  classification: Classification,
  navigate: (url: string) => void,
): HTMLElement {
  const section = el("section", undefined, "trend");

  const choice = el("select");
  choice.setAttribute("aria-label", texts().inventoryPollutantLabel);
  // A pollutant that the address says and that is not in the list is added (fillSelect).
  fillSelect(choice, INVENTORY_POLLUTANTS.map((code) => [code, pollutantName(code)]), selection.pollutant);
  choice.addEventListener("change", () => navigate(trendUrl({ ...selection, pollutant: choice.value }, classification)));
  section.append(choice);

  // Methane has no sectors: there is nothing to choose.
  if (selection.pollutant !== "CH4") {
    const choices = el("nav");
    choices.setAttribute("aria-label", texts().sectorsLabel);
    for (const kind of ["SNAP", "NFR"] as const) {
      const link = appLink(kind, trendUrl(selection, kind), navigate);
      link.className = "sectors";
      if (kind === classification) link.setAttribute("aria-current", "true");
      choices.append(link);
    }
    section.append(choices);
  }

  if (!inventory || inventory.series.length === 0) {
    section.append(el("p", texts().noInventory, "none"));
    return section;
  }
  if (selection.pollutant === "CH4") section.append(el("p", texts().methaneTotalOnly, "note"));
  if (classification === "NFR" && selection.pollutant === "TSP") section.append(el("p", texts().nfrParticlesNote, "note"));

  // The chart is a picture: its words are the totals of the first and the last year.
  const { years, sectors } = trendSeries(inventory);
  const total = (index: number) => sectors.reduce((sum, sector) => sum + sector.values[index], 0);
  const last = years.length - 1;
  const canvas = el("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", texts().trendSummary(formatTonnes(total(0)), years[0], formatTonnes(total(last)), years[last]));
  const box = el("div", undefined, "chart");
  box.append(canvas);
  // The source and the last update of its edition, which the legal notice of Open Data Euskadi asks
  // to mention.
  const credit = el("p", inventory.attribution, "credit");
  if (inventory.updated_on) credit.textContent += `. ${texts().updatedOn(formatDay(inventory.updated_on))}`;
  section.append(box, lastYearTable(sectors, years[last], last), credit);
  return section;
}

/** The split of the last year in words, for whoever does not see the chart: a table that is read
 * aloud but not shown. It goes inside a box that is not seen: a table hidden by itself still showed
 * its caption in some browsers, and the tables of the panel have a width of their own. */
function lastYearTable(sectors: TrendSeries["sectors"], year: number, index: number): HTMLDivElement {
  const hidden = el("div", undefined, "visually-hidden");
  const table = el("table");
  const body = el("tbody");
  for (const sector of sectors) {
    const row = el("tr");
    const name = el("th", sector.name);
    name.scope = "row";
    row.append(name, el("td", formatTonnes(sector.values[index])));
    body.append(row);
  }
  table.append(el("caption", texts().trendTableCaption(year)), body);
  hidden.append(table);
  return hidden;
}

// One colour per sector, enough for the 11 SNAP ones: each one at least 3:1 against the pale panel,
// and a white line between the parts of a bar so that two neighbours are told apart.
const COLOURS = ["#1f6f8b", "#b5502b", "#3d405b", "#3b7a57", "#8a6100", "#6d597a", "#a03e58", "#2f5f86", "#1b7470", "#6b5a00", "#4f596b"];

/** Draws the stacked bars of the series in the canvas; main.ts destroys the chart before the panel
 * is drawn again. */
export function drawTrendChart(canvas: HTMLCanvasElement, series: TrendSeries): void {
  new Chart(canvas, {
    type: "bar",
    data: {
      labels: series.years.map(String),
      datasets: series.sectors.map((sector, index) => ({
        label: sector.name,
        data: sector.values,
        backgroundColor: COLOURS[index % COLOURS.length],
        borderColor: "#ffffff",
        borderWidth: 1,
      })),
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: {
        x: { stacked: true },
        y: { stacked: true, ticks: { callback: (value) => formatTonnes(Number(value)) } },
      },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
    },
  });
}
