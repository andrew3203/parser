#!/usr/bin/env bash
# =====================================================================
# Bootstrap Parser env — initial setup на manager-ноде.
# =====================================================================
# Запускается ОДИН РАЗ ПОСЛЕ того как backend stack развёрнут (bootstrap_stack.sh
# в DeepBrief репо создал на manager пустой ~/deepbrief/.env.parser placeholder)
# и ПЕРЕД первым `git push` в DeepBriefParser репо.
#
# Что делает:
#   1. scp prepared .env.parser с локалки → ~/deepbrief/.env.parser на manager
#
# Backend compose.swarm.yml ссылается на этот файл. До этого scp файл был пустой,
# parser service в Swarm был бы в crashloop (no FinanceMarker credentials).
#
# Usage:
#   ENV_FILE=/path/to/.env.parser.prod \
#   SWARM_HOST=<manager IP> \
#   bash scripts/bootstrap_env.sh
#
# Опционально: DEPLOY_USER=deploy
# =====================================================================
set -euo pipefail

ENV_FILE="${ENV_FILE:?required: path to prepared .env.parser.prod}"
SWARM_HOST="${SWARM_HOST:?required: manager droplet IP or hostname}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"

[ -f "$ENV_FILE" ] || { echo "ERROR: $ENV_FILE не существует"; exit 1; }

echo "[1/1] scp .env.parser на manager"
scp -o StrictHostKeyChecking=accept-new "$ENV_FILE" "$DEPLOY_USER@$SWARM_HOST:~/deepbrief/.env.parser"

echo ""
echo "DONE. .env.parser на manager заполнен."
echo ""
echo "Next steps:"
echo "  1. Заполни GitHub Secrets в DeepBriefParser:"
echo "     - DIGITALOCEAN_ACCESS_TOKEN, DOCR_REGISTRY_NAME=deepbrief-reg"
echo "     - SWARM_MANAGER_HOST=$SWARM_HOST, SWARM_SSH_KEY"
echo "  2. git push origin main → workflow deploy-parser.yml:"
echo "     - build baseimage (Playwright + Chromium, ~1.5GB, GHA cache)"
echo "     - build app image → push в DOCR"
echo "     - docker service create deepbrief_parser (первый раз) или service update"
echo "  3. SWARM_HOST=$SWARM_HOST bash scripts/bootstrap_service.sh"
echo "     — trigger POST /refresh для fetch первого FinanceMarker token."
