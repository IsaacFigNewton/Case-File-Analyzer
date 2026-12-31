// Chart colors come from the same CSS custom properties as the page (styles.css),
// so charts and page always agree in light and dark mode.

import { createContext, useContext } from "react";

/** Light-mode values, used when the stylesheet isn't loaded (tests) or a property is blank. */
export const FALLBACK_THEME = {
  surface: "#ffffff",
  text: "#191919",
  muted: "#666666",
  grid: "#e7e7e7",
  baseline: "#c2c2c2",
  series: ["#257de0", "#f47230", "#00b894", "#f2a600"],
  other: "#9c9c9c",
  font: "system-ui, sans-serif",
};

export function readTheme(root = document.documentElement) {
  const style = getComputedStyle(root);
  const v = (name, fallback) => style.getPropertyValue(name).trim() || fallback;
  const f = FALLBACK_THEME;
  return {
    surface: v("--surface-1", f.surface),
    text: v("--text-primary", f.text),
    muted: v("--text-secondary", f.muted),
    grid: v("--gridline", f.grid),
    baseline: v("--baseline", f.baseline),
    series: [1, 2, 3, 4].map((n) => v(`--series-${n}`, f.series[n - 1])),
    other: v("--series-other", f.other),
    font: v("--font", f.font),
  };
}

export const ThemeContext = createContext(FALLBACK_THEME);

export function useChartTheme() {
  return useContext(ThemeContext);
}
