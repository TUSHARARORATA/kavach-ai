"use client";

import { useEffect } from "react";
import { BASE_PATH } from "@/lib/site";

/** Registers /sw.js in production builds (the dev server rebuilds files constantly, so caching them would get in the way). */
export function ServiceWorker() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register(`${BASE_PATH}/sw.js`).catch(() => {});
  }, []);
  return null;
}
