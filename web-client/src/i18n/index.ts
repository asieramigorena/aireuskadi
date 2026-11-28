// The language of the page: which ones there are, and the texts of the one that is in use (main.ts
// chooses it: Basque, unless the person chose another one). The functions of the page that write a
// text ask for it here when they write it, so that drawing the page again in another language is all
// that changing it takes.
import { en } from "./en";
import { es } from "./es";
import { eu } from "./eu";
import type { Language, Texts } from "./types";

export type { Language, Texts } from "./types";

/** In the order that the selector shows them. */
export const LANGUAGES: readonly Language[] = ["eu", "es", "en"];

const DICTIONARIES: Record<Language, Texts> = { eu, es, en };

export const isLanguage = (value: string): value is Language => (LANGUAGES as readonly string[]).includes(value);

// English until the page chooses: the tests of everything that writes a text read English.
let current: Language = "en";

export const language = (): Language => current;
export const setLanguage = (next: Language): void => {
  current = next;
};

/** The dictionary of a language, which is not the one in use. */
export const textsOf = (code: Language): Texts => DICTIONARIES[code];

/** The texts of the language in use. */
export const texts = (): Texts => DICTIONARIES[current];
