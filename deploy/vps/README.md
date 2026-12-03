# Produção na VPS (Locacloud)

- **VPS**: Locacloud "Cloud Medium" — 164.163.8.26 (hostname `adrian.dev`), Ubuntu 24.04, 4 vCPU, 4 GB RAM (+2 GB swap), 55 GB.
- **Acesso**: `ssh deploy@164.163.8.26` (só chave; senha desativada). Usuário `deploy` tem sudo sem senha e está no grupo docker.
- **Firewall (ufw)**: 22, 80, 443. fail2ban e unattended-upgrades ativos.

## Fluxo

navegador → Cloudflare (Worker `imoveisjipa-proxy`, custom domain imoveis.adrianx.dev)
→ `https://164-163-8-26.sslip.io` (Caddy na VPS, certificado Let's Encrypt, exige o cabeçalho secreto `X-Origin-Auth`)
→ `/api/*` → FastAPI (`api:8000`) · resto → Next.js (`frontend:3000`).

O Worker ainda tem o binding `FRONT` do túnel do Mac: apagando `ORIGIN_URL` do `wrangler.toml` e
redeployando, o site volta a ser servido pelo Mac.

### Trocar o Worker por um registro A (opcional)
Precisa de acesso de DNS na zona adrianx.dev (dashboard ou token com "DNS: Edit"):
1. Descomente o bloco `imoveis.adrianx.dev` no `Caddyfile` e reinicie o caddy.
2. Workers & Pages → imoveisjipa-proxy → Domains: remova o custom domain `imoveis.adrianx.dev`.
3. DNS: crie `A imoveis → 164.163.8.26` (proxied) e deixe SSL/TLS em "Full (strict)".

## Serviços (docker compose, projeto `imoveis`)

| serviço | o que faz |
|---|---|
| postgres, redis | banco e broker (volumes `pgdata`) |
| migrate | `alembic upgrade head` a cada `up` |
| api | FastAPI + fotos dos anúncios em `/api/v1/uploads` (volume `uploads`) |
| worker | Celery: coleta das imobiliárias e envio dos alertas |
| scheduler | Celery Beat: coleta 12:00 e 18:00 UTC, alertas de hora em hora (min 30) |
| frontend | Next.js standalone |
| caddy | HTTPS + proxy reverso |

```bash
cd ~/imoveis
C="docker compose -f deploy/vps/docker-compose.yml --env-file deploy/vps/.env"
$C ps; $C logs -f worker
$C up -d --build                       # depois de atualizar o código
$C exec api python -m app.cli scrape   # coleta manual (sem Celery)
$C exec api python -m app.cli alerts   # envia alertas pendentes
```

Backup diário do banco (cron do `deploy`, 04:30): `deploy/vps/backups/imob_<dia-da-semana>.dump`.

## Configuração (`deploy/vps/.env`, chmod 600 — ver `.env.example`)

- `ADMIN_TOKEN`: senha da página `/admin` (moderação dos anúncios diretos).
- `LIVEPIX_URL`: link da página LivePix; vazio esconde o botão "Apoie o projeto". Mudou? `$C up -d api`.
- E-mail dos alertas: `RESEND_API_KEY` **ou** `SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD` (+ `MAIL_FROM`).
  Sem nenhum, o botão "Me avise de novos" fica escondido.
