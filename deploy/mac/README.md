# Rodar no Mac com acesso público (https://imoveis.adrianx.dev)

Fluxo: navegador → Worker `imoveisjipa-proxy` (custom domain imoveis.adrianx.dev)
→ Workers VPC service `imoveisjipa-front` → Cloudflare Tunnel `imoveisjipa-mac`
(ID 0ab04fcb-bd1e-4879-8bd7-b9e9631b9d42) → `cloudflared` no Mac → Next.js em 127.0.0.1:41873.
O Next repassa `/api/*` para a API FastAPI em 127.0.0.1:41874 (mesma origem, sem CORS).
`/docs`, `/redoc` e `/openapi.json` NÃO são expostos publicamente (só localmente em :41874/docs).

| Serviço | Porta | launchd label |
|---|---|---|
| Front Next.js (produção) | 127.0.0.1:41873 | dev.adrianx.imoveisjipa.front |
| API FastAPI | 127.0.0.1:41874 | dev.adrianx.imoveisjipa.api |
| cloudflared (túnel) | — | dev.adrianx.imoveisjipa.tunnel |

Pré-requisitos: Postgres/Redis (`imobjipa-postgres` 127.0.0.1:5434, `imobjipa-redis` 127.0.0.1:6380 no Colima,
com `restart: unless-stopped`) e o token do túnel em `~/.cloudflared/imoveisjipa.token` (chmod 600, fora do repo).

```bash
# instalar/reativar (os plists em launchd/ têm caminhos absolutos de /Users/adrian)
cp deploy/mac/launchd/*.plist ~/Library/LaunchAgents/
for n in api front tunnel; do launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/dev.adrianx.imoveisjipa.$n.plist; done
# reiniciar um serviço
launchctl kickstart -k gui/$(id -u)/dev.adrianx.imoveisjipa.front
# depois de mudar o front: rebuild e reinício
(cd frontend && API_PROXY_TARGET=http://127.0.0.1:41874 NEXT_PUBLIC_API_URL= npx next build) && launchctl kickstart -k gui/$(id -u)/dev.adrianx.imoveisjipa.front
# parar tudo
for n in api front tunnel; do launchctl bootout gui/$(id -u)/dev.adrianx.imoveisjipa.$n; done
# logs
tail -f ~/Library/Logs/imoveisjipa/{api,front,tunnel}.log
```

O Worker fica em `deploy/cloudflare/imoveisjipa-proxy` (`npx wrangler deploy` ali).
Obs.: `imoveisjipa.adrianx.dev` (citado no README como produção) tem um registro DNS antigo apontando
para um túnel que não existe mais nesta conta (erro 1033); não foi alterado.
