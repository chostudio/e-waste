import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./screens/ErrorBoundary";
import "./style.css";

// /atlas is a page of its own (the frame atlas); its three.js code loads only there.
const AtlasScreen = lazy(() => import("./atlas/AtlasScreen").then((module) => ({ default: module.AtlasScreen })));

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");

const atlas = window.location.pathname.replace(/\/+$/, "") === "/atlas";

// The boundary sits above the lazy manual's Suspense, so a chunk that fails to load shows a message, not a blank page.
createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      {atlas ? (
        <Suspense fallback={null}>
          <AtlasScreen />
        </Suspense>
      ) : (
        <App />
      )}
    </ErrorBoundary>
  </StrictMode>,
);
