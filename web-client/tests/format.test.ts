import { afterEach, describe, expect, test } from "vitest";
import { setLanguage } from "../src/i18n";
import {
  AIR_POLLUTANT_CODES,
  formatArea,
  formatDay,
  formatDensity,
  formatHour,
  formatMeasure,
  formatRatio,
  formatReadingRatio,
  formatTonnes,
  mapCaption,
  pollutantName,
} from "../src/format";
import type { StationReading } from "../src/types";

const reading = (overrides: Partial<StationReading> = {}): StationReading => ({
  pollutant: "NO2",
  ts: "2026-11-11T14:00:00.000Z",
  value: 19,
  unit: "µg/m3",
  who_period: "24h",
  who_guideline_ugm3: 25,
  who_samples: 24,
  who_ratio: 0.6,
  ...overrides,
});

describe("the numbers of the panel", () => {
  test("no data is said in words, and is not shown as a zero", () => {
    expect(formatTonnes(null)).toBe("No data");
    expect(formatDensity(null)).toBe("No data");
    expect(formatRatio(null)).toBe("No data");
  });

  test("a declared zero is a zero", () => {
    expect(formatTonnes(0)).toBe("0 t");
  });

  test.each([
    [250, "250 t"],
    [1234.5678, "1,230 t"],
    [0.000244, "0.000244 t"],
    [7909.1, "7,910 t"],
  ])("tonnes %s", (value, text) => {
    expect(formatTonnes(value)).toBe(text);
  });

  test("the density is in tonnes per square kilometre", () => {
    expect(formatDensity(0.5)).toBe("0.5 t/km²");
  });

  test("the ratio with the WHO guideline says how many times the guideline it is", () => {
    expect(formatRatio(2.5)).toBe("2.5× the WHO guideline");
  });
});

describe("the caption of the map", () => {
  test("says what is shown, with the label that the API does not give", () => {
    expect(mapCaption({ view: "emissions", pollutant: "NOX", year: 2023 })).toBe("Declared industrial emissions of oxides of nitrogen (NOx) in 2023");
  });

  test("the map of the emissions says the name of its pollutant once the API has given it, in the language of the page", () => {
    const known = new Map([["SOX", "Oxides of sulphur (SOx)"]]);
    expect(mapCaption({ view: "emissions", pollutant: "SOX", year: 2021 }, known)).toBe(
      "Declared industrial emissions of oxides of sulphur (SOx) in 2021",
    );

    setLanguage("es");
    expect(mapCaption({ view: "emissions", pollutant: "SOX", year: 2021 }, known)).toBe(
      "Emisiones industriales declaradas de óxidos de azufre (SOx) en 2021",
    );
  });

  test("keeps a name that starts with the letters of a formula as it is, and lowers the others", () => {
    setLanguage("eu");

    expect(mapCaption({ view: "air", pollutant: "NO2", year: 2023 })).toBe(
      "Azken aire kalitatea: nitrogeno dioxidoa, OMEren gidalerroarekin alderatuta",
    );
    expect(mapCaption({ view: "air", pollutant: "PM25", year: 2023 })).toBe(
      "Azken aire kalitatea: PM2,5 partikulak, OMEren gidalerroarekin alderatuta",
    );
  });

  test("in Spanish and Basque the name is in the dictionary: it is said before the API answers", () => {
    setLanguage("es");
    expect(mapCaption({ view: "emissions", pollutant: "NOX", year: 2023 })).toBe(
      "Emisiones industriales declaradas de óxidos de nitrógeno (NOx) en 2023",
    );
  });
});

describe("the two maps", () => {
  test("the caption of the air quality says that it is the latest value, of which pollutant, and against what", () => {
    expect(mapCaption({ view: "air", pollutant: "NO2", year: 2023 })).toBe(
      "Latest air quality: nitrogen dioxide, against the WHO guideline",
    );
    expect(mapCaption({ view: "air", pollutant: "PM25", year: 2023 })).toBe(
      "Latest air quality: particulate matter PM2.5, against the WHO guideline",
    );
  });

  test("a pollutant without a name here is said by its code, and the year of the emissions is not in this caption", () => {
    expect(mapCaption({ view: "air", pollutant: "XYZ", year: 1999 })).toBe(
      "Latest air quality: XYZ, against the WHO guideline",
    );
  });

  test("the pollutants that the selector offers are the ones that have a guideline, in an order that is read", () => {
    expect(AIR_POLLUTANT_CODES).toEqual(["NO2", "PM25", "PM10", "O3", "SO2", "CO"]);
    for (const code of AIR_POLLUTANT_CODES) expect(pollutantName(code)).not.toBe(code);
  });
});

describe("the readings of the stations", () => {
  test.each([
    [19, "µg/m3", "19 µg/m³"],
    [0.2, "µg/m3", "0.2 µg/m³"],
    [0, "µg/m3", "0 µg/m³"],
    [1.234, "mg/m3", "1.23 mg/m³"],
    [7, "ng/m3", "7 ng/m³"],
  ])("a value of %s in %s is written %s, in the unit that the station gave", (value, unit, text) => {
    expect(formatMeasure(value, unit)).toBe(text);
  });

  test("an unknown unit is shown as it came", () => {
    expect(formatMeasure(5, "ppm")).toBe("5 ppm");
  });

  test("the hour is in UTC, which is what the API says, and says so, whatever the time zone of the machine", () => {
    const before = process.env.TZ;
    process.env.TZ = "Pacific/Auckland"; // 13 hours ahead: the day, and at the end of the year the month, would change
    try {
      expect(formatHour("2026-11-11T14:00:00.000Z")).toBe("11 Nov, 14:00 UTC");
      expect(formatHour("2026-01-05T00:30:00.000Z")).toBe("5 Jan, 00:30 UTC");
      expect(formatHour("2026-12-31T23:30:00.000Z")).toBe("31 Dec, 23:30 UTC");
    } finally {
      if (before === undefined) delete process.env.TZ;
      else process.env.TZ = before;
    }
  });

  test("the pollutants of the WHO have a name, and one that is not known is shown by its code", () => {
    expect(pollutantName("NO2")).toBe("Nitrogen dioxide");
    expect(pollutantName("PM25")).toBe("Particulate matter PM2.5"); // the code that the network uses
    expect(pollutantName("O3")).toBe("Ozone");
    expect(pollutantName("XYZ")).toBe("XYZ");
  });

  // Every code of services/ingestion-worker/.../measurements/data/api_names.csv.
  test.each(["en", "es", "eu"] as const)("in %s every pollutant that the stations measure has a name", (lang) => {
    setLanguage(lang);
    const codes = ["BENZENE", "CO", "ETHYLBENZENE", "M_P_XYLENE", "NH3", "NO", "NO2", "NOX", "O3", "O_XYLENE", "PM10", "PM25", "H2S", "SO2", "TOLUENE"];
    for (const code of codes) expect(pollutantName(code), `${lang} ${code}`).not.toBe(code);
    setLanguage("en");
  });

  test("a pollutant that has no name here takes the one that the API gave, and ours come first", () => {
    expect(pollutantName("XYZ", "A new pollutant")).toBe("A new pollutant");
    expect(pollutantName("NO2", "Something else")).toBe("Nitrogen dioxide");
  });

  test("with a guideline and a complete day, the ratio is said as it is", () => {
    expect(formatReadingRatio(reading())).toBe("0.6× the WHO guideline");
  });

  test("a day with fewer than 24 values is said to be partial, with how many there are", () => {
    expect(formatReadingRatio(reading({ who_samples: 19 }))).toBe("0.6× the WHO guideline (19 of 24 hours)");
  });

  test("the running mean of 8 hours of ozone has no partial note: it has no count", () => {
    expect(formatReadingRatio(reading({ who_period: "8h", who_samples: null }))).toBe("0.6× the WHO guideline");
  });

  test("a guideline without a ratio says there is not enough data, and no guideline says that", () => {
    expect(formatReadingRatio(reading({ who_ratio: null, who_samples: 12 }))).toBe("Not enough data");
    expect(
      formatReadingRatio(reading({ who_period: null, who_guideline_ugm3: null, who_samples: null, who_ratio: null })),
    ).toBe("No WHO guideline");
  });
});

// --- the other languages ------------------------------------------------------------------------

afterEach(() => setLanguage("en"));

describe("the numbers, written by the dictionary and not by the browser", () => {
  test("English: a point for the decimals, a comma from four digits", () => {
    expect(formatTonnes(1234.5678)).toBe("1,230 t");
    expect(formatTonnes(243000)).toBe("243,000 t");
    expect(formatTonnes(0.000244)).toBe("0.000244 t");
    expect(formatArea(40.594)).toBe("40.6 km²");
  });

  test("Spanish: a comma for the decimals, a point from five digits (four are left whole)", () => {
    setLanguage("es");

    expect(formatTonnes(1234.5678)).toBe("1230 t");
    expect(formatTonnes(12345)).toBe("12.300 t");
    expect(formatTonnes(243000)).toBe("243.000 t");
    expect(formatTonnes(0.000244)).toBe("0,000244 t");
    expect(formatArea(40.594)).toBe("40,6 km²");
  });

  test("Basque: a comma for the decimals, a point from four digits", () => {
    setLanguage("eu");

    expect(formatTonnes(1234.5678)).toBe("1.230 t");
    expect(formatTonnes(243000)).toBe("243.000 t");
    expect(formatTonnes(0.000244)).toBe("0,000244 t");
    expect(formatArea(40.594)).toBe("40,6 km²");
  });

  test("a number that is zero, and one that is big, are written whole", () => {
    expect(formatTonnes(0)).toBe("0 t");
    setLanguage("eu");
    expect(formatTonnes(0)).toBe("0 t");
    expect(formatTonnes(1234567)).toBe("1.230.000 t");
  });
});

describe("the day of an update, written by the dictionary and not by the browser", () => {
  test("English, Spanish and Basque, the same day whatever the time zone of the machine", () => {
    const before = process.env.TZ;
    process.env.TZ = "America/Los_Angeles"; // behind UTC: midnight in UTC is the day before here
    try {
      expect(formatDay("2026-09-28")).toBe("28 Sep 2026");
      setLanguage("es");
      expect(formatDay("2026-09-02")).toBe("2 sep 2026");
      setLanguage("eu");
      expect(formatDay("2026-09-28")).toBe("2026 ira. 28");
    } finally {
      if (before === undefined) delete process.env.TZ;
      else process.env.TZ = before;
    }
  });
});

describe("the hour, written by the dictionary and not by the browser", () => {
  test("English, Spanish and Basque, with the month of each", () => {
    expect(formatHour("2026-11-11T14:00:00.000Z")).toBe("11 Nov, 14:00 UTC");
    setLanguage("es");
    expect(formatHour("2026-11-11T14:00:00.000Z")).toBe("11 nov, 14:00 UTC");
    setLanguage("eu");
    expect(formatHour("2026-11-11T14:00:00.000Z")).toBe("aza. 11, 14:00 UTC");
  });
});

describe("the names of the pollutants follow the language", () => {
  test("one name per pollutant in each language, the same in every part of the page", () => {
    // English uses the official names of the E-PRTR register, the ones that the API gives.
    expect(pollutantName("NOX")).toBe("Oxides of nitrogen (NOx)");

    setLanguage("es");
    expect(pollutantName("NO2")).toBe("Dióxido de nitrógeno");
    expect(pollutantName("NOX", "Oxides of nitrogen (NOx)")).toBe("Óxidos de nitrógeno (NOx)");
    expect(pollutantName("ZZ")).toBe("ZZ");

    setLanguage("eu");
    expect(pollutantName("NO2")).toBe("Nitrogeno dioxidoa");
    expect(pollutantName("PM25")).toBe("PM2,5 partikulak");
  });

  test("changing the language changes what is written the next time, with nothing to rebuild", () => {
    expect(formatRatio(1)).toBe("1× the WHO guideline");
    setLanguage("es");
    expect(formatRatio(1)).toBe("1× el valor guía de la OMS");
    setLanguage("eu");
    expect(formatRatio(1)).toBe("OMEren gidalerroaren 1×");
  });
});
