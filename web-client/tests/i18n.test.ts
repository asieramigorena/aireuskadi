import { afterEach, describe, expect, test } from "vitest";
import { LANGUAGES, isLanguage, language, setLanguage, texts, textsOf } from "../src/i18n";

// The pollutants of the emissions, as the API lists them (GET /pollutants).
const EMISSION_CODES = [
  "ANTIMONY", "ARSENIC", "BENZENE", "CADMIUM", "CH4", "CHROMIUM", "CO", "CO2", "COBALT", "COPPER", "DCM",
  "DIOXINS", "ETHYLBENZENE", "H2S", "HCB", "HCL", "HCN", "HF", "HFC", "LEAD", "MANGANESE", "MERCURY",
  "M_P_XYLENE", "N2O", "NH3", "NICKEL", "NMVOC", "NO", "NO2", "NOX", "O3", "O_XYLENE", "PAH", "PCB", "PCE",
  "PECB", "PFC", "PM10", "PM25", "SO2", "SOX", "TCE", "THALLIUM", "TOC", "TOLUENE", "TSP", "VANADIUM", "VCM",
  "ZINC",
];

afterEach(() => setLanguage("en"));

describe("the languages", () => {
  test.each([["eu", true], ["es", true], ["en", true], ["fr", false], ["EU", false], ["", false], ["eu-ES", false]])(
    "%s is a language of the page: %s",
    (code, expected) => {
      expect(isLanguage(code)).toBe(expected);
    },
  );
});

describe("the language in use", () => {
  test("changes with setLanguage, and the texts follow it", () => {
    setLanguage("eu");
    expect(language()).toBe("eu");
    expect(texts()).toBe(textsOf("eu"));
    expect(texts().viewAir).toBe("Aire kalitatea");

    setLanguage("es");
    expect(texts().viewAir).toBe("Calidad del aire");
  });
});

/** Every text of a dictionary that is a string, with the path to it: the functions and the tables of names are left. */
function strings(value: unknown, path = ""): [string, string][] {
  // The tables of the names of the pollutants and of the sectors are checked on their own: English
  // names only some pollutants (the API gives the rest), and Spanish keeps the names of the sectors
  // of the source.
  if (path === "pollutants" || path === "sectors") return [];
  if (typeof value === "string") return [[path, value]];
  if (value && typeof value === "object") {
    return Object.entries(value).flatMap(([key, inner]) => strings(inner, path ? `${path}.${key}` : key));
  }
  return [];
}

describe.each(LANGUAGES)("the texts in %s", (code) => {
  const dictionary = textsOf(code);

  test("the texts with a hole put what they are given in it, and leave nothing undefined", () => {
    const made = [
      dictionary.airCredit("ATTR"),
      dictionary.captionEmissions("POLL", 2023),
      dictionary.captionAir("POLL"),
      dictionary.ratioOfGuideline("0.6"),
      dictionary.partialDay(19),
      dictionary.hour("11", "MON", "14:00"),
      dictionary.emissionsCaption(2023),
      dictionary.noEmissions(2023),
      dictionary.latestValue("HOUR"),
      dictionary.updatedOn("DAY"),
    ];
    for (const text of made) {
      expect(typeof text).toBe("string");
      expect(text).not.toMatch(/undefined|NaN|\[object|\$\{/);
    }
    expect(made[0]).toContain("ATTR");
    expect(made[1]).toContain("POLL");
    expect(made[1]).toContain("2023");
    expect(made[2]).toContain("POLL");
    expect(made[3]).toContain("0.6");
    expect(made[4]).toContain("19");
    expect(made[5]).toMatch(/11.*MON.*14:00.*UTC|MON.*11.*14:00.*UTC/);
    expect(made[6]).toContain("2023");
    expect(made[7]).toContain("2023");
    expect(made[8]).toContain("HOUR");
    expect(made[9]).toContain("DAY");
  });

  test("say how the numbers are written, without asking the browser: its data for a language can be missing", () => {
    expect(dictionary.decimalSeparator).toMatch(/^[.,]$/);
    expect(dictionary.groupSeparator).toMatch(/^[.,\u00a0 ]$/);
    expect(dictionary.groupSeparator).not.toBe(dictionary.decimalSeparator);
    expect(dictionary.groupFrom).toBeGreaterThanOrEqual(4);
  });
});

describe("what is translated is not left in English", () => {
  const english = new Map(strings(textsOf("en")));

  test.each(["eu", "es"] as const)("every text of %s is different from the English one", (code) => {
    for (const [path, text] of strings(textsOf(code))) {
      // The separators are signs, not words: the same sign is right in two languages.
      if (path === "decimalSeparator" || path === "groupSeparator") continue;
      expect(english.has(path), `${path} is missing in English`).toBe(true);
      expect(text, path).not.toBe(english.get(path));
    }
  });
});

describe("the names of the sectors of the inventory", () => {
  test("Basque names every sector that English names, and Spanish keeps the ones of the source", () => {
    expect(Object.keys(textsOf("eu").sectors).sort()).toEqual(Object.keys(textsOf("en").sectors).sort());
    expect(Object.keys(textsOf("es").sectors)).toEqual(["TOTAL-TOTAL"]);
  });
});

describe("the names of the pollutants", () => {
  test.each(["eu", "es"] as const)("%s names all the pollutants of the emissions, and only them", (code) => {
    expect(Object.keys(textsOf(code).pollutants).sort()).toEqual([...EMISSION_CODES].sort());
  });
});
