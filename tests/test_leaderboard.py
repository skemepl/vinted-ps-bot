import pytest
from database import Database
from leaderboard import DiscordLeaderboard

@pytest.fixture
def db():
    return Database(":memory:")

@pytest.fixture
def leaderboard(db):
    return DiscordLeaderboard("https://discord.com/api/webhooks/999/token", db)

class TestDiscordLeaderboard:
    def test_is_configured(self, db):
        valid = DiscordLeaderboard("https://discord.com/api/webhooks/1/2", db)
        invalid = DiscordLeaderboard("invalid", db)
        assert valid.is_configured() is True
        assert invalid.is_configured() is False

    def test_build_empty_leaderboard(self, leaderboard):
        payload = leaderboard.build_leaderboard_payload(targets_count=40)
        embed = payload["embeds"][0]
        assert "RANKING OKAZJI" in embed["title"]
        assert "Skaner czuwa 24/7" in embed["description"]

    def test_build_leaderboard_with_deals(self, leaderboard, db):
        db.save_deal(
            item_id=1,
            target_name="Epic Fantasy (PS5)",
            title="Epic Fantasy Standard",
            price=45.0,
            currency="PLN",
            final_price=53.40,
            url="https://vinted.pl/items/1",
            checkout_url="https://vinted.pl/buy/1",
            is_steal=True,
            is_free_shipping=False,
            is_bundle=False,
            discount_pct=40
        )
        payload = leaderboard.build_leaderboard_payload(targets_count=40)
        embed = payload["embeds"][0]
        assert "Epic Fantasy" in embed["description"]
        assert "53.40 zł" in embed["description"]
        assert "KUP TERAZ" in embed["description"]

    def test_update_patch_existing_message(self, leaderboard, db, mocker):
        db.set_state("leaderboard_msg_id", "555123")
        mock_patch = mocker.patch("requests.patch")
        mock_patch.return_value.status_code = 200

        success = leaderboard.update(targets_count=40)
        assert success is True
        assert mock_patch.called
        assert "555123" in mock_patch.call_args[0][0]

    def test_update_creates_new_message_if_none_exists(self, leaderboard, db, mocker):
        mock_post = mocker.patch("requests.post")
        mock_response = mocker.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": "new_msg_999"}
        mock_post.return_value = mock_response

        success = leaderboard.update(targets_count=40)
        assert success is True
        assert db.get_state("leaderboard_msg_id") == "new_msg_999"
