// The map: a deck.gl view with its controls, and nothing under the data (no tiles, so nothing is
// asked of another site). What is drawn comes from layers.ts.
import { Deck, MapView, type Layer } from "@deck.gl/core";

import { fitView, keepInView, type Inset } from "./view";

export function createMap(parent: HTMLDivElement, onZoom: (zoom: number) => void) {
  // The size of the screen decides the first view: the whole country, tilted about 40°.
  const view = fitView(parent.clientWidth, parent.clientHeight);
  const deck = new Deck({
    parent,
    views: new MapView({ repeat: false }),
    initialViewState: view,
    controller: true,
    layers: [],
    // The centre never leaves the country (what is returned is the view that deck.gl keeps).
    onViewStateChange: ({ viewState }) => {
      onZoom(viewState.zoom);
      return keepInView(viewState);
    },
    getCursor: ({ isHovering, isDragging }) => (isDragging ? "grabbing" : isHovering ? "pointer" : "grab"),
  });
  return {
    initialZoom: view.zoom,
    setLayers: (layers: Layer[]) => deck.setProps({ layers }),
    // Back to the first view: the whole country, as when the page was opened.
    recentre: () => {
      const first = fitView(parent.clientWidth, parent.clientHeight);
      // deck.gl only moves to an initialViewState that differs from the one it had: without the null
      // a second press would give the same one again, and nothing would happen.
      deck.setProps({ initialViewState: null });
      // No sliding for whoever asked the phone for less movement (as the panel does).
      const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
      deck.setProps({ initialViewState: { ...first, transitionDuration: still ? 0 : 500 } });
      onZoom(first.zoom);
    },
    // The map is centred in the part of the screen that the panel leaves free.
    setInset: (padding: Inset) => deck.setProps({ views: new MapView({ repeat: false, padding }) }),
  };
}
