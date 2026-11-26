import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Build static files so the FastAPI backend can serve them on Cloud Run.
  output: "export",
  // In local dev, forward /api calls to FastAPI on port 8080.
  // (rewrites are ignored by the static export, which is fine: in production both live on the same URL)
};

export default nextConfig;
