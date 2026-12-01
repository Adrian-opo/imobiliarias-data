#!/bin/bash
# Front Next.js em modo produção; /api/* é repassado para a API local (mesma origem).
export PATH="$HOME/.nvm/versions/node/v24.19.0/bin:/opt/homebrew/bin:$PATH"
cd "$(dirname "$0")/../../frontend"
export API_PROXY_TARGET="http://127.0.0.1:${API_PORT:-41874}" NEXT_PUBLIC_API_URL=""
[ -f .next/BUILD_ID ] || npx next build
exec npx next start -H 127.0.0.1 -p "${FRONT_PORT:-41873}"
