// The texts of the page. Every language is one dictionary with this shape, so a text that is missing
// in a language is an error of the compiler, and not a hole that someone finds in the browser.

export type Language = "eu" | "es" | "en";

export interface Texts {
  // How the numbers and the dates are written. The dictionary says it and the browser is not asked:
  // the data of a language can be missing from a browser (the Chromium of a Linux distribution writes
  // November as "M11" and a decimal as "0.6" in Basque), and the page would then be half in Basque.
  decimalSeparator: string;
  groupSeparator: string;
  /** The number of digits of the whole part from which the thousands are grouped. */
  groupFrom: number;
  /** The twelve months, short, from January. */
  months: readonly string[];
  /** The name of the language, in that language (it is the title of its link in the selector). */
  languageName: string;

  // The page.
  mapChoiceLabel: string;
  languageChoiceLabel: string;
  /** The link of the header to the login (/user): anyone can log in or sign up there. */
  loginLink: string;
  panelLabel: string;
  emissionsCredit: string;
  airCredit: (attribution: string) => string;
  loadingMap: string;
  pageDescription: string;
  pageNotFound: string;

  // What is said when a call fails.
  serviceUnreachable: string;
  serviceUnavailable: string;
  notFound: string;
  noDataForSelection: string;

  // The two maps and their controls.
  viewEmissions: string;
  viewAir: string;
  airPollutantLabel: string;
  yearLabel: string;
  emissionPollutantLabel: string;
  mapLabelEmissions: string;
  mapLabelAir: string;
  captionEmissions: (pollutant: string, year: number) => string;
  captionAir: (pollutant: string) => string;

  // The numbers.
  noData: string;
  ratioOfGuideline: (value: string) => string;
  noGuideline: string;
  notEnoughData: string;
  partialDay: (hours: number) => string;
  /** A day, the name of the month, and the time ("11 Nov, 14:00 UTC"). */
  hour: (day: string, month: string, time: string) => string;
  /** A day (of an update), with the month already written: 28 Sep 2026. */
  day: (day: string, month: string, year: string) => string;
  /** The date of the last update of the data, which the legal notice of Open Data Euskadi asks
   * to mention with them. */
  updatedOn: (day: string) => string;
  /** The button that puts the whole country in view again. */
  recentre: string;

  // The panel of a unit.
  closePanel: string;
  loading: string;
  somethingWrong: string;
  kinds: { municipality: string; district: string; territory: string };
  emissionsCaption: (year: number) => string;
  noEmissions: (year: number) => string;
  columns: { pollutant: string; declared: string; perKm2: string; guideline: string; latest: string };
  airQuality: string;
  airUnavailable: string;
  meteoStation: string;
  noRecentReadings: string;
  latestValue: (hour: string) => string;
  noMeasurement: { no_station: string; no_data: string; level_not_supported: string; other: string };

  // The legend.
  legendUnitsLabel: string;
  legendStationsLabel: string;
  legendDensity: string;
  legendRatioTitle: string;
  legendGuideline: string;
  legendTwiceOrMore: string;
  legendNote: string;
  legendNoStationOrRatio: string;

  // The names of the pollutants in each language. English names only some, with the names of the API;
  // a code that is missing takes the name that the API gave, else its code.
  pollutants: Record<string, string>;
  // The trend of the inventory (GET /inventory).
  trendLink: string;
  trendTableCaption: (year: number) => string;
  trendTitle: (pollutant: string, from: number, to: number) => string;
  trendSummary: (first: string, from: number, last: string, to: number) => string;
  inventoryPollutantLabel: string;
  sectorsLabel: string;
  methaneTotalOnly: string;
  noInventory: string;
  nfrParticlesNote: string;

  // The series of a pollutant at a station, in its block of the panel (series.ts).
  seriesButton: string;
  seriesPollutantLabel: string;
  seriesPeriodLabel: string;
  seriesPeriods: Record<"day" | "week" | "month", string>;
  seriesGuideline: (period: "24h" | "8h", value: string) => string;
  seriesNoGuideline: string;
  seriesHourlyNote: string;
  seriesDailyNote: string;
  seriesEightHourDaily: string;
  seriesWhoLabel: string;
  seriesEmpty: string;
  seriesValue: string;
  seriesTime: string;
  seriesTableCaption: (pollutant: string) => string;
  // The questions to a language model (insight-service), in the box of a corner of the map (ask.ts).
  /** The line that opens the box of the questions, in its corner of the map. */
  askTitle: string;
  askChooseUnit: string;
  /** After a question about a unit while none is open, in brackets. */
  askNeedsUnit: string;
  askHeading: (name: string) => string;
  askChoiceLabel: string;
  askButton: string;
  askWriting: string;
  askNotAvailable: string;
  askTooMany: string;
  askLogIn: string;
  askLogInLink: string;
  askSignUpLink: string;
  askLoadingModels: string;
  askNeedKey: string;
  askKeyRefused: string;
  providerLabel: string;
  modelLabel: string;
  keyLabel: string;
  /** Under the field of the key: where it is kept (only the tab) and for how long. */
  keyNote: string;
  /** Under every text that a model wrote: it can be wrong, the figures are the data. */
  generatedNote: string;
  questionSummary: string;
  questionMeaning: string;
  questionWhoRatio: string;
  questionDensity: string;
  questionPollutant: (name: string) => string;
  /** The names of the sectors, by classification and code ("SNAP-07", "NFR-1"); a sector that is not
   * here keeps the name of the source (in Spanish). */
  sectors: Record<string, string>;
}
