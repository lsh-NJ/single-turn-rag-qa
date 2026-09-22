#!/usr/bin/env bash
# 下载 CPU-only torch wheel 到 vendor/torch/，供后端 Dockerfile 离线安装。
#
# 适用场景：官方 https://download.pytorch.org/whl/cpu 不可达或极慢时，
# 从可达的镜像站拉取 wheel，再 `docker compose build api`。
#
# 用法：
#   scripts/fetch_torch_cpu_wheel.sh
#   TORCH_WHEEL_URL=https://other-mirror/.../torch-*.whl scripts/fetch_torch_cpu_wheel.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/vendor/torch"
WHEEL_URL="${TORCH_WHEEL_URL:-https://mirror.sjtu.edu.cn/pytorch-wheels/cpu/torch-2.12.0%2Bcpu-cp312-cp312-manylinux_2_28_aarch64.whl}"

mkdir -p "${OUT_DIR}"
# 去掉 URL 编码，落地为 pip 能识别的文件名（+cpu）。
FILE_NAME="$(basename "${WHEEL_URL}" | sed 's/%2B/+/g')"
FILE="${OUT_DIR}/${FILE_NAME}"

echo "下载: ${WHEEL_URL}"
echo "目标: ${FILE}"

for attempt in $(seq 1 30); do
  # -C - 断点续传；失败不退出，交给下一轮重试。
  curl -fSL -C - --retry 5 --retry-delay 2 --retry-all-errors -o "${FILE}" "${WHEEL_URL}" || true

  if python3 - "${FILE}" <<'PY' 2>/dev/null
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    if z.testzip() is not None:
        raise SystemExit(1)
PY
  then
    echo "完成: ${FILE} ($(wc -c < "${FILE}") bytes)"
    exit 0
  fi

  size="$(wc -c < "${FILE}" 2>/dev/null || echo 0)"
  echo "第 ${attempt} 次未完成 (size=${size})，继续续传…"
  sleep 2
done

echo "下载失败，请更换 TORCH_WHEEL_URL 镜像源" >&2
exit 1
