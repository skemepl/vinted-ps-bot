import re
import difflib
from typing import Dict, Any, List

COMMON_ALIASES = {
    "rdr2": "red dead redemption 2",
    "rdr": "red dead redemption",
    "gow": "god of war",
    "tlou": "the last of us",
    "tlou1": "the last of us 1",
    "tlou2": "the last of us 2",
    "witcher": "wiedźmin",
    "wiedzmin": "wiedźmin",
    "spiderman": "spider man",
    "spidermana": "spider man",
    "spiderman2": "spider man 2",
    "cyberpank": "cyberpunk",
    "cb2077": "cyberpunk 2077",
    "cp77": "cyberpunk 2077",
    "cp2077": "cyberpunk 2077",
    "tsusima": "tsushima",
    "cuszima": "tsushima",
    "gta5": "gta 5",
    "gtav": "gta 5",
    "goty": "gra roku",
}

PS5_EXCLUSIVES = {
    "spider man 2",
    "astro bot",
    "stellar blade",
    "silent hill 2",
    "black myth wukong",
    "rise of the ronin",
    "demon s souls",
    "ratchet clank rift apart",
    "returnal",
    "final fantasy 7 rebirth",
    "final fantasy xvi",
    "final fantasy 16",
    "death stranding 2"
}

def clean_and_normalize(text: str) -> str:
    if not text:
        return ""
    text = text.lower()

    # Standaryzacja znanych skrótów z cyframi przed rozdzieleniem
    text = re.sub(r"\bcb\s*2077\b|\bcb2077\b", "cyberpunk 2077", text)
    text = re.sub(r"\bcp\s*2077\b|\bcp2077\b", "cyberpunk 2077", text)
    text = re.sub(r"\bcp\s*77\b|\bcp77\b", "cyberpunk 2077", text)
    text = re.sub(r"\brdr\s*2\b|\brdr2\b", "red dead redemption 2", text)
    text = re.sub(r"\brdr\s*1\b|\brdr1\b", "red dead redemption 1", text)
    text = re.sub(r"\btlou\s*1\b|\btlou1\b", "the last of us 1", text)
    text = re.sub(r"\btlou\s*2\b|\btlou2\b", "the last of us 2", text)
    text = re.sub(r"\bgta\s*5\b|\bgta5\b|\bgtav\b", "gta 5", text)
    text = re.sub(r"\bspiderman\s*2\b|\bspiderman2\b", "spider man 2", text)
    text = re.sub(r"\bspiderman\b|\bspidermana\b", "spider man", text)
    
    # Rozdziel cyfry i litery (np. ps4 -> ps 4, spider2 -> spider 2)
    text = re.sub(r"([a-ząćęłńóśźż])(\d)", r"\1 \2", text)
    text = re.sub(r"(\d)([a-ząćęłńóśźż])", r"\1 \2", text)
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    
    # Standaryzacja oznaczeń konsoli do zunifikowanych tokenów ps5 / ps4
    text = re.sub(r"\bplaystation\s*5\b", "ps5", text)
    text = re.sub(r"\bplaystation\s*4\b", "ps4", text)
    text = re.sub(r"\bps\s*5\b", "ps5", text)
    text = re.sub(r"\bps\s*4\b", "ps4", text)

    words = text.split()
    expanded_words = []
    for w in words:
        if w in COMMON_ALIASES:
            expanded_words.extend(COMMON_ALIASES[w].split())
        else:
            expanded_words.append(w)
    return " ".join(expanded_words)

def is_word_similar(query_word: str, title_words: list) -> bool:
    if query_word in title_words:
        return True
    
    if len(query_word) >= 4:
        for tw in title_words:
            if len(tw) >= 4:
                if query_word in tw or tw in query_word:
                    return True
                ratio = difflib.SequenceMatcher(None, query_word, tw).ratio()
                if ratio >= 0.78:
                    return True
    return False

def check_polish_edition(text: str) -> bool:
    """Sprawdza, czy gra jest polskim wydaniem (dubbing / napisy PL)"""
    if not text:
        return False
    t = text.lower()
    patterns = [
        r"\bpl\b",
        r"\bpolsk",
        r"\bdubbing\b",
        r"\bnapisy\b",
        r"\bpo polsku\b",
        r"\bpl dub\b",
    ]
    return any(re.search(p, t) for p in patterns)

def check_free_shipping(item: Any) -> bool:
    raw = getattr(item, "json_data", {})
    if isinstance(raw, dict) and raw.get("show_1st_time_seller_discount") is True:
        return True

    item_box = getattr(item, "item_box", {})
    label = ""
    if isinstance(item_box, dict):
        label = item_box.get("accessibility_label", "").lower()

    title = (getattr(item, "title", "") or "").lower()

    keywords = [
        "100% zwrot",
        "zwrot za dostaw",
        "zwrot za przesyłk",
        "darmowa dostaw",
        "darmowa wysyłk",
        "wysyłka gratis",
        "dostawa gratis",
        "wysylka gratis",
        "darmowa wysylka",
        "gratis wysyłk"
    ]

    for kw in keywords:
        if kw in title or kw in label:
            return True

    return False

def is_matching_deal(item: Any, target: Dict[str, Any], global_excludes: List[str]) -> bool:
    raw_title = (getattr(item, "title", None) or "").strip()
    norm_title = clean_and_normalize(raw_title)
    title_words = set(norm_title.split())
    
    price = getattr(item, "price", 0.0)
    try:
        price = float(price)
    except (ValueError, TypeError):
        return False

    max_price = target.get("max_price", float("inf"))
    min_price = target.get("min_price", 0.0)

    # 1. Przedział cenowy
    if price > max_price or price < min_price:
        return False

    # 2. Globalne słowa wykluczające (puste pudełka, kody, ciuchy, itp.)
    for kw in global_excludes:
        clean_kw = clean_and_normalize(kw)
        if clean_kw in norm_title:
            return False

    # 3. Wykluczenia per gra
    target_excludes = target.get("exclude", [])
    for kw in target_excludes:
        clean_kw = clean_and_normalize(kw)
        if clean_kw in norm_title:
            return False

    # 4. Sprawdzenie czy to pakiet/zestaw gier
    wrong_platforms = ["xbox", "switch", "nintendo", "pc", "steam", "series x", "series s", "one x", "one s"]
    is_bundle = target.get("is_bundle", False)
    if is_bundle:
        bundle_words = ["zestaw", "pakiet", "lot", "gry", "bundle", "sztuki", "sztuk", "kolekcja", "zestawy"]
        if not any(bw in norm_title for bw in bundle_words):
            return False
        # Odrzuć zestawy na inne konsole jeśli nie zawierają gier PS4/PS5
        if any(wp in title_words for wp in wrong_platforms) and "ps4" not in title_words and "ps5" not in title_words:
            return False
        target_query = target.get("query", "").lower()
        if "ps5" in target_query and "ps5" not in norm_title and "ps4" not in norm_title:
            return False
        return True

    # 5. Weryfikacja platformy (odrzucamy inne konsole)
    for wp in wrong_platforms:
        if wp in title_words:
            return False

    target_query = target.get("query", "").lower()
    norm_target = clean_and_normalize(target_query)

    is_ps5_target = "ps5" in norm_target
    is_ps4_target = "ps4" in norm_target

    # Sprawdzenie czy tytuł to exclusive na PS5
    is_exclusive_ps5 = any(exc in norm_target for exc in PS5_EXCLUSIVES)

    if is_ps5_target:
        # Jeśli szukamy na PS5, a w tytule jest tylko PS4 (bez PS5), to odrzucamy wersję z poprzedniej generacji
        if "ps4" in title_words and "ps5" not in title_words:
            return False
        # Jeśli nie jest to exclusive PS5, a w tytule brakuje 'ps5' i brakuje 'ps4'
        if not is_exclusive_ps5 and "ps5" not in title_words and "ps4" in title_words:
            return False
    elif is_ps4_target:
        # Jeśli szukamy na PS4, a w tytule jest wyłącznie PS5
        if "ps5" in title_words and "ps4" not in title_words:
            return False

    # 6. Fuzzy Matching słów kluczowych gry
    stop_words = {"ps5", "ps4", "gra", "game", "the", "part", "edition", "edycja", "na", "pl", "oraz"}
    query_words = [w for w in norm_target.split() if w not in stop_words and len(w) > 2]
    
    if query_words:
        matched_words = sum(1 for qw in query_words if is_word_similar(qw, list(title_words)))
        # Jeśli zapytanie ma >= 3 słowa, wystarczy dopasowanie większości (np. Crash Bandicoot Trilogy bez 'N Sane')
        min_required = len(query_words) - 1 if len(query_words) >= 3 else len(query_words)
        if matched_words < min_required:
            return False

    # 7. Weryfikacja cyfr (np. Spider-Man 2 nie może pasować do Spider-Man 1)
    query_digits = set(re.findall(r"\b\d+\b", norm_target)) - {"4", "5"} # Ignorujemy 4 i 5 bo to generacje PS
    title_digits = set(re.findall(r"\b\d+\b", norm_title)) - {"4", "5"}
    for digit in query_digits:
        if digit not in title_digits:
            return False

    return True
