/** @type {import('next').NextConfig} */
const nextConfig = {
  images: { unoptimized: true },
  ...(process.env.NEXT_PUBLIC_CAVT_API
    ? // Docker build: plain files for nginx; the browser calls the API itself.
      { output: 'export' }
    : {
        // pnpm dev: the browser talks to this app only; /backend is passed on to the CAVT API (docker compose, port 8080).
        async rewrites() {
          return [{ source: '/backend/:path*', destination: `${process.env.CAVT_API_URL ?? 'http://localhost:8080'}/:path*` }]
        },
        // Written answers can take a minute on a CPU; the default proxy limit is 30 seconds.
        experimental: { proxyTimeout: 120_000 },
      }),
}

export default nextConfig
