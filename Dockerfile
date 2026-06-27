FROM python:3.12-slim

WORKDIR /app

# System deps for ReportLab and font support
RUN apt-get update && apt-get install -y --no-install-recommends \
        libfreetype6 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /data

ENV DATABASE_PATH=/data/nightcap.db \
    JWT_SECRET=change-me-in-production \
    ALLOWED_ORIGINS=*

EXPOSE 5000

VOLUME ["/data"]

CMD ["python", "-m", "gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "run:app"]
