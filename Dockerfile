# PEEP app image (DEP-01; V.5 "peep-app (API + UI)"). One container: the API also serves the web UI (UI-01a, N-117;
# owner answer Q-2 "Same address"). Stage 1 builds the UI with Node; only the built files enter the final image.
FROM node:22-slim AS ui
WORKDIR /ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ui/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY migrations ./migrations
COPY contracts ./contracts
# the packages shipped with PEEP (S1, partly FIXTURE); published by --prepare (PKG-01)
COPY packages/fixtures ./packages/fixtures
# the ISO 26262 and ASPICE standard packages (WP-05-002-STANDARDS); published by python -m peep.knowledge.standards
COPY packages/standards ./packages/standards
COPY --from=ui /ui/dist ./ui
COPY ui/licenses ./licenses/ui-fonts
ENV PEEP_UI_DIR=/app/ui
RUN pip install -e . && useradd --system --uid 10001 peep
USER peep
EXPOSE 8080
# migrations, peep_app login, identity bootstrap and shipped packages, then the API (bind rule: peep.api.settings)
CMD ["python", "-m", "peep.api", "--prepare"]
