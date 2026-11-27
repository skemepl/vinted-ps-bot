# DealSniper: Autonomous Secondary Marketplace Arbitrage & Monitoring Engine

[![CI Pipeline](https://github.com/skeme/dealsniper/actions/workflows/ci.yml/badge.svg)](https://github.com/skeme/dealsniper/actions/workflows/ci.yml)
[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Code Style](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

An enterprise-grade, asynchronous marketplace monitoring and deal extraction service. Engineered to detect, evaluate, and act upon mispriced video game listings on secondary consumer platforms (such as Vinted) in real time. Features multi-stage text normalization, anti-bot mitigation, atomic deduplication, and automated multi-channel dispatch with instant direct-checkout triggers.

---

## 1. Problem Statement & Architecture

Automated extraction on consumer-to-consumer (C2C) marketplaces presents several distinct engineering challenges:
1. **Aggressive Bot Protection & TLS Fingerprinting:** Traditional HTTP clients (`requests`, `urllib`) are instantly blocked by Cloudflare anti-bot mechanisms.
2. **Unstructured Listing Metadata:** Sellers frequently omit platform identifiers, introduce typographical errors, or use obscure abbreviations.
3. **Hidden Transaction Costs:** Listing prices do not reflect total buyer expenditure. Variable carrier costs, international surcharges, and mandatory buyer protection fees skew raw profitability calculations.
4. **Sub-second Deal Sniping:** High-margin opportunities are claimed within seconds. Notification latency and cumbersome checkout flows eliminate arbitrage advantages.

### System Architecture Flow

```mermaid
flowchart TD
    A["Scheduler Loop (Random Jitter)"] --> B["TLS-Fingerprinted HTTP/2 Client (curl_cffi)"]
    B --> C["Raw Catalog Response"]
    C --> D["Heuristic Extraction & Parser"]
    D --> E{"Deduplication Engine (SQLite)"}
    E -- "Already Processed" --> F["Discard"]
    E -- "New Item" --> G["Text Normalizer & Alias Expander"]
    G --> H{"Negative Pattern Classifier"}
    H -- "Excluded (Cases, Apparel, Digital)" --> I["Record Seen & Drop"]
    H -- "Valid Physical Game" --> J{"Price & Steal Evaluator"}
    J -- "Above Threshold" --> I
    J -- "Deal / Steal Confirmed" --> K["Fee & Carrier Shipping Calculator"]
    K --> L["Seller Trust Score Aggregator"]
    L --> M["SQLite Atomic State Storage"]
    M --> N["Discord Webhook Dispatcher"]
    N --> O["Feed Channel (Native Link Buttons)"]
    N --> P["Live Dashboard (In-Place Message PATCH)"]
```

---

## 2. Key Engineering Decisions & Trade-offs

### Anti-Detection & Rate-Limiting Strategy
- **Decision:** Employed `curl_cffi` with HTTP/2 browser TLS profile impersonation rather than headless browsers (Puppeteer/Playwright).
- **Trade-off:** Minimal memory footprint (~40MB RAM vs >400MB for Chromium instances), allowing reliable 24/7 continuous deployment on constrained edge hardware (such as a Raspberry Pi 4). Requests are modulated with dynamic Poisson-distributed jitter ($\pm 15\%$) to prevent heuristic pattern detection.

### Two-Tier Rule-Based & Fuzzy Matching Pipeline
- **Decision:** Multi-pass deterministic normalization followed by token similarity matching (`difflib.SequenceMatcher` with a $0.78$ threshold), digit isolation, and generation-aware negative filtering.
- **Trade-off:** Eliminates false negatives caused by colloquial slang (`spiderman2` $\rightarrow$ `spider man 2`, `gow` $\rightarrow$ `god of war`, `rdr2` $\rightarrow$ `red dead redemption 2`) while strictly separating numbered entries (ensuring Part 1 listings never match Part 2 queries).

### True "All-In" Cost Calculation
- **Decision:** Implemented dynamic tiered buyer protection formulas ($2.90\text{ PLN} + 5\%$) alongside domestic and international carrier matrix routing.
- **Trade-off:** Notifications display absolute final checkout costs rather than deceptive base listing prices, preventing unprofitable purchases.

### Dual-Channel Real-Time User Interface
- **Feed Channel:** Detailed rich embeds with cover art, seller ratings, condition badges, and native ActionRow link buttons (`⚡ Instant Buy` deep-linking directly to `/transaction/buy/new?item_id=...` bypassing listing page latency).
- **Leaderboard Channel:** Maintains a single persistent message continuously updated via Discord `PATCH` requests, providing an instant live overview of top active arbitrage opportunities without channel notification clutter.

---

## 3. Technology Stack

- **Core Runtime:** Python 3.10+
- **HTTP / Scraper Layer:** `vinted-scraper`, `curl_cffi`
- **Data Persistence:** SQLite3 (WAL-enabled atomic transactions)
- **Configuration & Secrets:** `PyYAML`, `python-dotenv`
- **Integration Layer:** Discord Webhook API (REST HTTP components & embeds)
- **Quality Assurance & CI:** `pytest`, `pytest-mock`, GitHub Actions

---

## 4. Getting Started

### Prerequisites
- Python 3.10 or higher
- Git

### Installation

```bash
# Clone the repository
git clone https://github.com/your-username/dealsniper.git
cd dealsniper

# Set up virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: .\venv\Scripts\activate

# Install runtime and development dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Configuration

Create your local `.env` configuration:

```bash
cp .env.example .env
```

Configure your Discord Webhook URLs and scan preferences in `.env`:

```env
DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/YOUR_CHANNEL_ID/YOUR_TOKEN"
DISCORD_LEADERBOARD_WEBHOOK_URL="https://discord.com/api/webhooks/YOUR_LEADERBOARD_ID/YOUR_TOKEN"
CHECK_INTERVAL_SECONDS=40
REQUEST_DELAY_SECONDS=2.0
POLAND_ONLY=false
```

Customize search targets, price ceilings, and exclusions in `config.yaml`:

```yaml
targets:
  - name: "Action Hero 2 (PS5)"
    query: "Action Hero 2 PS5"
    max_price: 75.0
    steal_price: 45.0
    min_price: 20.0
```

### Execution

```bash
# Run one full scan cycle and exit
python bot.py --once

# Run continuous 24/7 background monitor
python bot.py

# Send Discord webhook test message
python bot.py --test-webhook
```

---

## 5. Verification & Testing

The test suite covers normalization heuristics, exclusion boundaries, price tiering, SQLite schema migrations, and Discord payload builders with mocked network layers.

```bash
# Execute unit test suite
pytest -v

# Run with coverage report
pytest --cov=. --cov-report=term-missing
```

---

## 6. Continuous Integration

Every commit and pull request to `main` triggers automated validation via GitHub Actions (`.github/workflows/ci.yml`):
- Multi-version compatibility testing across Python 3.10, 3.11, and 3.12.
- Syntax verification and byte-compilation check.
- Complete execution of the unit test suite under safe isolated environment variables.

---

## 7. Roadmap

- [ ] **Dynamic Retail Calibration:** Automate retail price updates via Ceneo scraping workers.
- [ ] **OCR Cover Art Inspection:** Optical character recognition on listing images to detect disc-only listings lacking cases.
- [ ] **Direct Payment Automation:** Headless browser checkout trigger on confirmed MEGA STEAL alerts.
- [ ] **Multi-Marketplace Connectors:** Expand adapter interfaces to support Allegro Lokalnie and OLX.

---

## 8. License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
