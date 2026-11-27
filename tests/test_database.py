import pytest
from database import Database

@pytest.fixture
def db():
    return Database(":memory:")

class TestDatabase:
    def test_init_and_tables(self, db):
        with db._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [r[0] for r in cursor.fetchall()]
            assert "seen_items" in tables
            assert "active_deals" in tables
            assert "bot_state" in tables

    def test_seen_items_tracking(self, db):
        assert db.is_item_seen(101) is False
        db.mark_item_seen(
            item_id=101,
            title="Action Game PS4",
            price=30.0,
            url="https://vinted.pl/items/101",
            target_name="Action Game (PS4)",
            is_free_shipping=False,
            final_price=39.99
        )
        assert db.is_item_seen(101) is True
        assert db.get_seen_count() == 1

    def test_save_and_rank_deals(self, db):
        db.save_deal(
            item_id=1,
            target_name="Game Alpha",
            title="Game Alpha Standard",
            price=60.0,
            currency="PLN",
            final_price=70.0,
            url="https://vinted.pl/items/1",
            checkout_url="https://vinted.pl/buy/1",
            is_steal=False,
            is_free_shipping=False,
            is_bundle=False,
            discount_pct=30
        )
        db.save_deal(
            item_id=2,
            target_name="Game Beta",
            title="Game Beta Steal",
            price=25.0,
            currency="PLN",
            final_price=32.0,
            url="https://vinted.pl/items/2",
            checkout_url="https://vinted.pl/buy/2",
            is_steal=True,
            is_free_shipping=True,
            is_bundle=False,
            discount_pct=65
        )

        top = db.get_top_deals(limit=10)
        assert len(top) == 2
        assert top[0]["item_id"] == 2
        assert top[0]["is_steal"] == 1
        assert top[1]["item_id"] == 1

    def test_bot_state_key_value(self, db):
        assert db.get_state("leaderboard_msg_id") is None
        db.set_state("leaderboard_msg_id", "123456789")
        assert db.get_state("leaderboard_msg_id") == "123456789"
        db.set_state("leaderboard_msg_id", "987654321")
        assert db.get_state("leaderboard_msg_id") == "987654321"
