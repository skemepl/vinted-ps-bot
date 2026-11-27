import pytest
from pathlib import Path
from bot import load_config, extract_item_details, VintedBot
from database import Database

class DummyPhoto:
    def __init__(self, url):
        self.url = url
        self.full_size_url = url

class DummyItem:
    def __init__(self):
        self.url = "/items/12345-game"
        self.photos = [DummyPhoto("https://images.vinted.net/photo1.jpg")]
        self.item_box = {"second_line": "Bardzo dobry"}
        self.user = {"id": 42, "login": "SuperSeller"}
        self.total_item_price = {"amount": "55.50"}
        self.service_fee = {"amount": "4.50"}

class TestBotUtilities:
    def test_extract_item_details(self):
        item = DummyItem()
        details = extract_item_details(item)
        assert details["url"] == "https://www.vinted.pl/items/12345-game"
        assert details["image_url"] == "https://images.vinted.net/photo1.jpg"
        assert details["condition"] == "Bardzo dobry"
        assert details["seller"] == "SuperSeller"
        assert details["user_id"] == 42
        assert details["total_price"] == 55.50
        assert details["service_fee"] == 4.50

    def test_load_config_example_fallback(self, tmp_path):
        cfg = load_config()
        assert "targets" in cfg
        assert "shipping" in cfg
        assert len(cfg["targets"]) > 0

    def test_vinted_bot_dependency_injection(self, mocker):
        config = {
            "targets": [{"name": "Test", "query": "Test", "max_price": 50}],
            "shipping": {"domestic_min": 6.0, "domestic_max": 9.0},
            "check_interval_seconds": 30,
            "request_delay_seconds": 1.0
        }
        db = Database(":memory:")
        mock_scraper = mocker.MagicMock()
        mock_notifier = mocker.MagicMock()
        mock_leaderboard = mocker.MagicMock()

        bot = VintedBot(
            config=config,
            db=db,
            scraper=mock_scraper,
            notifier=mock_notifier,
            leaderboard=mock_leaderboard
        )

        assert bot.db == db
        assert bot.scraper == mock_scraper
        assert bot.notifier == mock_notifier
        assert bot.leaderboard == mock_leaderboard
        assert bot.check_interval == 30

    def test_fetch_seller_info_caching(self, mocker):
        config = {"targets": [], "shipping": {}}
        db = Database(":memory:")
        mock_scraper = mocker.MagicMock()
        mock_res = mocker.MagicMock()
        mock_res.user = {
            "country_code": "PL",
            "country_title": "Polska",
            "city": "Warszawa",
            "feedback_count": 50,
            "feedback_reputation": 0.98
        }
        mock_scraper.curl.return_value = mock_res

        bot = VintedBot(config=config, db=db, scraper=mock_scraper)
        info1 = bot.fetch_seller_info(100)
        assert info1["city"] == "Warszawa"
        assert info1["feedback_count"] == 50

        # Second call should use cache without invoking curl
        info2 = bot.fetch_seller_info(100)
        assert info2 == info1
        assert mock_scraper.curl.call_count == 1
