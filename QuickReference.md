# Quick Reference — Immich MCP Server

> Committed project quickstart notes. Contains NO secrets. Never paste API
> keys, tokens, or passwords here; use `$API_KEY`/env vars.

## Durable Facts
| Item | Value |
|------|-------|
| MCP port | `MCP_SERVER_PORT` (e.g. 6042) |
| Internal base URL | `IMMICH_BASE_URL` (e.g. `http://immich-server:2283`) |
| Public URL | `IMMICH_PUBLIC_URL` (e.g. `https://immich.example.com`, defaults to `IMMICH_BASE_URL`) |
| Auth scheme | Incoming `Authorization: Bearer <api-key>` forwarded to Immich as `x-api-key` |
| API quirks | Delete endpoints return 400/404 on repeat; `update_partner` updates the recipient's `shared-by` partner relation (`PUT /api/partners/{sharer-id}` as the recipient); smart search requires the ML container/model; `birthDate` is date-only (`YYYY-MM-DD`), other timestamps are ISO 8601 with offset |
| Key API paths | `/api/server/*`, `/api/assets/*`, `/api/albums/*`, `/api/tags/*`, `/api/people/*`, `/api/libraries/*`, `/api/memories/*`, `/api/stacks/*`, `/api/shared-links/*`, `/api/activities/*`, `/api/partners/*`, `/api/search/*`, `/api/timeline/*`, `/api/map/*`, `/api/duplicates/*`, `/api/trash/*`, `/api/system-config/*`, `/api/admin/users/*` |
| Smoke / audit commands | see below |

## Disposable Dev Stack (dind — §3M)
```bash
export DOCKER_HOST="${DOCKER_HOST:?point at the dind daemon}"
TASK_ID="<short-id>"
NET="mcpdev-immich-${TASK_ID}"
docker network create --label "mcpdev.task=${TASK_ID}" "$NET"  # once per task
# Backend image/compose source (Immich official recipe):
#   ghcr.io/immich-app/immich-server:release
#   ghcr.io/immich-app/immich-machine-learning:release
#   ghcr.io/immich-app/postgres:19-vectorchord1.5.0
#   docker.io/valkey/valkey:9
# Bootstrap admin: POST /api/auth/admin-sign-up {"email","password","name"} once on a fresh DB.
# Mint dev API key: POST /api/auth/login -> accessToken, then
#   POST /api/api-keys (Authorization: Bearer <accessToken>) {"name","permissions":["all"]}
# Generated values go ONLY to /tmp/mcpdev/${TASK_ID}/sandbox.env (chmod 600);
# never commit them. Pass DB/Redis/ML URLs by task-network container names.
```

## Build & Run MCP Server (task network)
```bash
docker build --label "mcpdev.task=${TASK_ID}" -t immich-mcp .
MCP_CONTAINER="mcpdev-immich-${TASK_ID}-mcp"
docker rm -f "$MCP_CONTAINER" 2>/dev/null
docker run -d --name "$MCP_CONTAINER" --network "$NET" \
    --label "mcpdev.task=${TASK_ID}" \
    -e IMMICH_BASE_URL="http://mcpdev-immich-${TASK_ID}-server:2283" \
    -e IMMICH_PUBLIC_URL="http://public.immich.local" \
    -e MCP_SERVER_PORT=6042 \
    immich-mcp
```

## Run Tests and Semantic Audit
```bash
docker exec "$MCP_CONTAINER" \
    env API_KEY="$API_KEY" MCP_URL="http://${MCP_CONTAINER}:6042/mcp" \
    IMMICH_BASE_URL="$IMMICH_BASE_URL" IMMICH_PUBLIC_URL="$IMMICH_PUBLIC_URL" \
    python -m src.test_runner
docker exec "$MCP_CONTAINER" \
    env API_KEY="$API_KEY" MCP_URL="http://${MCP_CONTAINER}:6042/mcp" \
    IMMICH_BASE_URL="$IMMICH_BASE_URL" IMMICH_PUBLIC_URL="$IMMICH_PUBLIC_URL" \
    python -m src.audit.runner --all \
      --report /tmp/immich-audit.md --json /tmp/immich-audit.json
docker exec "$MCP_CONTAINER" python -m src.audit.selftest
```

## Teardown
```bash
docker ps -aq --filter "label=mcpdev.task=${TASK_ID}" | xargs -r docker rm -f
docker network rm "$NET"
docker volume ls -q --filter "label=mcpdev.task=${TASK_ID}" | xargs -r docker volume rm
docker images -q --filter "label=mcpdev.task=${TASK_ID}" | xargs -r docker rmi 2>/dev/null || true
rm -f "/tmp/mcpdev/${TASK_ID}/sandbox.env"
```

## Files
- `src/main.py` — Tool definitions, Pydantic input models, MCP entrypoint
- `src/client.py` — Immich API client, projection helpers, public URL augmentation
- `src/test_runner.py` — Smoke test harness
- `src/audit/` — Semantic audit suite (`python -m src.audit.runner`)
