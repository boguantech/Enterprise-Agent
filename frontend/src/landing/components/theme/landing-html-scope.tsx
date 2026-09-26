"use client";

import { useEffect } from "react";

/**
 * Puts `landing-root` on `<html>` and takes it back off when the route unmounts.
 *
 * Why `<html>` and not just a wrapper `<div>`: `theme-provider.tsx` (and the two
 * inline scripts) write `data-style` / `data-theme` / `data-font` onto
 * `document.documentElement`, and `landing.css` matches
 * `html:has(.landing-root)[data-style=…]`. The class therefore has to live on the
 * same element as the attributes, or every theme/font/style selector is dead.
 * It also has to be there before first paint — `--font-page-sans` is consumed by
 * Tailwind's preflight on `html`, so if the variable only landed on an inner
 * `<div>` the whole page would fall back to the UA default font.
 *
 * The add happens in the page's inline script (pre-paint, no flash). This
 * component only owns the CLEANUP, because `beforeunload` does not fire for
 * client-side navigation: without this, `<html>` kept `landing-root` and
 * `data-style="bento"` after the router moved to the console. The stylesheet is
 * dropped on navigation so the leftovers were inert, but they are still wrong
 * state to leave on the document root.
 */
export function LandingHtmlScope() {
  useEffect(() => {
    const el = document.documentElement;
    return () => {
      el.classList.remove("landing-root");
      el.removeAttribute("data-style");
      el.removeAttribute("data-theme");
      el.removeAttribute("data-font");
    };
  }, []);
  return null;
}
