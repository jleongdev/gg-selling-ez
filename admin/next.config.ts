import type { NextConfig } from "next";

// scripts/dev_ports.py sets these when `mise run dev` moves the admin app off
// :3001. A second `next dev` must not share `.next` with the first (the two
// corrupt each other's build cache), and it uses a generated tsconfig so Next
// does not add its build folder to the tracked tsconfig.json.
const distDir = process.env.NEXT_DIST_DIR;
const tsconfigPath = process.env.NEXT_TSCONFIG_PATH;

const nextConfig: NextConfig = {
  // Media comes from the API CDN domain, not Vercel. Plain <img> tags are used
  // for admin thumbnails, so no remote patterns are needed.
  ...(distDir ? { distDir } : {}),
  ...(tsconfigPath ? { typescript: { tsconfigPath } } : {}),
};

export default nextConfig;
