import { afterEach, beforeEach, describe, expect, test } from "vitest";
import page from "../index.html?raw";
import { setLanguage, textsOf } from "../src/i18n";
import { applyPageTexts } from "../src/page";
import { parseLocation } from "../src/router";

// The parts of index.html that have a text that is not drawn by anything else.
function mount() {
  document.documentElement.lang = "en";
  document.head.innerHTML = `<meta name="description" content="">`;
  document.body.innerHTML = `
    <div id="map" role="img" aria-label=""></div>
    <nav id="controls" aria-label=""></nav>
    <nav id="languages" aria-label=""></nav>
    <aside id="panel" aria-label="" hidden></aside>
    <p id="emissions-credit"></p>
    <p id="air-credit"></p>
    <a id="login-link" href="/user"></a>
    <button id="recentre" type="button"></button>`;
}

const label = (id: string) => document.getElementById(id)?.getAttribute("aria-label");
const text = (id: string) => document.getElementById(id)?.textContent;
// The text that a search engine shows under the name of the page.
const description = () => document.querySelector('meta[name="description"]')?.getAttribute("content");

beforeEach(mount);
afterEach(() => setLanguage("en"));

describe("the texts of the page that nothing else draws", () => {
  test("the labels, the credit of the emissions and the language of the page", () => {
    applyPageTexts("emissions", null, null);

    expect(document.documentElement.lang).toBe("en");
    expect(label("controls")).toBe("Choose the map");
    expect(label("languages")).toBe("Language");
    expect(label("panel")).toBe("Details of the unit");
    expect(label("map")).toBe("3D map of the declared industrial emissions of the Basque Country");
    expect(text("emissions-credit")).toBe("Emissions: E-PRTR register, Open Data Euskadi, CC BY 4.0.");
    expect(description()).toBe(
      "3D map of the air quality and of the declared industrial emissions of the Basque Country, municipality by municipality.",
    );
  });

  test("the label of the map says which map it is, in the language", () => {
    setLanguage("es");
    applyPageTexts("air", "x", null);
    expect(label("map")).toBe("Mapa 3D de la calidad del aire más reciente medida en las estaciones de Euskadi");

    setLanguage("eu");
    applyPageTexts("emissions", null, null);
    expect(label("map")).toBe("Euskadiko isuri industrial aitortuen 3D mapa");
  });
});

describe("the credits of what the map shows", () => {
  test("the emissions: their credit is shown, and the one of the air quality is empty", () => {
    applyPageTexts("emissions", "Credit of the stations", null);

    expect((document.getElementById("emissions-credit") as HTMLElement).hidden).toBe(false);
    expect(text("air-credit")).toBe("");
  });

  test("the credit of the emissions says the last update of the edition, as the legal notice of Open Data Euskadi asks", () => {
    applyPageTexts("emissions", null, null, "2026-09-28");
    expect(text("emissions-credit")).toBe("Emissions: E-PRTR register, Open Data Euskadi, CC BY 4.0. Last updated: 28 Sep 2026.");

    setLanguage("es");
    applyPageTexts("emissions", null, null, "2026-09-28");
    expect(text("emissions-credit")).toBe(
      "Emisiones: registro E-PRTR, Open Data Euskadi, CC BY 4.0. Última actualización: 28 sep 2026.",
    );
  });

  test("the air quality: the credit of the emissions is hidden and the one of the stations is said, in the language", () => {
    applyPageTexts("air", "Open Data Euskadi, CC BY 4.0", null);
    expect((document.getElementById("emissions-credit") as HTMLElement).hidden).toBe(true);
    expect(text("air-credit")).toBe("Air quality: Open Data Euskadi, CC BY 4.0");

    setLanguage("es");
    applyPageTexts("air", "Open Data Euskadi, CC BY 4.0", null);
    expect(text("air-credit")).toBe("Calidad del aire: Open Data Euskadi, CC BY 4.0");

    setLanguage("eu");
    applyPageTexts("air", "Open Data Euskadi, CC BY 4.0", null);
    expect(text("air-credit")).toBe("Aire kalitatea: Open Data Euskadi, CC BY 4.0");
  });

  test("the air quality without its stations yet (loading, or an error) says no credit", () => {
    applyPageTexts("air", null, null);

    expect(text("air-credit")).toBe("");
  });

  test("the text of the credit is text, never HTML", () => {
    applyPageTexts("air", '<img src=x onerror="window.__page = 1">', null);

    expect(document.getElementById("air-credit")?.querySelector("img")).toBeNull();
    expect((window as unknown as { __page?: number }).__page).toBeUndefined();
  });
});

describe("the way in to the accounts", () => {
  test("is named in the language of the page", () => {
    applyPageTexts("emissions", null, null);
    expect(text("login-link")).toBe("Log in");

    setLanguage("es");
    applyPageTexts("emissions", null, null);
    expect(text("login-link")).toBe("Iniciar sesión");
  });

  test("says the name of who is logged in, and still goes to /user (their account)", () => {
    applyPageTexts("emissions", null, "user1");

    expect(text("login-link")).toBe("user1");
    expect(document.getElementById("login-link")?.getAttribute("href")).toBe("/user?lang=en");
  });

  test("takes the language of the map to the login page", () => {
    setLanguage("eu");
    applyPageTexts("emissions", null, null);
    expect(document.getElementById("login-link")?.getAttribute("href")).toBe("/user?lang=eu");
  });
});

describe("the language of the page", () => {
  test("is Basque unless one is chosen: the page that is served is in Basque, and an address without ?lang= chooses none", () => {
    expect(page).toContain('<html lang="eu">');
    expect(page).toContain(`content="${textsOf("eu").pageDescription}"`);
    expect(parseLocation("/", "").selection.lang).toBeUndefined();
    expect(parseLocation("/", "?lang=es").selection.lang).toBe("es");
  });
});

describe("the button that puts the whole country in view again", () => {
  test("says what it does in the language of the page", () => {
    applyPageTexts("emissions", null, null);
    expect(text("recentre")).toBe("Centre the map");
    // On a very narrow phone the button is only a sign: its words are also its title.
    expect(document.getElementById("recentre")?.title).toBe("Centre the map");

    setLanguage("es");
    applyPageTexts("emissions", null, null);
    expect(text("recentre")).toBe("Centrar el mapa");

    setLanguage("eu");
    applyPageTexts("emissions", null, null);
    expect(text("recentre")).toBe("Mapa erdiratu");
  });
});
