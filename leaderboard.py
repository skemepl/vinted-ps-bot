import time
import requests
from datetime import datetime
from typing import Optional
from database import Database

class DiscordLeaderboard:
    def __init__(self, webhook_url: Optional[str], db: Database):
        self.webhook_url = webhook_url
        self.db = db

    def is_configured(self) -> bool:
        return bool(self.webhook_url and self.webhook_url.startswith("https://discord.com/api/webhooks/"))

    def build_leaderboard_payload(self, targets_count: int = 0, total_scans: int = 0, deals_found_count: int = 0) -> dict:
        top_deals = self.db.get_top_deals(limit=15)
        now_str = datetime.now().strftime("%H:%M:%S")

        lines = [
            f"> ⏱️ **Ostatnia aktualizacja:** `{now_str}` *(na żywo)*",
            f"> 🟢 **Status bota:** `Czuwanie 24/7` | Monitorowane: **{targets_count} gier** | Wykryte okazje: **{len(top_deals)}**\n",
            "### 🏆 TABLICA NAJWIĘKSZYCH OKAZJI:\n"
        ]

        if not top_deals:
            lines.append("🔍 *Skaner czuwa 24/7 nad rynkiem Vinted. Gdy tylko pojawi się oferta poniżej limitu ceny, trafi na szczyt tej tabeli z bezpośrednim linkiem do zakupu!*")
        else:
            medals = ["🥇", "🥈", "🥉"]
            for idx, deal in enumerate(top_deals):
                rank = medals[idx] if idx < 3 else f"`{idx+1:>2}.`"
                
                # Ikona typu
                if deal.get("is_steal"):
                    icon = "🚨"
                elif deal.get("is_bundle"):
                    icon = "📦"
                else:
                    icon = "💎"

                # Tytuł i linki
                name = deal.get("target_name") or deal.get("title", "Gra PS")
                url = deal.get("url") or "https://www.vinted.pl"
                checkout_url = deal.get("checkout_url") or f"https://www.vinted.pl/transaction/buy/new?item_id={deal.get('item_id')}"
                final_price = deal.get("final_price", 0.0)

                # Dodatki i tagi
                tags = []
                if deal.get("is_free_shipping"):
                    tags.append("dostawa 0 zł 🎉")
                elif deal.get("discount_pct", 0) > 0:
                    tags.append(f"-{deal['discount_pct']}%")

                tag_str = f" *({' • '.join(tags)})*" if tags else ""

                row = f"{rank} {icon} **[{name}]({url})** — **{final_price:.2f} zł** all-in{tag_str} ➔ [⚡ KUP TERAZ]({checkout_url})"
                lines.append(row)

        lines.append("\n---")
        lines.append("💡 *Kliknij w tytuł, aby sprawdzić opis, lub **⚡ KUP TERAZ**, aby od razu przejść do kasy (BLIK / Apple Pay).*")

        embed = {
            "title": "⚡ RANKING OKAZJI VINTED (PS4 / PS5)",
            "description": "\n".join(lines),
            "color": 0xF1C40F, # Złoty
            "footer": {
                "text": "Vinted Deal Hunter • Automatyczna tablica na żywo",
                "icon_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png"
            }
        }

        return {
            "content": "",
            "embeds": [embed]
        }

    def update(self, targets_count: int = 0, total_scans: int = 0, deals_found_count: int = 0) -> bool:
        if not self.is_configured():
            return False

        payload = self.build_leaderboard_payload(targets_count, total_scans, deals_found_count)

        msg_id = self.db.get_state("leaderboard_msg_id")

        try:
            if msg_id:
                # Spróbuj zaktualizować istniejącą wiadomość (PATCH)
                res = requests.patch(f"{self.webhook_url}/messages/{msg_id}", json=payload, timeout=10)
                if res.status_code in (200, 204):
                    return True
                elif res.status_code == 404:
                    # Wiadomość została usunięta ręcznie przez użytkownika - utwórz nową
                    msg_id = None

            if not msg_id:
                # Wyślij nową wiadomość i zapisz jej ID
                res = requests.post(f"{self.webhook_url}?wait=true", json=payload, timeout=10)
                if res.status_code in (200, 201):
                    new_id = res.json().get("id")
                    if new_id:
                        self.db.set_state("leaderboard_msg_id", str(new_id))
                    return True
                else:
                    print(f"⚠️ Błąd wysyłania tablicy na Discord: {res.status_code} - {res.text}")
                    return False
        except Exception as e:
            print(f"⚠️ Błąd podczas aktualizacji rankingu na Discord: {e}")
            return False

        return False
