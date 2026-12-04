FROM node:20-alpine AS base

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm ci

# Build
COPY . .
# NEXT_PUBLIC_API_URL vazio = mesma origem (/api/v1 servido pelo proxy reverso).
ARG NEXT_PUBLIC_API_URL=https://imoveisjipa.adrianx.dev
ARG API_PROXY_TARGET=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV API_PROXY_TARGET=$API_PROXY_TARGET
ENV NEXT_PUBLIC_SITE_NAME="Imóveis Ji-Paraná"
ENV NEXT_PUBLIC_SITE_DESCRIPTION="Central de imóveis de Ji-Paraná - Encontre o imóvel ideal na capital do café de Rondônia"

RUN npm run build

# Production image
FROM node:20-alpine AS runner
WORKDIR /app
# A renderização no servidor (páginas de imóvel, sitemap) chama a API direto pela rede interna.
ARG API_PROXY_TARGET=
ENV API_INTERNAL_URL=$API_PROXY_TARGET

COPY --from=base /app/public ./public
COPY --from=base /app/.next/standalone ./
COPY --from=base /app/.next/static ./.next/static

EXPOSE 3000

ENV HOSTNAME=0.0.0.0
ENV PORT=3000
ENV NODE_ENV=production

CMD ["node", "server.js"]
