import { useEffect, useState } from "react";
import { ThemeContext, readTheme } from "./theme.js";

/**
 * Provides the chart colors, and re-reads them when the color scheme changes
 * (the OS setting, or data-theme="light|dark" on <html>), so charts redraw.
 */
export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => readTheme());

  useEffect(() => {
    const update = () => setTheme(readTheme());
    const media = window.matchMedia?.("(prefers-color-scheme: dark)");
    media?.addEventListener("change", update);
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => {
      media?.removeEventListener("change", update);
      observer.disconnect();
    };
  }, []);

  return <ThemeContext.Provider value={theme}>{children}</ThemeContext.Provider>;
}
