import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import { loadConfig } from "./lib/config.js";
import { PipelinePage } from "./pipeline/PipelinePage.jsx";

loadConfig().then(() => {
  createRoot(document.getElementById("root")).render(
    <StrictMode>
      <PipelinePage />
    </StrictMode>,
  );
});
