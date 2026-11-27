import pytest
from notifier import DiscordNotifier

@pytest.fixture
def notifier():
    return DiscordNotifier("https://discord.com/api/webhooks/12345/mocktoken")

class TestDiscordNotifier:
    def test_is_configured(self):
        valid = DiscordNotifier("https://discord.com/api/webhooks/123/abc")
        invalid = DiscordNotifier("https://example.com/invalid")
        empty = DiscordNotifier("")
        assert valid.is_configured() is True
        assert invalid.is_configured() is False
        assert empty.is_configured() is False

    def test_build_regular_deal_payload(self, notifier):
        payload, ping = notifier.build_deal_payload(
            item_id=555,
            target_name="Action RPG (PS4)",
            title="Action RPG Complete Edition PL",
            price=30.0,
            currency="PLN",
            total_price=34.40,
            service_fee=4.40,
            max_price=45.0,
            steal_price=20.0,
            url="https://vinted.pl/items/555",
            seller="Gamer123",
            seller_feedback_count=25,
            seller_feedback_rep=1.0,
            is_polish_edition=True
        )

        assert ping == ""
        embed = payload["embeds"][0]
        assert "Action RPG (PS4)" in embed["title"]
        assert "POLSKIE WYDANIE" in embed["description"]
        buttons = payload["components"][0]["components"]
        assert len(buttons) == 2
        assert "https://www.vinted.pl/transaction/buy/new?item_id=555" == buttons[0]["url"]
        assert "https://vinted.pl/items/555" == buttons[1]["url"]

    def test_build_steal_payload_pings_everyone(self, notifier):
        payload, ping = notifier.build_deal_payload(
            item_id=777,
            target_name="Action Adventure 2 (PS5)",
            title="Action Adventure 2 PS5 stan igla",
            price=40.0,
            currency="PLN",
            total_price=44.90,
            service_fee=4.90,
            max_price=75.0,
            steal_price=45.0,
            url="https://vinted.pl/items/777",
            is_steal=True
        )

        assert "@everyone" in ping
        assert payload["content"] == ping
        embed = payload["embeds"][0]
        assert "MEGA STEAL" in embed["title"]

    def test_free_shipping_formatting(self, notifier):
        payload, _ = notifier.build_deal_payload(
            item_id=888,
            target_name="SciFi Roguelike (PS5)",
            title="SciFi Roguelike PS5 gra",
            price=35.0,
            currency="PLN",
            total_price=39.65,
            service_fee=4.65,
            max_price=50.0,
            steal_price=25.0,
            url="https://vinted.pl/items/888",
            is_free_shipping=True
        )

        embed = payload["embeds"][0]
        ship_field = [f for f in embed["fields"] if "dostawy" in f["name"].lower()][0]
        assert "ZA DARMO" in ship_field["value"]

    def test_send_deal_network_mock(self, notifier, mocker):
        mock_post = mocker.patch("requests.post")
        mock_post.return_value.status_code = 204

        success = notifier.send_deal(
            item_id=999,
            target_name="Test Game",
            title="Test Game Title",
            price=20.0,
            currency="PLN",
            total_price=23.90,
            service_fee=3.90,
            max_price=30.0,
            steal_price=15.0,
            url="https://vinted.pl/items/999"
        )
        assert success is True
        assert mock_post.called

    def test_send_startup_and_heartbeat(self, notifier, mocker):
        mock_post = mocker.patch("requests.post")
        mock_post.return_value.status_code = 200

        assert notifier.send_startup(targets_count=40, interval=45, has_leaderboard=True) is True
        assert notifier.send_heartbeat(total_scans=100, deals_today=5, targets_count=40, uptime_hours=24.0) is True
