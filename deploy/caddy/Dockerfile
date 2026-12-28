# Multi-stage image: build the static frontend with same-origin API paths,
# then serve it from Caddy together with the reverse proxy for the backend.
# Build context is the repository root; see .dockerignore.

FROM node:22-alpine AS frontend-build

WORKDIR /build

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --registry=https://registry.npmjs.org

COPY frontend/ ./
# Explicit empty value: api-client resolves relative paths such as /api/auth/login.
RUN NEXT_PUBLIC_API_URL="" npm run build


FROM caddy:2.10-alpine

COPY deploy/caddy/Caddyfile /etc/caddy/Caddyfile
COPY --from=frontend-build /build/dist /srv/frontend
