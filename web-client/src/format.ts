// What the page says with numbers and names, in the language in use (src/i18n). The numbers have
// three significant figures: the declared amounts go from thousands of tonnes to a few grams.
import { texts } from "./i18n";
import type { Selection } from "./router";
import type { StationReading } from "./types";

/** A number with three significant figures, written as the language writes it. The digits come from
 * `Intl` in English (every browser has it) and the separators from the dictionary: asking the browser
 * for Basque gives "0.6" and "M11" in some of them. */
function number(value: number): string {
  const words = texts();
  const plain = value.toLocaleString("en-US", { maximumSignificantDigits: 3, useGrouping: false });
  const [whole, fraction] = plain.split(".");
  const grouped =
    whole.replace("-", "").length >= words.groupFrom
      ? whole.replace(/\B(?=(\d{3})+(?!\d))/g, words.groupSeparator)
      : whole;
  return fraction === undefined ? grouped : `${grouped}${words.decimalSeparator}${fraction}`;
}

export const formatTonnes = (value: number | null) => (value === null ? texts().noData : `${number(value)} t`);

export const formatDensity = (value: number | null) => (value === null ? texts().noData : `${number(value)} t/km²`);

export const formatRatio = (value: number | null) =>
  value === null ? texts().noData : texts().ratioOfGuideline(number(value));

export const formatArea = (value: number) => `${number(value)} km²`;

/** A name in the middle of a sentence: "nitrogen dioxide", but the name of a formula ("PM2.5
 * particles", "H2S") is left as it is. */
function lowerFirst(name: string): string {
  const second = name.charAt(1);
  return second !== "" && second === second.toLowerCase() && second !== second.toUpperCase()
    ? name.charAt(0).toLowerCase() + name.slice(1)
    : name;
}

/** What the map shows. The API has no field for it: the label is written here. The name of a
 * pollutant comes from the dictionary of the language, else from `known` (the names that the API
 * gave, GET /facilities/pollutants), else the code is said. */
export function mapCaption(selection: Selection, known?: ReadonlyMap<string, string>): string {
  if (selection.view === "emissions") {
    const name = lowerFirst(pollutantName(selection.pollutant, known?.get(selection.pollutant)));
    return texts().captionEmissions(name, selection.year);
  }
  // A code that has no name ("H2S") is left as it is.
  const name = pollutantName(selection.pollutant);
  return texts().captionAir(name === selection.pollutant ? name : lowerFirst(name));
}

// --- the stations of a unit --------------------------------------------------------------------

/** A value with the unit that the station gave (the network writes it "µg/m3"). */
export const formatMeasure = (value: number, unit: string) => `${number(value)} ${unit.replace("/m3", "/m³")}`;

/** The time of a value, in UTC because that is what the API says and the station's own time zone is
 * not known here, whatever the time zone of the machine is. The months and the order of the pieces
 * come from the dictionary: nothing is asked of the browser for a language. A time that is not one
 * throws, as it always did: the section of the panel that shows it says that it is not available. */
export function formatHour(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) throw new RangeError("Invalid time value");
  const two = (value: number) => String(value).padStart(2, "0");
  const time = `${two(date.getUTCHours())}:${two(date.getUTCMinutes())}`;
  return texts().hour(String(date.getUTCDate()), texts().months[date.getUTCMonth()], time);
}

/** A day of the API ("2026-09-28"), read by its numbers: as a Date it would be midnight in UTC, and
 * the day before in a time zone behind UTC. */
export function formatDay(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return texts().day(String(day), texts().months[month - 1], String(year));
}

/** The pollutants that the map of the air quality offers: the ones that have a WHO guideline. */
export const AIR_POLLUTANT_CODES = ["NO2", "PM25", "PM10", "O3", "SO2", "CO"];

// An own property only: a code like "toString" has no name, it is not a function of the table.
const named = (table: Record<string, string>, code: string): string | undefined =>
  Object.hasOwn(table, code) ? table[code] : undefined;

/** The name of a pollutant in the language of the page: the one of its dictionary, else `fallback`
 * (the name that the API gave, if any), else the code. */
export const pollutantName = (code: string, fallback?: string) => named(texts().pollutants, code) ?? fallback ?? code;

/** The comparison with the WHO guideline of a reading. A mean of a day with fewer than 24 values is
 * said to be partial: the API already refuses a ratio below 18. */
export function formatReadingRatio(reading: StationReading) {
  if (reading.who_period === null) return texts().noGuideline;
  if (reading.who_ratio === null) return texts().notEnoughData;
  const partial = reading.who_period === "24h" && reading.who_samples !== null && reading.who_samples < 24;
  const ratio = formatRatio(reading.who_ratio);
  return partial ? `${ratio} (${texts().partialDay(reading.who_samples as number)})` : ratio;
}
