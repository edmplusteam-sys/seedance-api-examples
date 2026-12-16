#!/usr/bin/env bash
# Seedance 视频生成示例（纯 curl）
# 用法:
#   export AI198_API_KEY="sk-..."
#   bash curl.sh "镜头缓缓掠过晨光里的湖面"
set -euo pipefail

BASE="${AI198_BASE_URL:-https://198.us.com}"
MODEL="${AI198_MODEL:-dreamina-seedance-2-5-260628}"
PROMPT="${1:-镜头缓缓掠过晨光里的湖面}"

if [[ -z "${AI198_API_KEY:-}" ]]; then
  echo "缺少环境变量 AI198_API_KEY" >&2
  exit 1
fi

echo "== 1. 创建任务 =="
CREATE=$(curl -sS -X POST "${BASE}/api/v3/contents/generations/tasks" \
  -H "Authorization: Bearer ${AI198_API_KEY}" \
  -H "Content-Type: application/json" \
  -d "{\"model\":\"${MODEL}\",\"content\":[{\"type\":\"text\",\"text\":\"${PROMPT}\"}],\"duration\":5,\"resolution\":\"720p\"}")

echo "${CREATE}"
TASK_ID=$(printf '%s' "${CREATE}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("id",""))')
if [[ -z "${TASK_ID}" ]]; then
  echo "未取到任务 id，响应见上" >&2
  exit 1
fi
echo "task_id=${TASK_ID}"

echo "== 2. 轮询直到 succeeded =="
for i in $(seq 1 120); do
  RESP=$(curl -sS --header "Authorization: Bearer ${AI198_API_KEY}" \
    "${BASE}/api/v3/contents/generations/tasks/${TASK_ID}")
  STATUS=$(printf '%s' "${RESP}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("status",""))')
  echo "[$i] status=${STATUS}"
  if [[ "${STATUS}" == "succeeded" ]]; then
    printf '%s\n' "${RESP}" | python3 -c '
import sys, json
d = json.load(sys.stdin)
c = d.get("content") or {}
print("video_url:", c.get("video_url"))
if c.get("last_frame_url"):
    print("last_frame_url:", c.get("last_frame_url"))
'
    exit 0
  fi
  if [[ "${STATUS}" == "failed" || "${STATUS}" == "cancelled" || "${STATUS}" == "expired" ]]; then
    echo "任务终止，响应: ${RESP}" >&2
    exit 1
  fi
  sleep 5
done
echo "本地等待超时，继续用同一 ID 查询: ${TASK_ID}" >&2
exit 2
