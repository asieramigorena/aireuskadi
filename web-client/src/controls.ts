// What the person uses to choose the map: a switch between the map of the emissions and the map of
// the air quality, and, in the second one, the pollutant. They are links with an address (so that a
// link can be shared, opened in another tab, and Back works), and the page takes the click.
import { appLink, el, fillSelect, focusedControl, restoreFocus } from "./dom";
import { AIR_POLLUTANT_CODES, pollutantName } from "./format";
import { LANGUAGES, language, texts, textsOf, type Language } from "./i18n";
import { DEFAULT_POLLUTANT, homeUrl, trendUrl, unitUrl, type Selection, type View } from "./router";
import type { PollutantName } from "./types";

/** What the map of the emissions can be drawn for: the years and the pollutants that the API says. */
export interface Choices {
  years: number[];
  pollutants: PollutantName[];
}

const NO_CHOICES: Choices = { years: [], pollutants: [] };

const VIEWS: View[] = ["emissions", "air"];

/** Writes the controls in `root`, in place of the ones that were there. `unit` is the code of the
 * unit whose panel is open, if any, and `station` the one that is shown in it: the controls keep
 * them, so that only the map changes (the emissions have no stations: the address drops it).
 * `choices` are the pollutants and the years with emissions (the API says them); without them there
 * is no selector of them. The names are the ones of the language in use. */
export function renderControls(
  root: HTMLElement,
  selection: Selection,
  unit: string | null,
  navigate: (url: string) => void,
  station: number | null = null,
  choices: Choices = NO_CHOICES,
): void {
  // The focus of the keyboard stays where it was (dom.ts). If the control that had it is gone (the
  // selector of the air, back to the emissions), it goes to the last one that is left.
  const focused = focusedControl(root);
  build(root, selection, unit, navigate, station, choices);
  restoreFocus(root, focused);
}

/** Writes the selector of the language in `root`: a link for each language, with its code as the text
 * and its name as the title. Each is an address that keeps the map, the unit and the station, and
 * says the language, so that a link that is shared keeps it. `current` is the one in use. */
export function renderLanguages(
  root: HTMLElement,
  current: Language,
  selection: Selection,
  unit: string | null,
  navigate: (url: string) => void,
  station: number | null = null,
): void {
  const focused = focusedControl(root);
  root.replaceChildren();
  for (const code of LANGUAGES) {
    const url = unit ? unitUrl(unit, { ...selection, lang: code }, station) : homeUrl({ ...selection, lang: code });
    const link = appLink(code.toUpperCase(), url, navigate);
    link.setAttribute("lang", code);
    link.setAttribute("title", textsOf(code).languageName);
    link.setAttribute("aria-label", textsOf(code).languageName);
    if (code === current) link.setAttribute("aria-current", "true");
    root.append(link);
  }
  restoreFocus(root, focused);
}

function build(
  root: HTMLElement,
  selection: Selection,
  unit: string | null,
  navigate: (url: string) => void,
  station: number | null,
  choices: Choices,
): void {
  const urlOf = (chosen: Selection) => (unit ? unitUrl(unit, chosen, station) : homeUrl(chosen));
  root.replaceChildren();

  for (const view of VIEWS) {
    // The map that is shown keeps its pollutant; the other one starts with its own.
    const target: Selection = view === selection.view ? selection : { ...selection, view, pollutant: DEFAULT_POLLUTANT[view] };
    const link = appLink(view === "emissions" ? texts().viewEmissions : texts().viewAir, urlOf(target), navigate);
    if (view === selection.view) link.setAttribute("aria-current", "true");
    root.append(link);
  }

  if (selection.view === "emissions") {
    if (choices.pollutants.length > 0) {
      root.append(pollutantChoice(selection, choices.pollutants, (pollutant) => navigate(urlOf({ ...selection, pollutant }))));
    }
    if (choices.years.length > 0) {
      root.append(yearChoice(selection, choices.years, (year) => navigate(urlOf({ ...selection, year }))));
    }
    // The trend of the inventory opens in the panel, over the map of the emissions.
    const trend = appLink(texts().trendLink, trendUrl(selection, "SNAP"), navigate);
    trend.className = "trend-link";
    root.append(trend);
    return;
  }
  const choice = el("select");
  choice.setAttribute("aria-label", texts().airPollutantLabel);
  // A pollutant that the address says and that is not in the list is added, with its name.
  const codes = AIR_POLLUTANT_CODES.includes(selection.pollutant) ? AIR_POLLUTANT_CODES : [...AIR_POLLUTANT_CODES, selection.pollutant];
  fillSelect(choice, codes.map((code) => [code, pollutantName(code)]), selection.pollutant);
  choice.addEventListener("change", () => navigate(urlOf({ ...selection, pollutant: choice.value })));
  root.append(choice);
}

/** The selector of the year of the emissions: the newest first. A year that the address says and
 * that is not in the list is added, so that the selector never says another year than the map. */
function yearChoice(selection: Selection, years: number[], choose: (year: number) => void): HTMLSelectElement {
  const choice = el("select");
  choice.setAttribute("aria-label", texts().yearLabel);
  const shown = years.includes(selection.year) ? years : [...years, selection.year];
  const newestFirst = [...shown].sort((a, b) => b - a);
  fillSelect(choice, newestFirst.map((year) => [String(year), String(year)]), String(selection.year));
  choice.addEventListener("change", () => choose(Number(choice.value)));
  return choice;
}

/** The selector of the pollutant of the emissions, by the name in the language of the page in its
 * alphabetical order. A pollutant that the address says and that is not in the list is added. */
function pollutantChoice(selection: Selection, pollutants: PollutantName[], choose: (code: string) => void): HTMLSelectElement {
  const choice = el("select", undefined, "emission-pollutant");
  choice.setAttribute("aria-label", texts().emissionPollutantLabel);
  const named: [string, string][] = pollutants.map((pollutant) => [pollutant.code, pollutantName(pollutant.code, pollutant.name)]);
  if (!named.some(([code]) => code === selection.pollutant)) named.push([selection.pollutant, selection.pollutant]);
  named.sort((a, b) => a[1].localeCompare(b[1], language()));
  fillSelect(choice, named, selection.pollutant);
  choice.addEventListener("change", () => choose(choice.value));
  return choice;
}
