import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Build plain static files so the FastAPI backend can serve them from the same Cloud Run URL.
  output: "export",
  // /guardian becomes /guardian/index.html, which the static file server finds without extra config.
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
