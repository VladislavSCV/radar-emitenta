FROM python:3.12-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml run.py ./
COPY src ./src
COPY ui ./ui
COPY certs ./certs
RUN pip install --no-cache-dir 'psycopg[binary]>=3.2'
ENV PYTHONPATH=/app/src
EXPOSE 8780
CMD ["python", "run.py", "serve", "--host", "0.0.0.0", "--port", "8780"]
