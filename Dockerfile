# PEEP app image (DEP-01; V.5 "peep-app (API + UI)"). The UI is added by UI-01.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY migrations ./migrations
COPY contracts ./contracts
RUN pip install -e . && useradd --system --uid 10001 peep
USER peep
EXPOSE 8080
# migrations, peep_app login and identity bootstrap, then the API (bind rule: peep.api.settings)
CMD ["python", "-m", "peep.api", "--prepare"]
