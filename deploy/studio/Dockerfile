# Build only from the generated TMC-Studio-HTTPS/ bundle.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/studio/src MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /opt/studio
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY src ./src
COPY assets ./assets
COPY studio-web/dist ./studio-web/dist
COPY templates ./templates
COPY pyproject.toml LICENSE ./
USER 10001:10001
EXPOSE 8443
ENTRYPOINT ["python", "-m", "tmc_processor.studio", "--online", "--host", "0.0.0.0", "--port", "8443", "--cert", "/run/tls/fullchain.pem", "--key", "/run/tls/privkey.pem"]
