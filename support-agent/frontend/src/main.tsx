import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Inter, self-hosted (no third-party request), latin subset, three weights, font-display: swap.
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import { App } from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
