FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8860 SDD_ROOT=/app
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY config ./config
COPY results ./results
RUN useradd --create-home desk && chown -R desk /app
USER desk
EXPOSE 8860
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8860/healthz').status==200 else 1)"
CMD ["sdd", "serve"]
