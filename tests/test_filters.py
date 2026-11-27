import pytest
from filters import (
    clean_and_normalize,
    is_word_similar,
    check_polish_edition,
    check_free_shipping,
    is_matching_deal,
)

class MockItem:
    def __init__(self, title, price=0.0, json_data=None, item_box=None):
        self.title = title
        self.price = price
        self.json_data = json_data or {}
        self.item_box = item_box or {}


class TestCleanAndNormalize:
    def test_separates_digits_and_letters(self):
        assert clean_and_normalize("game2") == "game 2"

    def test_replaces_aliases(self):
        assert clean_and_normalize("gow") == "god of war"
        assert clean_and_normalize("rdr2") == "red dead redemption 2"
        assert clean_and_normalize("tlou1") == "the last of us 1"
        assert clean_and_normalize("cb2077") == "cyberpunk 2077"

    def test_standardizes_platform_tokens(self):
        assert clean_and_normalize("PlayStation 5") == "ps5"
        assert clean_and_normalize("ps 5") == "ps5"
        assert clean_and_normalize("PlayStation 4") == "ps4"
        assert clean_and_normalize("ps 4") == "ps4"

    def test_empty_string(self):
        assert clean_and_normalize("") == ""
        assert clean_and_normalize(None) == ""


class TestWordSimilar:
    def test_exact_match(self):
        assert is_word_similar("adventure", ["adventure", "game"]) is True

    def test_similarity_ratio(self):
        assert is_word_similar("cyberpunk", ["cyberpank"]) is True
        assert is_word_similar("fantasy", ["racing"]) is False


class TestPolishEdition:
    def test_detects_polish_keywords(self):
        assert check_polish_edition("Gra Edycja PL Dubbing") is True
        assert check_polish_edition("Gra po polsku z napisami pl") is True
        assert check_polish_edition("Polska wersja językowa") is True

    def test_rejects_foreign_editions(self):
        assert check_polish_edition("English version only") is False
        assert check_polish_edition(None) is False


class TestFreeShipping:
    def test_first_time_seller_promo(self):
        item = MockItem("Title", 50.0, json_data={"show_1st_time_seller_discount": True})
        assert check_free_shipping(item) is True

    def test_free_shipping_in_title(self):
        item = MockItem("Gra PS5 100% zwrot za dostawe", 50.0)
        assert check_free_shipping(item) is True

    def test_regular_shipping(self):
        item = MockItem("Standard item", 50.0)
        assert check_free_shipping(item) is False


class TestMatchingDeal:
    @pytest.fixture
    def target(self):
        return {
            "name": "Action Hero 2 (PS5)",
            "query": "Action Hero 2 PS5",
            "max_price": 75.0,
            "steal_price": 45.0,
            "min_price": 20.0,
        }

    @pytest.fixture
    def global_excludes(self):
        return ["puste pudełko", "steelbook bez płyty", "kod", "t-shirt", "stojak"]

    def test_matches_valid_deal(self, target, global_excludes):
        item = MockItem("Action Hero 2 PS5", 65.0)
        assert is_matching_deal(item, target, global_excludes) is True

    def test_rejects_price_above_max(self, target, global_excludes):
        item = MockItem("Action Hero 2 PS5", 85.0)
        assert is_matching_deal(item, target, global_excludes) is False

    def test_rejects_price_below_min(self, target, global_excludes):
        item = MockItem("Action Hero 2 PS5", 10.0)
        assert is_matching_deal(item, target, global_excludes) is False

    def test_rejects_global_excludes(self, target, global_excludes):
        item = MockItem("Action Hero 2 PS5 puste pudełko bez gry", 35.0)
        assert is_matching_deal(item, target, global_excludes) is False

        item_cloth = MockItem("T-shirt Action Hero 2 PS5 rozmiar M", 35.0)
        assert is_matching_deal(item_cloth, target, global_excludes) is False

    def test_rejects_competing_platforms(self, target, global_excludes):
        item = MockItem("Action Hero 2 Xbox Series X", 50.0)
        assert is_matching_deal(item, target, global_excludes) is False

    def test_rejects_wrong_installment_digits(self, target, global_excludes):
        item = MockItem("Action Hero 1 PS5", 40.0)
        assert is_matching_deal(item, target, global_excludes) is False

    def test_bundle_matching(self, global_excludes):
        bundle_target = {
            "name": "Pakiet / Zestaw gier (PS5)",
            "query": "Zestaw gier PS5",
            "max_price": 120.0,
            "steal_price": 60.0,
            "min_price": 25.0,
            "is_bundle": True,
        }
        item_bundle = MockItem("Zestaw 3 gier PS5 Fantasy Racing Shooter", 90.0)
        assert is_matching_deal(item_bundle, bundle_target, global_excludes) is True

        item_single = MockItem("Fantasy RPG PS5 gra", 90.0)
        assert is_matching_deal(item_single, bundle_target, global_excludes) is False
