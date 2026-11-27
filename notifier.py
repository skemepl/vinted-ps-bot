import requests
from datetime import datetime
from typing import Optional, Dict, Any

COUNTRY_FLAGS = {
    "PL": "🇵🇱 Polska",
    "SE": "🇸🇪 Szwecja",
    "LT": "🇱🇹 Litwa",
    "CZ": "🇨🇿 Czechy",
    "SK": "🇸🇰 Słowacja",
    "HU": "🇭🇺 Węgry",
    "RO": "🇷🇴 Rumunia",
    "LV": "🇱🇻 Łotwa",
    "EE": "🇪🇪 Estonia",
    "DE": "🇩🇪 Niemcy",
    "FR": "🇫🇷 Francja",
    "IT": "🇮🇹 Włochy",
    "ES": "🇪🇸 Hiszpania",
    "HR": "🇭🇷 Chorwacja",
}

class DiscordNotifier:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def is_configured(self) -> bool:
        return bool(self.webhook_url and self.webhook_url.strip().startswith("https://discord.com/api/webhooks/"))

    def build_deal_payload(
        self,
        item_id: int,
        target_name: str,
        title: str,
        price: float,
        currency: str,
        total_price: Optional[float],
        service_fee: Optional[float],
        max_price: float,
        steal_price: Optional[float],
        url: str,
        image_url: Optional[str] = None,
        condition: Optional[str] = None,
        seller: Optional[str] = None,
        seller_country_code: str = "PL",
        seller_country_title: str = "Polska",
        seller_city: Optional[str] = None,
        seller_feedback_count: int = 0,
        seller_feedback_rep: float = 1.0,
        is_free_shipping: bool = False,
        is_steal: bool = False,
        is_polish_edition: bool = False,
        is_bundle: bool = False,
        domestic_min: float = 6.49,
        domestic_max: float = 9.99,
        international_min: float = 15.00,
        international_max: float = 22.00
    ) -> bool:
        is_domestic = (seller_country_code.upper() == "PL")
        flag_str = COUNTRY_FLAGS.get(seller_country_code.upper(), f"🏳️ {seller_country_title}")

        # Bezpośredni URL do kasy / natychmiastowego zakupu
        checkout_url = f"https://www.vinted.pl/transaction/buy/new?item_id={item_id}"

        # 1. Koszty dostawy
        if is_free_shipping:
            ship_min = 0.0
            ship_max = 0.0
            ship_label = "🎁 **0.00 PLN (100% zwrotu za dostawę - ZA DARMO!)**"
        else:
            if is_domestic:
                ship_min = domestic_min
                ship_max = domestic_max
                ship_label = f"📦 Krajowa: od **{ship_min:.2f} do {ship_max:.2f} {currency}** (Orlen/DPD/InPost)"
            else:
                ship_min = international_min
                ship_max = international_max
                ship_label = f"🌍 Zagraniczna ({flag_str}): od **{ship_min:.2f} do {ship_max:.2f} {currency}**"

        # 2. Ceny ostateczne
        fee = service_fee if service_fee is not None else round(2.90 + (price * 0.05), 2)
        price_with_protection = total_price if total_price is not None else round(price + fee, 2)
        final_min = round(price_with_protection + ship_min, 2)
        final_max = round(price_with_protection + ship_max, 2)

        # 3. Trust Score / Reputacja sprzedawcy
        if seller_feedback_count > 0:
            stars = "⭐" * min(5, max(1, int(round(seller_feedback_rep * 5))))
            pct = int(seller_feedback_rep * 100)
            trust_label = f"{stars} **{pct}%** ({seller_feedback_count} opinii)"
        else:
            trust_label = "⚠️ **Nowe konto (0 opinii)** • Kupuj z ochroną"

        # 4. Styl powiadomienia
        content_ping = ""
        badge_lines = []

        if is_bundle:
            embed_title = f"📦 [PAKIET / ZESTAW GIER] {target_name}"
            embed_color = 0x9B59B6  # Fiolet
            badge_lines.append("📦 **ZESTAW GIER W ATRAKCYJNEJ CENIE!**")
        elif is_steal and is_free_shipping:
            embed_title = f"💥 [MEGA STEAL + DARMOWA DOSTAWA] {target_name}!"
            embed_color = 0xFF00AA  # Neonowa fuksja
            badge_lines.append("🚨 **KRADZIEŻ W BIAŁY DZIEŃ + 100% ZWROTU ZA DOSTAWĘ! BIERZ NATYCHMIAST!** 🚨")
            content_ping = "@everyone 🚨 **MEGA STEAL + DARMOWA WYSYŁKA!**"
        elif is_steal:
            embed_title = f"🚨 [MEGA STEAL / KRADZIEŻ W BIAŁY DZIEŃ] {target_name}!"
            embed_color = 0xFF0033  # Czerwony neon
            badge_lines.append("🚨 **CENA PONIŻEJ 50-70% WARTOŚCI RYNKOWEJ! KUPUJ ZANIM KTOŚ CIĘ UPRZEDZI!** 🚨")
            content_ping = "@everyone 🚨 **NOWY MEGA STEAL WYKRYTY!**"
        elif is_free_shipping:
            embed_title = f"🔥 [PODWÓJNA SUPER OKAZJA] {target_name}"
            embed_color = 0xF1C40F  # Złoto
            badge_lines.append("⭐ **100% ZWROTU ZA DOSTAWĘ U TEGO SPRZEDAWCY (DOSTAWA ZA DARMO)!** ⭐")
        else:
            if is_domestic:
                embed_title = f"🎮 [DOBRA OKAZJA] {target_name}"
                embed_color = 0x0070D1  # PlayStation Blue
            else:
                embed_title = f"🌍 [OKAZJA ZAGRANICA] {target_name}"
                embed_color = 0xE67E22  # Pomarańczowy dla zagranicy

        if is_polish_edition:
            badge_lines.append("🇵🇱 **POLSKIE WYDANIE (DUBBING / NAPISY PL)**")

        location_str = flag_str + (f" ({seller_city})" if seller_city else "")

        if not self.is_configured():
            tag = "[STEAL]" if is_steal else "[OKAZJA]"
            print(f"{tag} {target_name}: '{title}' | Cena: {price} {currency} | Ostatecznie: ~{final_min} - {final_max} {currency} ({url})")
            return False

        fields = [
            {"name": "💰 Cena gry", "value": f"**{price:.2f} {currency}**" + (" 🔥 **[STEAL]**" if is_steal else ""), "inline": True},
            {"name": "🛡️ Ochrona kupujących", "value": f"{fee:.2f} {currency}", "inline": True},
            {"name": "📍 Lokalizacja", "value": location_str, "inline": True},
            {"name": "🚚 Koszt dostawy", "value": ship_label, "inline": False},
        ]

        if is_free_shipping:
            fields.append({
                "name": "💳 CENA OSTATECZNA (Z darmową dostawą)",
                "value": f"🔥 **{final_min:.2f} {currency}** *(Wysyłka 100% za darmo!)*",
                "inline": False
            })
        else:
            fields.append({
                "name": "💳 CENA OSTATECZNA (Gra + Ochrona + Dostawa)",
                "value": f"👉 od **{final_min:.2f}** do **{final_max:.2f} {currency}**",
                "inline": False
            })

        if steal_price:
            fields.append({"name": "🎯 Progi", "value": f"Okazja: `{max_price:.0f} zł` | Steal: `≤ {steal_price:.0f} zł`", "inline": True})
        else:
            fields.append({"name": "🎯 Twój limit", "value": f"{max_price:.2f} {currency}", "inline": True})

        savings = max_price - price
        if savings > 0:
            extra_shipping_save = (international_min if not is_domestic else domestic_min) if is_free_shipping else 0.0
            total_savings = savings + extra_shipping_save
            fields.append({
                "name": "💵 Oszczędność",
                "value": f"min. **{total_savings:.2f} {currency}**!" + (" (w tym darmowa wysyłka)" if is_free_shipping else ""),
                "inline": True
            })

        fields.append({"name": "👤 Sprzedawca & Opinie", "value": f"{seller or 'Nieznany'} • {trust_label}", "inline": False})

        if condition:
            fields.append({"name": "💿 Stan", "value": condition, "inline": True})

        desc_prefix = "\n".join(badge_lines) + ("\n\n" if badge_lines else "")
        description = desc_prefix + f"**[{title}]({url})**"
        if not is_domestic and not is_free_shipping:
            description += f"\n*⚠️ Wysyłka z zagranicy ({flag_str}) – dostawa ok. {international_min:.0f}-{international_max:.0f} zł.*"

        embed = {
            "title": embed_title,
            "description": description,
            "url": url,
            "color": embed_color,
            "fields": fields,
            "footer": {
                "text": "Vinted Deal Hunter • Błyskawiczny Zakup & Anty-Scam"
            },
            "timestamp": datetime.utcnow().isoformat()
        }

        if image_url:
            embed["image"] = {"url": image_url}

        # Komponenty przycisków (Direct Checkout + Strona ogłoszenia)
        components = [
            {
                "type": 1,
                "components": [
                    {
                        "type": 2,
                        "style": 5, # Link button
                        "label": "⚡ KUP TERAZ (Błyskawiczny zakup)",
                        "url": checkout_url
                    },
                    {
                        "type": 2,
                        "style": 5,
                        "label": "👀 Zobacz ofertę",
                        "url": url
                    }
                ]
            }
        ]

        payload = {
            "username": "Vinted PS Deal Hunter",
            "avatar_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png",
            "embeds": [embed],
            "components": components
        }
        if content_ping:
            payload["content"] = content_ping

        return payload, content_ping

    def send_deal(
        self,
        item_id: int,
        target_name: str,
        title: str,
        price: float,
        currency: str,
        total_price: Optional[float],
        service_fee: Optional[float],
        max_price: float,
        steal_price: Optional[float],
        url: str,
        image_url: Optional[str] = None,
        condition: Optional[str] = None,
        seller: Optional[str] = None,
        seller_country_code: str = "PL",
        seller_country_title: str = "Polska",
        seller_city: Optional[str] = None,
        seller_feedback_count: int = 0,
        seller_feedback_rep: float = 1.0,
        is_free_shipping: bool = False,
        is_steal: bool = False,
        is_polish_edition: bool = False,
        is_bundle: bool = False,
        domestic_min: float = 6.49,
        domestic_max: float = 9.99,
        international_min: float = 15.00,
        international_max: float = 22.00
    ) -> bool:
        if not self.is_configured():
            return False

        payload, _ = self.build_deal_payload(
            item_id=item_id,
            target_name=target_name,
            title=title,
            price=price,
            currency=currency,
            total_price=total_price,
            service_fee=service_fee,
            max_price=max_price,
            steal_price=steal_price,
            url=url,
            image_url=image_url,
            condition=condition,
            seller=seller,
            seller_country_code=seller_country_code,
            seller_country_title=seller_country_title,
            seller_city=seller_city,
            seller_feedback_count=seller_feedback_count,
            seller_feedback_rep=seller_feedback_rep,
            is_free_shipping=is_free_shipping,
            is_steal=is_steal,
            is_polish_edition=is_polish_edition,
            is_bundle=is_bundle,
            domestic_min=domestic_min,
            domestic_max=domestic_max,
            international_min=international_min,
            international_max=international_max
        )

        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            return resp.status_code in (200, 204)
        except Exception as e:
            print(f"[BŁĄD DISCORD]: {e}")
            return False

    def send_heartbeat(self, total_scans: int, deals_today: int, targets_count: int, uptime_hours: float) -> bool:
        """Wysyła codzienny raport żywotności bota"""
        if not self.is_configured():
            return False

        embed = {
            "title": "💓 Raport Działania Bota (24h Heartbeat)",
            "description": "🤖 **Vinted PS Deal Hunter działa stabilnie i bez przerw!**",
            "color": 0x2ECC71, # Zielony
            "fields": [
                {"name": "🎯 Monitorowane gry", "value": f"**{targets_count} tytułów**", "inline": True},
                {"name": "🔄 Wykonane cykle", "value": f"**{total_scans} skanów**", "inline": True},
                {"name": "🎉 Znalezione okazje", "value": f"**{deals_today} ofert**", "inline": True},
                {"name": "⏱️ Czas pracy", "value": f"**{uptime_hours:.1f} godzin**", "inline": True},
            ],
            "footer": {"text": "Vinted Deal Hunter • Status Systemu"},
            "timestamp": datetime.utcnow().isoformat()
        }

        payload = {
            "username": "Vinted PS Deal Hunter",
            "avatar_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png",
            "embeds": [embed]
        }
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            return resp.status_code in (200, 204)
        except Exception:
            return False

    def send_startup(self, targets_count: int, interval: int, has_leaderboard: bool = False) -> bool:
        """Wysyła powiadomienie o pomyślnym uruchomieniu bota na Discord"""
        if not self.is_configured():
            return False

        embed = {
            "title": "🚀 Vinted PS Deal Hunter Został Uruchomiony!",
            "description": "🟢 **Bot pomyślnie wystartował i aktywnie czuwa nad rynkiem Vinted 24/7!**",
            "color": 0x2ECC71,
            "fields": [
                {"name": "🎯 Monitorowane pozycje", "value": f"**{targets_count} gier + Pakiety** (PS4 / PS5)", "inline": True},
                {"name": "⏱️ Cykl skanowania", "value": f"co **~{interval} sekund**", "inline": True},
                {"name": "⚡ Błyskawiczny zakup", "value": "Przycisk **KUP TERAZ** (omija opis, kieruje do BLIK)", "inline": False},
                {"name": "📊 Tablica Live Leaderboard", "value": "Aktywna na dedykowanym kanale" if has_leaderboard else "Wyłączona", "inline": False}
            ],
            "footer": {
                "text": "System czuwania Vinted • Gotowy do łapania okazji",
                "icon_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png"
            },
            "timestamp": datetime.utcnow().isoformat()
        }

        payload = {
            "username": "Vinted PS Deal Hunter",
            "avatar_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png",
            "embeds": [embed]
        }
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            return resp.status_code in (200, 204)
        except Exception:
            return False

    def send_test_message(self) -> bool:
        if not self.is_configured():
            return False
        payload = {
            "username": "Vinted PS Deal Hunter",
            "avatar_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/PlayStation_logo.svg/512px-PlayStation_logo.svg.png",
            "content": "✅ **Wszystkie super-funkcje aktywne!**\n⚡ Błyskawiczny zakup • 🛡️ Anty-Scam & Opinie • 🇵🇱 Wydania PL • 📦 Pakiety gier • 💓 Codzienny raport"
        }
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            return resp.status_code in (200, 204)
        except Exception:
            return False
