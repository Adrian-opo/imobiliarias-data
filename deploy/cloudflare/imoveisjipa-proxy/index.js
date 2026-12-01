// Proxy público -> Next.js no Mac (127.0.0.1:41873) via Cloudflare Tunnel "imoveisjipa-mac" (Workers VPC).
// Só /api/v1/* da API é repassado (pelo Next); /docs, /redoc e /openapi.json não ficam expostos.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const target = new URL(`http://127.0.0.1:41873${url.pathname}${url.search}`);
    const headers = new Headers(request.headers);
    headers.set("X-Forwarded-Host", url.host);
    headers.set("X-Forwarded-Proto", "https");
    try {
      return await env.FRONT.fetch(new Request(target, {
        method: request.method, headers,
        body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
        redirect: "manual",
      }));
    } catch (e) {
      return new Response("Site temporariamente fora do ar (o servidor local está offline).", {
        status: 503, headers: { "content-type": "text/plain; charset=utf-8", "retry-after": "60" },
      });
    }
  },
};
