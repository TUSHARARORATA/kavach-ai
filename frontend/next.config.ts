import type { NextConfig } from "next";
import { BASE_PATH } from "./src/lib/site";

const nextConfig: NextConfig = {
  // Browser-only copy: plain static files served by GitHub Pages under /kavach-ai/.
  output: "export",
  basePath: BASE_PATH,
  // /guardian becomes /guardian/index.html, which the static file server finds without extra config.
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
