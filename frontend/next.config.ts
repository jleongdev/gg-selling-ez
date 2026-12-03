import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Media comes from the API CDN domain, not Vercel. Plain <img> tags are
  // used for Day 1, so no remote patterns are needed yet.
};

export default nextConfig;
