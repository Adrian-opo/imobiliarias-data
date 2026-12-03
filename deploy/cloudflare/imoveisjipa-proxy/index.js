// Proxy público imoveis.adrianx.dev.
// - Com ORIGIN_URL definido (padrão): repassa para a VPS (Caddy em ORIGIN_URL) com o segredo
//   X-Origin-Auth (secret ORIGIN_SECRET) e o IP real do visitante em X-Client-IP.
// - Sem ORIGIN_URL: volta ao caminho antigo, Next.js no Mac via Cloudflare Tunnel "imoveisjipa-mac"
//   (Workers VPC, binding FRONT). Assim dá pra voltar pro Mac só apagando a var e redeployando.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const headers = new Headers(request.headers);
    headers.set("X-Forwarded-Host", url.host);
    headers.set("X-Forwarded-Proto", "https");
    const body = ["GET", "HEAD"].includes(request.method) ? undefined : request.body;

    if (env.ORIGIN_URL) {
      const target = new URL(`${env.ORIGIN_URL.replace(/\/$/, "")}${url.pathname}${url.search}`);
      headers.set("X-Origin-Auth", env.ORIGIN_SECRET || "");
      headers.set("X-Client-IP", request.headers.get("cf-connecting-ip") || "");
      try {
        return await fetch(new Request(target, { method: request.method, headers, body, redirect: "manual" }));
      } catch (e) {
        return offline("o servidor está fora do ar");
      }
    }

    const target = new URL(`http://127.0.0.1:41873${url.pathname}${url.search}`);
    try {
      return await env.FRONT.fetch(new Request(target, { method: request.method, headers, body, redirect: "manual" }));
    } catch (e) {
      return offline("o servidor local está offline");
    }
  },
};

function offline(why) {
  return new Response(`Site temporariamente fora do ar (${why}).`, {
    status: 503, headers: { "content-type": "text/plain; charset=utf-8", "retry-after": "60" },
  });
}
