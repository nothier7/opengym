FROM node:22-bookworm-slim AS ui
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/index.html ./
COPY web/public ./public
COPY web/src ./src
ARG REHEARSAL=0
RUN VITE_API_BASE_URL=same-origin VITE_REHEARSAL="$REHEARSAL" npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
COPY api/runtime.txt api/
RUN pip install --no-cache-dir -r api/runtime.txt
COPY api ./api
COPY db/migrations ./db/migrations
COPY db/seeds ./db/seeds
COPY --from=ui /web/dist ./web/dist
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "api.container"]
