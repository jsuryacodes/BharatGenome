import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pin the workspace root; without it Next walks up past the repo looking for
  // a lockfile and warns.
  turbopack: { root: path.resolve(".") },
};

export default nextConfig;
