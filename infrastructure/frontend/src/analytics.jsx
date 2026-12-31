import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import { AnalyticsPage } from "./analytics/AnalyticsPage.jsx";
import { loadConfig } from "./lib/config.js";
import { ThemeProvider } from "./theme/ThemeProvider.jsx";

loadConfig().then(() => {
  createRoot(document.getElementById("root")).render(
    <StrictMode>
      <ThemeProvider>
        <AnalyticsPage />
      </ThemeProvider>
    </StrictMode>,
  );
});
