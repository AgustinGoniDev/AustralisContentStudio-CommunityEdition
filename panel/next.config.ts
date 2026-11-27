import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The panel is local and has no login. It must never listen on 0.0.0.0: the
  // bind lives in `--hostname 127.0.0.1` in package.json's dev and start
  // scripts, because `next dev` listens on every interface by default and
  // nothing in this file can enforce it.
  typedRoutes: true,
  // Pin the workspace root: without it Turbopack walks up and may pick a
  // lockfile outside the repository.
  turbopack: {
    root: import.meta.dirname,
  },
  redirects() {
    return [{ source: "/", destination: "/contenido", permanent: false }];
  },
};

export default nextConfig;
