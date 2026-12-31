import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { PLOT_CONFIG } from "../charts/common.js";
import { useChartTheme } from "../theme/theme.js";

// Plotly is large (~4.6 MB), so it is its own chunk, loaded the first time a chart draws.
let plotlyPromise = null;
function loadPlotly() {
  plotlyPromise ??= import("plotly.js-dist-min")
    .then((module) => module.default ?? module)
    .catch((error) => {
      plotlyPromise = null; // let a later draw try again
      throw error;
    });
  return plotlyPromise;
}

/** The element's width in px, rounded to 10 px, kept up to date while it resizes. */
function useWidth(ref) {
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const node = ref.current;
    const measure = () => setWidth(Math.round(node.clientWidth / 10) * 10 || 400);
    if (typeof ResizeObserver === "undefined") {
      measure();
      return undefined;
    }
    const observer = new ResizeObserver(measure); // also fires once on observe
    observer.observe(node);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

/**
 * One Plotly chart. `build(theme, widthPx)` returns {traces, layout} or null; it runs
 * again when the theme or width changes, so pass a stable (memoized) function.
 */
export function PlotlyChart({ build, label }) {
  const ref = useRef(null);
  const theme = useChartTheme();
  const width = useWidth(ref);
  const [error, setError] = useState(null);
  const figure = useMemo(() => (width ? build(theme, width) : null), [build, theme, width]);

  useEffect(() => {
    const node = ref.current;
    if (!figure || !node) return undefined;
    let cancelled = false;
    loadPlotly()
      .then((Plotly) => {
        if (!cancelled) return Plotly.react(node, figure.traces, figure.layout, PLOT_CONFIG);
        return undefined;
      })
      .then(() => {
        if (!cancelled) setError(null);
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      });
    return () => {
      cancelled = true;
    };
  }, [figure]);

  useEffect(() => {
    const node = ref.current;
    return () => {
      plotlyPromise?.then((Plotly) => Plotly.purge(node)).catch(() => {});
    };
  }, []);

  return (
    <>
      <div ref={ref} role="img" aria-label={label} className="min-h-[120px] w-full" />
      {error && (
        <p className="text-sm text-danger">
          Couldn&apos;t draw this chart ({error.message}). The table below has the same data.
        </p>
      )}
    </>
  );
}
