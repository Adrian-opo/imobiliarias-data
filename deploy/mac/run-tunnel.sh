#!/bin/bash
# Conector do Cloudflare Tunnel "imoveisjipa-mac" (Workers VPC -> 127.0.0.1:41873). Token fora do repo.
exec /opt/homebrew/bin/cloudflared tunnel --no-autoupdate --protocol quic run --token-file "$HOME/.cloudflared/imoveisjipa.token"
