/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  // Proxy opcional de /api/* para a API (mesma origem atrás de túnel/domínio público).
  // Ex.: API_PROXY_TARGET=http://127.0.0.1:41874 NEXT_PUBLIC_API_URL= npm run build
  async rewrites() {
    const target = process.env.API_PROXY_TARGET;
    if (!target) return [];
    return [{ source: '/api/:path*', destination: `${target.replace(/\/$/, '')}/api/:path*` }];
  },
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
    ],
  },
};

module.exports = nextConfig;
