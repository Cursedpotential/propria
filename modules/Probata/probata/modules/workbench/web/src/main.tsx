// Byline: Codex · GPT-5.6-Sol · 2026-08-30
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "@tanstack/react-router";

import "@/app/globals.css";
import { router } from "@/router";

// After a deploy, an open page can ask for a lazy chunk from the previous build ("Unable to preload CSS"). Vite's documented
// remedy (guide "Load Error Handling", event vite:preloadError) is to reload once; the session flag stops a reload loop.
// Claude Code · Opus 5.5 · 2026-11-11.
window.addEventListener("vite:preloadError", (event) => {
  try {
    if (sessionStorage.getItem("pw-preload-reloaded") === location.href) return;
    sessionStorage.setItem("pw-preload-reloaded", location.href);
  } catch {
    /* storage blocked: reload anyway */
  }
  event.preventDefault();
  location.reload();
});

const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("Workbench root element is missing");

createRoot(rootElement).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>
);
