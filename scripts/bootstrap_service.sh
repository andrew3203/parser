#!/usr/bin/env bash
# =====================================================================
# Bootstrap Parser — fetch first FinanceMarker token
# =====================================================================
# Запускается ОДИН РАЗ ПОСЛЕ того как:
#   1. bootstrap_env.sh загрузил .env.parser на manager
#   2. CI workflow задеплоил deepbrief_parser service (healthy)
#
# Что делает:
#   1. Ждёт healthy parser service на worker-ноде
#   2. Дёргает POST /refresh — Playwright заходит на financemarker.ru,
#      проходит login, вытаскивает Bearer-token из cookies, сохраняет в
#      /app/data/db.json (named volume parser_data)
#   3. Verify: GET /auth возвращает {token: ..., cookies: ...}
#
# Без этого скрипта db.json пустой → api_app получит 404 на первом
# GET http://parser:8111/auth → весь FinanceMarker-functionality сломан.
# APScheduler внутри parser обновит токен сам через 0-3 дня, но первое
# обращение к FM упадёт.
#
# Playwright login может занять до 10 минут (slow page loads, anti-bot).
#
# Usage:
#   SWARM_HOST=<manager IP> \
#   bash scripts/bootstrap_service.sh
#
# Опционально: DEPLOY_USER=deploy, PARSER_TIMEOUT_SECONDS=120
# =====================================================================
set -euo pipefail

SWARM_HOST="${SWARM_HOST:?required: manager droplet IP or hostname}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
PARSER_TIMEOUT_SECONDS="${PARSER_TIMEOUT_SECONDS:-120}"

SSH="ssh ${DEPLOY_USER}@${SWARM_HOST}"

echo "[1/3] Ждём healthy parser service (timeout ${PARSER_TIMEOUT_SECONDS}s)"
START=$(date +%s)
while true; do
  STATE=$($SSH "docker service ps deepbrief_parser --filter desired-state=running --format '{{.CurrentState}}' | head -1" 2>/dev/null || echo "")
  echo "  parser: $STATE"
  if [[ "$STATE" =~ ^Running ]]; then
    echo "  ✓ parser Running"
    break
  fi
  if (( $(date +%s) - START > PARSER_TIMEOUT_SECONDS )); then
    echo "ERROR: parser не Running за ${PARSER_TIMEOUT_SECONDS}s."
    echo "Проверь: ssh deploy@$SWARM_HOST docker service logs deepbrief_parser"
    exit 1
  fi
  sleep 5
done

echo "[2/3] Trigger POST /refresh — Playwright + login + token extract (до 10 минут)"
$SSH "docker exec \$(docker ps -q -f name=deepbrief_parser | head -1) \
  curl -sf --max-time 600 -X POST http://localhost:8111/refresh" || {
  echo "WARN: /refresh failed."
  echo "Возможные причины:"
  echo "  - FINANCEMARKER_LOGIN/PASSWORD в ~/deepbrief/.env.parser некорректны"
  echo "  - docker service logs deepbrief_parser → есть ли Playwright errors"
  echo "  - FinanceMarker добавил CAPTCHA → нужно править parser.py"
  exit 1
}

echo "[3/3] Verify: /auth возвращает token"
if $SSH "docker exec \$(docker ps -q -f name=deepbrief_parser | head -1) \
  curl -sf http://localhost:8111/auth" | grep -q '"token"'; then
  echo "  ✓ token present"
else
  echo "  ✗ /auth не вернул token"
  exit 1
fi

echo ""
echo "DONE. Parser готов. api_app может звать http://parser:8111/auth."
echo ""
echo "APScheduler внутри parser сам refresh'нёт token раз в день в окно"
echo "12-14 UTC (PARSER_SCHEDULE_START/END в .env.parser). Также cron на"
echo "manager-ноде scale'ит parser в 08-11 UTC ежедневно для celery_beat"
echo "sync задач (см. bootstrap_server_a.sh)."
