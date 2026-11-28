import type { NextConfig } from "next";

// The browser only ever talks to this origin; Next forwards /api/v1/* to the backend.
// That keeps cookies same-origin (no CORS, SameSite=Lax works) and the backend URL private.
const backendUrl = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  compress: false, // compression buffers server-sent events
  experimental: {
    proxyClientMaxBodySize: "12mb", // uploads: backend limit is 10 MB plus multipart overhead
  },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${backendUrl}/api/v1/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
