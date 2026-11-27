#!/usr/bin/env bash
# ==========================================================
# Skrypt automatycznej instalacji bota na Raspberry Pi 4
# ==========================================================
set -e

echo "🚀 Rozpoczynanie konfiguracji bota na Raspberry Pi..."

# 1. Aktualizacja pakietów i instalacja zależności
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv libffi-dev

# 2. Tworzenie środowiska wirtualnego venv
if [ ! -d "venv" ]; then
    echo "📦 Tworzenie środowiska venv..."
    python3 -m venv venv
fi

# 3. Instalacja bibliotek Pythona
echo "⬇️ Instalacja bibliotek Pythona..."
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

# 4. Sprawdzenie pliku config.yaml
if [ ! -f "config.yaml" ]; then
    echo "⚠️ Brak pliku config.yaml! Upewnij się, że plik istnieje."
fi

# 5. Konfiguracja usługi systemd (autostart 24/7)
CURRENT_DIR=$(pwd)
SERVICE_FILE="/etc/systemd/system/vinted-bot.service"

echo "⚙️ Tworzenie usługi systemowej systemd w $SERVICE_FILE..."
sudo bash -c "cat > $SERVICE_FILE" <<EOL
[Unit]
Description=Vinted PS Deal Hunter 24/7
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$CURRENT_DIR
ExecStart=$CURRENT_DIR/venv/bin/python -u bot.py
Restart=always
RestartSec=15

[Install]
WantedBy=multi-user.target
EOL

# 6. Włączenie i uruchomienie usługi
echo "🔄 Przeładowanie systemd i start bota..."
sudo systemctl daemon-reload
sudo systemctl enable vinted-bot
sudo systemctl restart vinted-bot

echo ""
echo "✅ SUKCES! Bot działa teraz 24/7 w tle na Twoim Raspberry Pi!"
echo "📋 Aby sprawdzić logi na żywo, wpisz:"
echo "   sudo journalctl -u vinted-bot -f"
echo "🛑 Aby zatrzymać bota, wpisz:"
echo "   sudo systemctl stop vinted-bot"
