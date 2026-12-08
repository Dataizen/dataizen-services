# Image du service dtz-portraits (générateur de portraits de territoires, phase 1).
# Inclut Chromium pour l'export PDF (impression HTML fidèle, A4 paysage).
FROM python:3.12-slim

# Chromium + polices (Arial -> Liberation Sans) pour un rendu PDF correct.
RUN apt-get update && apt-get install -y --no-install-recommends \
        chromium fonts-liberation fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

ENV PORTRAITS_CHROME=/usr/bin/chromium \
    PORTRAITS_DATA=/data/portraits \
    PORTRAITS_OUT=/tmp/portraits-out \
    PYTHONUNBUFFERED=1

WORKDIR /srv/dtz-portraits
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
