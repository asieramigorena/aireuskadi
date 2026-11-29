// Small helpers to build the parts of the page: an element with its text, a label with its field,
// the options of a selector, a link that the page follows itself, and the focus of the keyboard
// that is kept when a part is drawn again. Everything that comes in is written as text, never as
// HTML.

/** A new element with its text and its class, when they are given. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, className?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

/** A label with its text and the field inside. */
export function labelled(text: string, field: HTMLElement): HTMLLabelElement {
  const label = el("label");
  label.append(text, field);
  return label;
}

/** Fills a selector with its options, as [value, text], and selects `chosen`. A value that is not
 * in the list is added at the end, so that the selector never says something else than the page. */
export function fillSelect(select: HTMLSelectElement, options: [string, string][], chosen: string): void {
  const all: [string, string][] = options.some(([value]) => value === chosen) ? options : [...options, [chosen, chosen]];
  for (const [value, text] of all) {
    const option = el("option", text);
    option.value = value;
    select.append(option);
  }
  select.value = chosen;
}

/** A link with an address (it can be shared, opened in another tab, and Back works). A plain click
 * is taken by the page, which goes there itself; a click with a key or another button is the
 * browser's (another tab, another window). */
export function appLink(text: string, href: string, navigate: (url: string) => void): HTMLAnchorElement {
  const link = el("a", text);
  link.setAttribute("href", href);
  link.addEventListener("click", (event) => {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(href);
  });
  return link;
}

const controlsOf = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>("a, select")];

/** Which of the links and selectors of `root` has the focus of the keyboard: its place among them,
 * or -1 if none has it. */
export function focusedControl(root: HTMLElement): number {
  return controlsOf(root).indexOf(document.activeElement as HTMLElement);
}

/** Gives the focus back to the control in that place after `root` was drawn again: choosing with
 * the keyboard draws it again, and the focus would otherwise fall to the page. If there are fewer
 * controls now, it goes to the last one. */
export function restoreFocus(root: HTMLElement, place: number): void {
  if (place < 0) return;
  const controls = controlsOf(root);
  controls[Math.min(place, controls.length - 1)]?.focus();
}
