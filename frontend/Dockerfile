# Build stage (Node 26) -> static files served by nginx.
FROM node:26-alpine AS build
WORKDIR /app
COPY package.json ./
COPY build-placeholder.mjs ./
COPY public ./public
RUN node build-placeholder.mjs
# FUTURE(0.4): pnpm install --frozen-lockfile && pnpm build

FROM nginx:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
