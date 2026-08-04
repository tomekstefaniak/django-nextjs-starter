import type { NextConfig } from "next";

// Only matters in dev, where Next is the single origin the browser talks to -
// in prod Caddy routes /api/* to the backend before it ever reaches Next
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Traced, self-contained build for the Docker image - see frontend/Dockerfile
  output: "standalone",
  // Every API path ends in a slash and Django's APPEND_SLASH redirects back to
  // that form, so Next stripping it would bounce the request between the two
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return {
      // Ahead of the filesystem check, so /api/* never resolves as a route.
      // The trailing slash needs its own pattern - :path* drops it otherwise,
      // and Django would redirect right back to the slashed form
      beforeFiles: [
        {
          source: "/api/:path*/",
          destination: `${BACKEND_URL}/api/:path*/`,
        },
        {
          source: "/api/:path*",
          destination: `${BACKEND_URL}/api/:path*`,
        },
      ],
      afterFiles: [],
      fallback: [],
    };
  },
};

export default nextConfig;
