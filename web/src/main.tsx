import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./screens/ErrorBoundary";
import "./style.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");

// The boundary sits above the lazy manual's Suspense, so a chunk that fails to load shows a message, not a blank page.
createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
