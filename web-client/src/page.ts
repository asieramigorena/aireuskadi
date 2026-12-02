// The texts of index.html that nothing else draws: the labels of the parts of the page, the
// credits, the description that search engines show, and the language of the whole document. They
// are written again each time the language or the map changes. Text only: nothing here is HTML.
import { formatDay } from "./format";
import { language, texts } from "./i18n";
import type { View } from "./router";

// Every one of these ids is in index.html.
const byId = (id: string) => document.getElementById(id)!;

function label(id: string, text: string): void {
  byId(id).setAttribute("aria-label", text);
}

/** Writes them for the language in use and the map that is shown. `stationsAttribution` is the credit
 * that the stations come with, once they have arrived; `accountName` is the name of who is logged in
 * (from /user/me), or null; `emissionsUpdated` is the day of the last update of the edition of the
 * map ("2026-09-28"), once it is known. */
export function applyPageTexts(
  view: View,
  stationsAttribution: string | null,
  accountName: string | null,
  emissionsUpdated: string | null = null,
): void {
  const words = texts();
  document.documentElement.lang = language();
  document.querySelector('meta[name="description"]')!.setAttribute("content", words.pageDescription);
  label("controls", words.mapChoiceLabel);
  label("languages", words.languageChoiceLabel);
  label("panel", words.panelLabel);
  // What the map is, for whoever cannot see it.
  label("map", view === "emissions" ? words.mapLabelEmissions : words.mapLabelAir);
  byId("recentre").textContent = words.recentre;
  // Also shown when a finger or the pointer rests on it: on a very narrow phone it is only a sign.
  byId("recentre").title = words.recentre;

  // The way in to the accounts: a plain link to the login page (/user, with the sign-up), which the
  // auth service makes, in the language of the map. Someone logged in sees their name: the same
  // page is then their account, with the way out.
  const loginLink = byId("login-link");
  loginLink.textContent = accountName ?? words.loginLink;
  loginLink.setAttribute("href", `/user?lang=${language()}`);

  // The credit of what the map shows: the emissions, or the stations.
  const emissionsCredit = byId("emissions-credit");
  emissionsCredit.textContent = emissionsUpdated
    ? `${words.emissionsCredit} ${words.updatedOn(formatDay(emissionsUpdated))}`
    : words.emissionsCredit;
  emissionsCredit.hidden = view === "air";
  byId("air-credit").textContent = view === "air" && stationsAttribution ? words.airCredit(stationsAttribution) : "";
}
