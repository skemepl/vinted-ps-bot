FROM python:3.11-slim

WORKDIR /app

# Instalacja zależności systemowych dla curl_cffi
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Uruchomienie bota w trybie unbuffered (natychmiastowe logi)
CMD ["python", "-u", "bot.py"]
