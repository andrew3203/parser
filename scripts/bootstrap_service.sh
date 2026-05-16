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
# Опционально: DEPLOY_USER=deploy, PARSER_TIMEOUT_SECONDS=120, KEEP_PARSER_RUNNING=1
# =====================================================================
set -euo pipefail

SWARM_HOST="${SWARM_HOST:?required: manager droplet IP or hostname}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
PARSER_TIMEOUT_SECONDS="${PARSER_TIMEOUT_SECONDS:-120}"

SSH="ssh ${DEPLOY_USER}@${SWARM_HOST}"

echo "[1/5] Disable parser cron (lockfile) + scale parser=1"
# Parser service создан с --replicas 0 (cron-driven, 08-11 UTC daily).
# Lockfile блокирует cron от scale=0 посреди этого bootstrap'а.
$SSH "touch /tmp/parser-cron.disabled" || true
trap "ssh ${DEPLOY_USER}@${SWARM_HOST} rm -f /tmp/parser-cron.disabled 2>/dev/null || true" EXIT

$SSH 'docker service scale deepbrief_parser=1 --detach=false' || {
  echo "ERROR: не смог поднять parser. Проверь что CI workflow создал service."
  exit 1
}

echo "[2/5] Ждём healthy parser (timeout ${PARSER_TIMEOUT_SECONDS}s)"
START=$(date +%s)
while true; do
  STATE=$($SSH "docker service ps deepbrief_parser --filter desired-state=running --format '{{.CurrentState}}' | head -1" 2>/dev/null || echo "")
  echo "  parser: $STATE"
  if [[ "$STATE" =~ ^Running ]]; then
    # Дополнительно дёрнем /health внутри контейнера
    if $SSH "docker exec \$(docker ps -q -f name=deepbrief_parser | head -1) curl -fsS http://localhost:8111/health >/dev/null 2>&1"; then
      echo "  ✓ parser healthy"
      break
    fi
  fi
  if (( $(date +%s) - START > PARSER_TIMEOUT_SECONDS )); then
    echo "ERROR: parser не healthy за ${PARSER_TIMEOUT_SECONDS}s."
    echo "Проверь: ssh deploy@$SWARM_HOST docker service logs deepbrief_parser"
    exit 1
  fi
  sleep 5
done

echo "[3/5] Trigger POST /refresh — Playwright + login + token extract (до 10 минут)"
$SSH "docker exec \$(docker ps -q -f name=deepbrief_parser | head -1) \
  curl -sf --max-time 600 -X POST http://localhost:8111/refresh" || {
  echo "WARN: /refresh failed."
  echo "Возможные причины:"
  echo "  - FINANCEMARKER_LOGIN/PASSWORD в ~/deepbrief/.env.parser некорректны"
  echo "  - docker service logs deepbrief_parser → есть ли Playwright errors"
  echo "  - FinanceMarker добавил CAPTCHA → нужно править parser.py"
  exit 1
}

echo "[4/5] Verify: /auth возвращает token"
if $SSH "docker exec \$(docker ps -q -f name=deepbrief_parser | head -1) \
  curl -sf http://localhost:8111/auth" | grep -q '"token"'; then
  echo "  ✓ token present"
else
  echo "  ✗ /auth не вернул token"
  exit 1
fi

if [[ "${KEEP_PARSER_RUNNING:-0}" == "1" ]]; then
  echo "[5/5] KEEP_PARSER_RUNNING=1 — оставляем parser running"
else
  echo "[5/5] Scale parser=0 (возвращаем в idle — cron поднимет 08:00 UTC завтра)"
  $SSH 'docker service scale deepbrief_parser=0 --detach=false' || {
    echo "  WARN: не смог scale parser=0. Сделай руками: docker service scale deepbrief_parser=0"
  }
fi

# Удаляем lockfile (trap EXIT тоже сделает, но явно для clarity)
$SSH "rm -f /tmp/parser-cron.disabled" 2>/dev/null || true

echo ""
echo "DONE. Parser готов. api_app может звать http://parser:8111/auth."
echo ""
echo "Дальнейшие refresh'и токена — раз в день в окно 08-11 UTC (manager cron"
echo "scale=1 → APScheduler внутри parser refresh'ит → scale=0). См."
echo ".env.parser PARSER_SCHEDULE_START/END (должно быть 8/10 UTC для align)."
