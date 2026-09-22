ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app app

COPY requirements.txt ./

# 网络受限时可在构建前把 CPU-only torch wheel 放到 vendor/torch/（该目录会被
# COPY 进来离线安装）；没有 wheel 时回退到官方 CPU 索引，或 TORCH_WHEEL 直链。
# 这样避免 sentence-transformers 触发 CUDA 版 torch 与 nvidia-* 依赖（约 3.3GB）。
COPY vendor/torch/ /tmp/torch-wheel/
ARG TORCH_WHEEL=
RUN python -m pip install --upgrade pip \
    && if ls /tmp/torch-wheel/*.whl >/dev/null 2>&1; then \
         python -m pip install /tmp/torch-wheel/*.whl; \
       elif [ -n "$TORCH_WHEEL" ]; then \
         python -m pip install "$TORCH_WHEEL"; \
       else \
         python -m pip install torch --index-url https://download.pytorch.org/whl/cpu; \
       fi \
    && python -m pip install -r requirements.txt

COPY --chown=app:app alembic.ini ./
COPY --chown=app:app alembic ./alembic
COPY --chown=app:app app ./app

# 预创建 RAG 上传目录与 HuggingFace 缓存目录，并把 /app 交给 app 用户，
# 确保 named volume 首次挂载时继承可写权限，且模型缓存可写。
RUN mkdir -p /app/data/rag_uploads /app/.cache/huggingface \
    && chown -R app:app /app

USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--timeout-graceful-shutdown", "20"]
