# 基础镜像可通过 build args 覆盖，方便在受限网络/镜像站环境构建。
ARG NODE_IMAGE=node:20-alpine
ARG NGINX_IMAGE=nginx:1.27-alpine

# --- 构建阶段：Node 编译静态资源 ---
FROM ${NODE_IMAGE} AS build

WORKDIR /app

# 先只拷贝依赖清单，最大化利用 Docker 层缓存
COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig*.json vite.config.ts eslint.config.js index.html ./
COPY src ./src
COPY public ./public

RUN npm run build

# --- 运行阶段：Nginx 服务静态文件并反向代理后端 ---
FROM ${NGINX_IMAGE} AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
