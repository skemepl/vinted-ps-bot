import os
import sys
import time
import random
import argparse
from pathlib import Path
from typing import Optional, Any
import yaml

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from vinted_scraper import VintedScraper

from database import Database
from notifier import DiscordNotifier
from leaderboard import DiscordLeaderboard
from filters import is_matching_deal, check_free_shipping, check_polish_edition

CONFIG_FILE = Path(__file__).parent / "config.yaml"
EXAMPLE_CONFIG_FILE = Path(__file__).parent / "config.example.yaml"

def load_config(config_path: Optional[Path | str] = None) -> dict:
    target_path = Path(config_path) if config_path else CONFIG_FILE
    if not target_path.exists():
        if EXAMPLE_CONFIG_FILE.exists():
            with open(EXAMPLE_CONFIG_FILE, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        raise FileNotFoundError(f"Nie znaleziono pliku konfiguracyjnego {target_path}")
    with open(target_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def extract_item_details(item):
    url = getattr(item, "url", "")
    if url and not url.startswith("http"):
        url = f"https://www.vinted.pl{url}"

    image_url = None
    photos = getattr(item, "photos", [])
    if photos and len(photos) > 0:
        first_photo = photos[0]
        image_url = getattr(first_photo, "url", None) or getattr(first_photo, "full_size_url", None)
    
    if not image_url and hasattr(item, "photo") and isinstance(item.photo, dict):
        image_url = item.photo.get("full_size_url") or item.photo.get("url")

    condition = None
    item_box = getattr(item, "item_box", None)
    if isinstance(item_box, dict):
        condition = item_box.get("second_line")
    elif getattr(item, "status", None):
        condition = item.status

    seller = None
    user_id = None
    user_obj = getattr(item, "user", None)
    if user_obj:
        if isinstance(user_obj, dict):
            seller = user_obj.get("login")
            user_id = user_obj.get("id")
        else:
            seller = getattr(user_obj, "login", None)
            user_id = getattr(user_obj, "id", None)

    total_price = getattr(item, "total_item_price", None)
    if isinstance(total_price, dict):
        try:
            total_price = float(total_price.get("amount", 0))
        except (ValueError, TypeError):
            total_price = None
    elif isinstance(total_price, (int, float)):
        total_price = float(total_price)
    else:
        total_price = None

    service_fee = getattr(item, "service_fee", None)
    if isinstance(service_fee, dict):
        try:
            service_fee = float(service_fee.get("amount", 0))
        except (ValueError, TypeError):
            service_fee = None
    elif isinstance(service_fee, (int, float)):
        service_fee = float(service_fee)
    else:
        service_fee = None

    return {
        "url": url,
        "image_url": image_url,
        "condition": condition,
        "seller": seller,
        "user_id": user_id,
        "total_price": total_price,
        "service_fee": service_fee
    }

class VintedBot:
    def __init__(
        self,
        config: dict,
        db: Optional[Database] = None,
        scraper: Optional[Any] = None,
        notifier: Optional[DiscordNotifier] = None,
        leaderboard: Optional[DiscordLeaderboard] = None,
    ):
        self.config = config
        self.db = db if db is not None else Database()

        webhook_url = os.environ.get("DISCORD_WEBHOOK_URL") or config.get("discord_webhook_url", "")
        leaderboard_url = os.environ.get("DISCORD_LEADERBOARD_WEBHOOK_URL") or config.get("discord_leaderboard_webhook_url", "")

        self.notifier = notifier if notifier is not None else DiscordNotifier(webhook_url)
        self.leaderboard = leaderboard if leaderboard is not None else DiscordLeaderboard(leaderboard_url, self.db)
        self.scraper = scraper if scraper is not None else VintedScraper("https://www.vinted.pl")
        self.targets = config.get("targets", [])
        self.global_excludes = config.get("global_exclude_keywords", [])
        self.check_interval = int(config.get("check_interval_seconds") if config.get("check_interval_seconds") is not None else (os.environ.get("CHECK_INTERVAL_SECONDS") or 40))
        self.request_delay = float(config.get("request_delay_seconds") if config.get("request_delay_seconds") is not None else (os.environ.get("REQUEST_DELAY_SECONDS") or 2.0))

        shipping_cfg = config.get("shipping", {})
        self.domestic_min = float(shipping_cfg.get("domestic_min", 6.49))
        self.domestic_max = float(shipping_cfg.get("domestic_max", 9.99))
        self.international_min = float(shipping_cfg.get("international_min", 15.00))
        self.international_max = float(shipping_cfg.get("international_max", 22.00))
        env_poland_only = os.environ.get("POLAND_ONLY")
        if env_poland_only is not None:
            self.poland_only = env_poland_only.strip().lower() in ("true", "1", "yes")
        else:
            self.poland_only = bool(shipping_cfg.get("poland_only", False))

        notif_cfg = config.get("notifications", {})
        self.send_heartbeat_enabled = bool(notif_cfg.get("send_daily_heartbeat", True))

        self.seller_cache = {}
        self.total_scans = 0
        self.deals_found_count = 0
        self.start_time = time.time()
        self.last_heartbeat_time = time.time()

    def fetch_seller_info(self, user_id: int) -> dict:
        if not user_id:
            return {"country_code": "PL", "country_title": "Polska", "city": None, "feedback_count": 0, "feedback_rep": 1.0}
        
        if user_id in self.seller_cache:
            return self.seller_cache[user_id]

        try:
            res = self.scraper.curl(f"https://www.vinted.pl/api/v2/users/{user_id}", api_endpoint=True)
            u_info = getattr(res, "user", {}) or getattr(res, "json_data", {}).get("user", {})
            country_code = u_info.get("country_code") or u_info.get("country_iso_code") or "PL"
            country_title = u_info.get("country_title") or "Polska"
            city = u_info.get("city")
            feedback_count = u_info.get("feedback_count", 0)
            feedback_rep = float(u_info.get("feedback_reputation", 1.0))
            info = {
                "country_code": country_code.upper(),
                "country_title": country_title,
                "city": city,
                "feedback_count": feedback_count,
                "feedback_rep": feedback_rep
            }
            self.seller_cache[user_id] = info
            return info
        except Exception:
            return {"country_code": "PL", "country_title": "Polska", "city": None, "feedback_count": 0, "feedback_rep": 1.0}

    def scan_target(self, target: dict):
        name = target.get("name", "Gra")
        query = target.get("query", "")
        max_price = target.get("max_price", 999.0)
        steal_price = target.get("steal_price")
        is_bundle = target.get("is_bundle", False)

        steal_label = f" | Steal: ≤ {steal_price} zł" if steal_price else ""
        print(f"\n🔍 Sprawdzanie: '{name}' (zapytanie: '{query}', limit: {max_price} zł{steal_label})...")

        params = {
            "search_text": query,
            "order": "newest_first",
            "per_page": 20
        }

        try:
            items = self.scraper.search(params)
        except Exception as e:
            print(f"⚠️ Błąd podczas odpytywania Vinted dla '{query}': {e}")
            try:
                self.scraper = VintedScraper("https://www.vinted.pl")
            except Exception:
                pass
            return

        deals_found = 0
        for item in items:
            item_id = getattr(item, "id", None)
            if not item_id:
                continue

            if self.db.is_item_seen(item_id):
                continue

            if is_matching_deal(item, target, self.global_excludes):
                details = extract_item_details(item)
                title = getattr(item, "title", "Brak tytułu")
                price = float(getattr(item, "price", 0.0))
                currency = getattr(item, "currency", "PLN")
                is_free_shipping = check_free_shipping(item)
                is_polish_edition = check_polish_edition(title)

                is_steal = (steal_price is not None and price <= float(steal_price))

                seller_info = self.fetch_seller_info(details["user_id"])
                country_code = seller_info.get("country_code", "PL")
                country_title = seller_info.get("country_title", "Polska")
                city = seller_info.get("city")
                feedback_count = seller_info.get("feedback_count", 0)
                feedback_rep = seller_info.get("feedback_rep", 1.0)
                is_domestic = (country_code == "PL")

                if self.poland_only and not is_domestic:
                    self.db.mark_item_seen(item_id, title, price, "", name)
                    continue

                fee = details["service_fee"] if details["service_fee"] is not None else round(2.90 + (price * 0.05), 2)
                price_with_protection = details["total_price"] if details["total_price"] is not None else round(price + fee, 2)

                if is_steal:
                    print(f"  🚨 [MEGA STEAL] {title} - {price} {currency} (limit steal: {steal_price} zł)!")
                elif is_bundle:
                    print(f"  📦 [ZESTAW GIER] {title} - {price} {currency}")
                elif is_free_shipping:
                    print(f"  🔥 [PODWÓJNA OKAZJA] {title} - {price} {currency} (darmowa dostawa!)")
                else:
                    print(f"  🎉 [DOBRA OKAZJA] {title} - {price} {currency} (limit: {max_price} zł)")

                self.db.mark_item_seen(
                    item_id=item_id,
                    title=title,
                    price=price,
                    url=details["url"],
                    target_name=name,
                    is_free_shipping=is_free_shipping,
                    final_price=price_with_protection
                )

                # Zapis do tablicy najlepszych okazji (Live Leaderboard)
                ship_cost = 0.0 if is_free_shipping else (self.domestic_min if is_domestic else self.international_min)
                final_all_in = round(price_with_protection + ship_cost, 2)
                discount_pct = int(round(max(0.0, (max_price - price) / max_price) * 100)) if max_price > 0 else 0
                checkout_url = f"https://www.vinted.pl/transaction/buy/new?item_id={item_id}"

                self.db.save_deal(
                    item_id=item_id,
                    target_name=name,
                    title=title,
                    price=price,
                    currency=currency,
                    final_price=final_all_in,
                    url=details["url"],
                    checkout_url=checkout_url,
                    is_steal=is_steal,
                    is_free_shipping=is_free_shipping,
                    is_bundle=is_bundle,
                    discount_pct=discount_pct
                )
                self.leaderboard.update(len(self.targets), self.total_scans, self.deals_found_count)

                self.notifier.send_deal(
                    item_id=item_id,
                    target_name=name,
                    title=title,
                    price=price,
                    currency=currency,
                    total_price=details["total_price"],
                    service_fee=details["service_fee"],
                    max_price=max_price,
                    steal_price=steal_price,
                    url=details["url"],
                    image_url=details["image_url"],
                    condition=details["condition"],
                    seller=details["seller"],
                    seller_country_code=country_code,
                    seller_country_title=country_title,
                    seller_city=city,
                    seller_feedback_count=feedback_count,
                    seller_feedback_rep=feedback_rep,
                    is_free_shipping=is_free_shipping,
                    is_steal=is_steal,
                    is_polish_edition=is_polish_edition,
                    is_bundle=is_bundle,
                    domestic_min=self.domestic_min,
                    domestic_max=self.domestic_max,
                    international_min=self.international_min,
                    international_max=self.international_max
                )
                deals_found += 1
                self.deals_found_count += 1
            else:
                self.db.mark_item_seen(
                    item_id=item_id,
                    title=getattr(item, "title", ""),
                    price=float(getattr(item, "price", 0.0)),
                    url="",
                    target_name=name
                )

        if deals_found == 0:
            print(f"  Brak nowych ofert poniżej limitu.")

    def run_once(self):
        print(f"Rozpoczynanie cyklu skanowania ({len(self.targets)} gier na liście)...")
        for target in self.targets:
            self.scan_target(target)
            time.sleep(self.request_delay + random.uniform(0.3, 0.8))
        self.total_scans += 1
        print("\n✅ Cykl skanowania zakończony.")

        # Aktualizacja tablicy na żywo (odświeżenie znacznika czasu i statusu)
        self.leaderboard.update(len(self.targets), self.total_scans, self.deals_found_count)

        # Sprawdzenie wysyłki codziennego Heartbeata (co 24h)
        if self.send_heartbeat_enabled and (time.time() - self.last_heartbeat_time >= 86400):
            uptime_hours = (time.time() - self.start_time) / 3600.0
            self.notifier.send_heartbeat(
                total_scans=self.total_scans,
                deals_today=self.deals_found_count,
                targets_count=len(self.targets),
                uptime_hours=uptime_hours
            )
            self.last_heartbeat_time = time.time()
            self.deals_found_count = 0

    def run_loop(self):
        print("=" * 65)
        print("🎮 VINTED PS4 / PS5 DEAL HUNTER - WERSJA PRO")
        print(f"🎯 Liczba monitorowanych tytułów: {len(self.targets)}")
        print(f"⏱️ Odstęp między cyklami: {self.check_interval} sekund")
        print("⚡ Bezpośredni zakup (Direct Checkout): AKTYWNY")
        print("🛡️ Trust Score i oceny sprzedawców: AKTYWNY")
        print("📦 Monitor pakietów/zestawów gier: AKTYWNY")
        print("🚨 Alert MEGA STEAL (@everyone push): AKTYWNY")
        print("🇵🇱 Detektor wydań polskich (Dub/PL): AKTYWNY")
        if self.notifier.is_configured():
            print("🔔 Discord Webhook (Kanał powiadomień): AKTYWNY")
        if self.leaderboard.is_configured():
            print("📊 Discord Webhook (Tablica na żywo): AKTYWNA")
        print("=" * 65)

        # Wysłanie powiadomienia startowego na Discord
        if self.notifier.is_configured():
            self.notifier.send_startup(
                targets_count=len(self.targets),
                interval=self.check_interval,
                has_leaderboard=self.leaderboard.is_configured()
            )

        try:
            while True:
                self.run_once()
                sleep_time = self.check_interval + random.uniform(-3.0, 5.0)
                sleep_time = max(15.0, sleep_time)
                print(f"\n⏳ Kolejne sprawdzenie za {int(sleep_time)} sekund... (Ctrl+C, aby zatrzymać)")
                time.sleep(sleep_time)
        except KeyboardInterrupt:
            print("\n🛑 Zatrzymano bota.")

def main():
    parser = argparse.ArgumentParser(description="Bot do wyszukiwania okazji na gry PS4/PS5 na Vinted PRO")
    parser.add_argument("--test-webhook", action="store_true", help="Wyślij testową wiadomość na Discord Webhook")
    parser.add_argument("--once", action="store_true", help="Wykonaj tylko jedno sprawdzenie i zakończ")
    args = parser.parse_args()

    config = load_config()

    if args.test_webhook:
        notifier = DiscordNotifier(config.get("discord_webhook_url", ""))
        if notifier.send_test_message():
            print("✅ Wiadomość testowa wysłana!")
        else:
            print("❌ Błąd testu webhooka.")
        sys.exit(0)

    bot = VintedBot(config)
    if args.once:
        bot.run_once()
    else:
        bot.run_loop()

if __name__ == "__main__":
    main()
