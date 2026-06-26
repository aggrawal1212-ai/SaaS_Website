import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Local pilot users should see single API loads in dev instead of React
  // development double-invocation, which made dashboards feel slow.
  reactStrictMode: false,
  output: "standalone",
};

export default nextConfig;
