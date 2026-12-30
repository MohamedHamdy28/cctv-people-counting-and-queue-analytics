FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir outputs && chown 10001 outputs
COPY --chown=10001:10001 storeflow storeflow
COPY --chown=10001:10001 configs configs
COPY --chown=10001:10001 web web
USER 10001
EXPOSE 9000
CMD ["python", "-m", "uvicorn", "storeflow.api:app", "--host", "0.0.0.0", "--port", "9000"]
