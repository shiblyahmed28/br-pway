# Build stage (Node 26 + pnpm) -> static files served by nginx. No network at runtime (air-gapped installs).
FROM node:26-alpine AS build
RUN npm install -g pnpm@12.29.0
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
ARG VITE_DEFAULT_LANG
ARG VITE_OIDC_REALM
ARG VITE_OIDC_CLIENT_ID
ENV VITE_DEFAULT_LANG=$VITE_DEFAULT_LANG VITE_OIDC_REALM=$VITE_OIDC_REALM VITE_OIDC_CLIENT_ID=$VITE_OIDC_CLIENT_ID
COPY . .
RUN pnpm build

FROM nginx:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
