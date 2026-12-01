# Imobiliarias Data

Agregador de imóveis de Ji-Paraná (RO). Coleta, normaliza e disponibiliza via API dados de múltiplas imobiliárias da região.

Estado atual do projeto:
- 14 imobiliárias de Ji-Paraná com scraper funcional (5 plataformas genéricas)
- coleta educada (robots.txt, Crawl-delay, rate limit por host, retries/backoff)
- frontend com filtros de preço/bairro/tipo/quartos/banheiros/vagas/área/imobiliária, galeria e link para o anúncio original
- deploy automatico via GitHub Actions (push na main) — lembre de rodar `alembic upgrade head` (migração 0004)

## Producao

- **Frontend**: https://imoveisjipa.adrianx.dev
- **API**: https://imoveisjipa.adrianx.dev/api/v1
- **Swagger**: https://imoveisjipa.adrianx.dev/docs

## Stack

- **API**: FastAPI (Python 3.12)
- **Database**: PostgreSQL 16
- **Cache/Broker**: Redis 7
- **Task Queue**: Celery + Celery Beat
- **Scraping**: httpx + Parsel, Playwright (fallback)
- **ORM**: SQLAlchemy 2.0 + Alembic

## Estrutura

```
backend/app/
├── cli.py                    # python -m app.cli sources | scrape | sync-sources | fix-neighborhoods
├── api/routes/               # properties, facets, neighborhoods, sources, stats, cities, health
├── services/
│   ├── normalize.py          # preço, tipo, bairro (acentos), cidade, áreas, make_property()
│   ├── property_service.py   # filtros, facetas, upsert com merge, remoção, unificação de bairros
│   └── scrape_runner.py      # orquestra 1 fonte: listagem → detalhes → upsert (savepoints) → remoção
├── scrapers/
│   ├── fetcher.py            # PoliteClient: robots, Crawl-delay, rate limit, retries, timeouts
│   ├── base.py, registry.py  # contrato + resolução fonte→scraper por domínio
│   ├── platforms/            # imobzi, imobibrasil, union, imonov, apreme, loft, sitemap
│   ├── sites.py              # imobiliárias atendidas pelos scrapers de plataforma
│   └── porto_real.py         # site próprio (Next.js)
└── tasks/                    # Celery (uma task por fonte)
frontend/src/
├── app/                      # /, /imoveis, /imoveis/[id], /imobiliarias, /como-funciona
├── components/               # PropertyCard, FilterPanel, Pagination, Header, Footer...
└── services/api.ts           # cliente da API (timeout, erros) + formatação
```

## Fontes (imobiliárias de Ji-Paraná)

Os scrapers são **genéricos por plataforma** (`backend/app/scrapers/platforms/`); cada imobiliária é só
um registro de 4 linhas em `backend/app/scrapers/sites.py`. A resolução fonte → scraper é **explícita por
domínio** (antes havia um fallback por "plataforma" que fazia fontes sem scraper reaproveitarem o scraper
de outra imobiliária e duplicarem imóveis).

| Imobiliária | Site | Plataforma | Estratégia |
|---|---|---|---|
| Jardins Imobiliária | jardinsimobiliaria.com.br | Imobzi | listagem SSR (`ng-state`) completa |
| Imobiliária Nogueira | imobiliarianogueira.com.br | Imobzi | idem |
| Valentim Imóveis *(nova)* | valentimimoveis.com | Imobzi | idem |
| Dias Imóveis *(nova)* | imoveisdias.com.br | Imobzi | idem |
| Achou Imóveis | achouimoveisjiparana.com.br | Imobibrasil | cards + JSON-LD da listagem |
| Imobiliária Calixto *(nova)* | imobiliariacalixto.com.br | Imobibrasil | idem |
| G3 Imóveis *(nova)* | g3imoveisltda.com.br | Imobibrasil | idem |
| City Imóveis | cityimoveis.imb.br | Union (uso.com.br) | cards da listagem (+ RSS quando existe) |
| Investt Imóveis *(nova)* | investtimoveis.com | Union (uso.com.br) | idem |
| Arrimo Imóveis | arrimoimoveis.com.br | Imonov/Si9 | listagem + página de detalhe |
| Habitare | habitarejipa.com.br | Imonov/Si9 | listagem + página de detalhe |
| Nova Opção | imobiliarianovaopcao.com.br | Apre.me | sitemap + detalhe (JSON-LD), respeita `Crawl-delay: 5` |
| Sadeq Imóveis | sadeqimoveis.com.br | Loft (Next.js) | sitemap + detalhe (payload RSC); `/busca/` é bloqueada no robots |
| Porto Real | portorealapp.com.br (antigo porto-real.com) | Next.js próprio | vitrine paginada (payload RSC) |

Fontes de Ouro Preto do Oeste sem scraper (Ouro Preto Imobiliária, Terra Brasil, Bruno Silvério) ficam
**inativas** (migração `0004`).

### Política de coleta (educada)

- `robots.txt` respeitado, com a regra mais específica vencendo (RFC 9309) e `Crawl-delay` honrado (até 10 s);
- intervalo aleatório de 1,5–3,5 s entre requisições ao **mesmo host**, compartilhado entre clientes;
- retries com backoff exponencial em 408/425/429/5xx (respeita `Retry-After`), timeouts explícitos;
- preferência por listagens completas/sitemaps (poucas requisições); página de detalhe só quando necessário,
  limitada a `SCRAPE_MAX_DETAIL_PAGES_PER_CYCLE` (inéditos primeiro, depois os mais antigos);
- cada imóvel é gravado num SAVEPOINT: um registro ruim não derruba a coleta inteira;
- remoção automática só quando a listagem foi lida por completo (`full_coverage`).

## Como executar localmente (sem Docker para o backend)

Pré-requisitos: Postgres e Redis (podem ser containers), Python 3.12 e Node 18+.

```bash
# 1) banco e redis (exemplo com Docker, portas locais livres)
docker run -d --name imobjipa-postgres -e POSTGRES_USER=imobiliarias -e POSTGRES_PASSWORD=<senha> \
  -e POSTGRES_DB=imobiliarias -p 127.0.0.1:5434:5432 postgres:16
docker run -d --name imobjipa-redis -p 127.0.0.1:6380:6379 redis:7-alpine

# 2) backend (venv local na pasta, via uv ou python -m venv)
cd backend
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt pytest
cp .env.example .env   # ajuste DATABASE_URL / REDIS_URL para as portas acima
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli sources                 # fontes e o scraper resolvido para cada uma
.venv/bin/python -m app.cli scrape                  # coleta todas as fontes ativas
.venv/bin/python -m app.cli scrape -s sadeq -s g3   # só algumas (chave ou parte do nome)
.venv/bin/python -m app.cli scrape --max-details 400  # primeira carga completa
.venv/bin/uvicorn app.main:app --port 8000
.venv/bin/python -m pytest -q

# 3) frontend
cd ../frontend && npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npx next dev -p 3000
```

Com Docker Compose o fluxo original continua valendo (`docker compose up --build`); o Celery Beat chama
`run_all_scrapes`, que dispara uma task por fonte usando o mesmo `run_source_scrape` da CLI.

## Frontend

O frontend Next.js consome a API em `NEXT_PUBLIC_API_URL`, que por padrao aponta para `http://localhost:8000`.

Paginas principais:
- `/` — busca rápida, números, novidades e imobiliárias
- `/imoveis` — listagem com filtros na lateral (gaveta no celular), chips de filtros ativos, ordenação e paginação; tudo sincronizado na URL
- `/imoveis/[id]` — galeria (setas/teclado/tela cheia), características, descrição, botão "Ver anúncio original" e mapa
- `/imobiliarias` — fontes, quantidade de imóveis e status da última coleta
- `/novos` — redireciona para `/imoveis?ordering=newest`
- `/como-funciona`

## API Endpoints

| Método | Path | Descrição |
|---|---|---|
| GET | `/api/v1/health` | Healthcheck |
| GET | `/api/v1/properties` | Listar imóveis (com filtros) |
| GET | `/api/v1/properties/{id}` | Detalhe do imóvel |
| GET | `/api/v1/sources` | Fontes com contagem de imóveis e status da última coleta |
| GET | `/api/v1/stats` | Estatísticas (inclui `by_source`, `with_price`, `with_photos`) |
| GET | `/api/v1/facets` | Contagens por tipo/finalidade/cidade/bairro + faixa de preço (aceita os mesmos filtros) |
| GET | `/api/v1/neighborhoods` | Bairros com contagem |
| GET | `/api/v1/cities` | Cidades (antes publicada por engano em `/cities/cities`) |
| POST | `/api/v1/cities` | Exige header `X-Admin-Token` = `ADMIN_TOKEN` do `.env` (antes era pública) |

### Filtros de /properties

- `business_type`: sale | rent
- `purpose`: sale | rent (alias aceito pela API para compatibilidade com o frontend)
- `property_type`: casa | apartamento | terreno | sobrado | comercial | sala | barracao | chacara | sitio | fazenda | outro
- `type`: mesmo valor de `property_type` (alias aceito pela API)
- `property_type` e `neighborhood` aceitam vários valores separados por vírgula
- `neighborhood`: nome do bairro
- `city`: cidade do imóvel (ex.: `Ji-Paraná`)
- `bathrooms`: mínimo de banheiros; `max_area`: área máxima
- `with_price` / `with_photos`: somente anúncios com preço / com fotos
- `min_price` / `max_price`: faixa de preço
- `min_area`: área mínima (m²)
- `bedrooms`: mínimo de quartos
- `min_bedrooms`: alias aceito pela API
- `garage_spaces`: mínimo de vagas
- `min_parking`: alias aceito pela API
- `is_new`: true/false (menos de 7 dias)
- `search`: busca textual (título, descrição, bairro)
- `ordering`: relevance (padrão) | newest | price_asc | price_desc | date_asc | date_desc | area_asc | area_desc
- `sort`: alias aceito pela API
- `page_size` / `per_page`: paginação

## Deduplicação

- Identity key: `(source_id, source_property_id)`
- Content hash: SHA256 de preço, título, descrição, bairro, quartos, banheiros, vagas, área total
- Se hash mudou → atualiza registro
- Dentro de um ciclo, o mesmo anúncio repetido na listagem é contado uma vez
- Se a listagem foi lida por completo e o imóvel sumiu → status = removed; sem cobertura completa, só após 3 dias sem ser visto
- Campos ausentes numa coleta não apagam valores já conhecidos (merge)
- Grafias diferentes do mesmo bairro entre imobiliárias são unificadas ("Nova Brasilia" → "Nova Brasília")
- Se removido reaparecer → status = active, mantém first_seen_at original
- `is_new` = True nos primeiros 7 dias

## Limitações Atuais

- RE/MAX 7X (remax.com.br) não foi incluída: site 100% JS, com termos de uso restritivos;
- Rochinski e Record não resolvem DNS (sites fora do ar);
- alguns anúncios não informam preço (mostrados como "Preço sob consulta") ou área;
- a classificação de tipo usa o que a imobiliária informa (ex.: uma loja cadastrada como "Apartamento").
