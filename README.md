# geoip-check 🌍🔍

A Python CLI tool and library to verify official **RIPE NCC** registry status, validate **RFC 8805 Geofeeds**, and cross-reference geolocation across multiple public **GeoIP providers** and **CDN/Streaming platforms** (Cloudflare, Netflix/Fast.com, MaxMind, IP2Location, DB-IP, RIPE Stat).

---

## 📌 Context: IP Prefix Reallocation & Geolocation Lag (e.g. `178.99.0.0/16`)

IPv4 address exhaustion has led to frequent transfers and reallocations of address blocks across organizations and national borders. When an address pool (such as `178.99.0.0/16`, previously used in the United Kingdom as part of legacy mobile broadband pools) is reallocated to an Internet Service Provider (ISP) in **Italy**, official Regional Internet Registry (**RIPE NCC**) records are updated to reflect the new country (`IT`).

However, third-party geolocation databases and CDN feeds update at varying intervals, often continuing to associate the block with the previous country (`GB` / United Kingdom) for weeks or months. This causes geo-blocking, incorrect localization, or misrouted traffic.

`geoip-check` allows network operators, engineers, and users to:
1. Fetch authoritative RIPE registration details via RDAP and RIPE Stat APIs.
2. Check for published **RFC 8805 Geofeeds** in RIPE remarks (used by Google, Cloudflare, Akamai, AWS).
3. Query 11 independent public GeoIP providers in parallel (including live online **MaxMind GeoIP2 Precision demo** resolution).
4. Support local **MaxMind GeoLite2/GeoIP2 (`.mmdb`)** databases.
5. Diagnose active connections directly against **Cloudflare CDN Edge** (`/cdn-cgi/trace`) and **Netflix Open Connect** (`Fast.com`).
6. Flag any provider reporting mismatched countries (e.g. `GB` vs `IT`).
7. Sample across large CIDR blocks (`/16` or `/24` subnets) to generate statistical discrepancy reports.
8. Export detailed reports to JSON and CSV formats.

---

## 🚀 Installation & Environment Setup

This project is built to run inside a Python virtual environment in a folder named `.venv`.

### 1. Prerequisites
- Python 3.10+ (Python 3.10, 3.11, 3.12, 3.13, 3.14 supported)
- Git

### 2. Clone Repository & Setup `.venv`

```bash
# Clone or navigate to the repository directory
cd geoip-check

# Create the virtual environment in .venv
python3 -m venv .venv

# Activate the virtual environment
# On macOS / Linux:
source .venv/bin/activate

# On Windows (Command Prompt / PowerShell):
# .venv\Scripts\activate.bat   (cmd)
# .venv\Scripts\Activate.ps1   (PowerShell)

# Upgrade pip and install dependencies
pip install -r requirements.txt

# (Optional) Install the package in editable mode for direct CLI binary access
pip install -e .
```

---

## 💻 Usage

### 💡 Quick Help & Commands Overview

Run `geoip-check --help` anytime for the full list of available commands and global options:

```bash
geoip-check --help
```

You can also inspect command-specific options by adding `--help` after any subcommand:
```bash
geoip-check check --help
geoip-check myip --help
geoip-check compare --help
geoip-check providers --help
```

---

### 1. Check a Single IP Address

```bash
geoip-check check 178.99.0.1
# or
python -m geoip_check check 178.99.0.1
```

**Sample Output:**
```
╭───────────────── RIPE NCC Official Registration: 178.99.0.1 ─────────────────╮
│ Inetnum:          178.99.0.0 - 178.99.255.255                                │
│ Netname:          IT-BROADBAND-POOL                                          │
│ Country (RIPE):    IT                                                        │
│ Organization:     ISP-CONTACT                                                │
│ Status:           ALLOCATED PA                                               │
│ Last Modified:    2026-08-19T09:49:14Z                                       │
│ RFC 8805 Geofeed: No RFC 8805 Geofeed declared in RIPE remarks (Recommended  │
│ for Google/Cloudflare automated ingestion)                                   │
╰──────────────────────────────────────────────────────────────────────────────╯
                   Public GeoIP Provider Lookups (178.99.0.1)                   
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ Provider        ┃ Country ┃ Region   ┃ Org     ┃ ASN      ┃ Latency ┃ vs RIPE ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ maxmind-web     │ IT      │ Formia   │ Fiberc… │ AS213677 │   515ms │  MATCH  │
│ ipwho.is        │ IT      │ Milan    │ ISP     │ AS213677 │   155ms │  MATCH  │
│ db-ip.com       │ IT      │ Milan    │ -       │ -        │   116ms │  MATCH  │
│ ip2location.io  │ IT      │ Marco    │ ISP     │ AS213677 │   213ms │  MATCH  │
│ ripestat-geoloc │ IT      │ -        │ -       │ -        │   189ms │  MATCH  │
│ geoiplookup.io  │ GB      │ Hatfield │ MBB-PO… │ -        │   141ms │ MISMATCH│
│ freeipapi.com   │ GB      │ Hatfield │ -       │ -        │   203ms │ MISMATCH│
│ ipinfo.io       │ IT      │ Milan    │ ISP     │ AS213677 │   234ms │  MATCH  │
│ ipapi.co        │ IT      │ Marco    │ -       │ -        │   310ms │  MATCH  │
│ country.is      │ IT      │ -        │ -       │ -        │   127ms │  MATCH  │
│ ipdata.co       │ IT/Fail │ -        │ -       │ -        │    91ms │  ...    │
└─────────────────┴─────────┴──────────┴─────────┴──────────┴─────────┴─────────┘
⚠️  Discrepancies detected: 2 provider(s) still geolocate this IP outside of official RIPE registry country (IT).
  • geoiplookup.io (reports GB, expected IT)
  • freeipapi.com (reports GB, expected IT)
```

---

### 2. Diagnose Active Connection (Cloudflare CDN + Netflix Trace)

Use `geoip-check myip` to test your active internet connection against **Cloudflare CDN** (`colo` edge datacenter & country) and **Netflix Open Connect Appliance (OCA)** servers:

```bash
geoip-check myip
```

**Sample Output:**
```
╭────── Cloudflare CDN Edge Trace ───────╮
│ Client Public IP:   217.169.117.38     │
│ Cloudflare Country:  IT                │
│ Edge PoP (Colo):    MXP                │
│ HTTP / TLS:         http/1.1 / TLSv1.3 │
╰────────────────────────────────────────╯
╭─────── Netflix Open Connect (OCA) Geolocation ───────╮
│ Client IP:          217.169.117.38 (ASN 20746)       │
│ Netflix Country:     IT  (City: Milan)               │
│ Serving OCAs:       MILANO, IT; Milan, IT; Rome, IT  │
╰──────────────────────────────────────────────────────╯
```

---

### 3. Sample and Inspect an Entire Pool (`/16` or `/24`)

When testing an address pool like `178.99.0.0/16`, `geoip-check` automatically partitions the space into representative subnets (e.g. `/24` sub-blocks) and probes sample IPs across the pool.

```bash
# Check 10 evenly distributed sample IPs across 178.99.0.0/16
geoip-check check 178.99.0.0/16 --samples 10

# Export results to JSON and CSV
geoip-check check 178.99.0.0/16 --samples 20 --export-json report.json --export-csv report.csv
```

---

### 4. List Supported Providers & Big Tech Usage

To see an architectural breakdown of all supported registries, standards, commercial databases, and diagnostic endpoints—along with which popular applications (Netflix, AWS, Cloudflare, Google, etc.) rely on them:

```bash
geoip-check providers
```

---

### 5. Compare Multiple Specific IPs

```bash
geoip-check compare 178.99.0.1 178.99.50.1 178.99.120.1
```

---

### 6. MaxMind Online Web Demo & Local MMDB Support

`geoip-check` supports both online resolution via MaxMind's GeoIP2 Precision demo service and local `.mmdb` database files:

- **Online resolution (`maxmind-web`)**: Enabled automatically by default! Auto-fetches session tokens, or you can supply a token via `--maxmind-token` or `MAXMIND_DEMO_TOKEN`.
- **Local MMDB database (`maxmind-local`)**: Supply a local `GeoLite2-City.mmdb` or `GeoIP2-City.mmdb` file:
```bash
geoip-check check 178.99.0.1 --mmdb /path/to/GeoLite2-City.mmdb
```

---

### 7. CLI Options & Flags

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `target` | (arg) | `178.99.0.0/16` | Target IP address or CIDR notation |
| `--samples` | `-n` | `10` | Number of sample IPs to query when target is a CIDR |
| `--sample-subnet`| `-s` | `24` | Subnet mask size to step through when sampling (e.g. `24` for `/24`s) |
| `--concurrency` | `-c` | `3` | Maximum number of concurrent queries |
| `--delay` | `-d` | `0.5` | Delay in seconds between provider batches to respect rate limits |
| `--maxmind-token`| | `None` | Optional demo/Bearer token for `maxmind-web` (or set `MAXMIND_DEMO_TOKEN` env var) |
| `--mmdb` | | `None` | Path to local MaxMind `.mmdb` database file (`maxmind-local`) |
| `--ipinfo-token` | | `None` | Optional API token for `ipinfo.io` (higher quota) |
| `--ip2location-key` | | `None` | Optional API key for `ip2location.io` |
| `--ipdata-key` | | `None` | Optional API key for `ipdata.co` (or set `IPDATA_API_KEY` env var) |
| `--export-json` | | `None` | File path to export full report as JSON |
| `--export-csv` | | `None` | File path to export results as CSV |

---

## 🧪 Running Automated Tests

Run the test suite using `pytest`:

```bash
./.venv/bin/pytest -v
```

---

## 🏗️ Project Structure

```
geoip-check/
├── .venv/                   # Python virtual environment
├── geoip_check/
│   ├── __init__.py          # Package initialization
│   ├── __main__.py          # python -m geoip_check entrypoint
│   ├── models.py            # Pydantic data models
│   ├── ripe.py              # RIPE NCC RDAP and RIPE Stat client
│   ├── geofeed.py           # RFC 8805 Geofeed parser & validator
│   ├── client_trace.py      # Cloudflare CDN & Netflix OCA trace
│   ├── providers.py         # Multi-provider GeoIP adapters (HTTPS)
│   ├── sampler.py           # CIDR stepping & IP sampling utilities
│   ├── checker.py           # Orchestration & discrepancy engine
│   └── cli.py               # Typer & Rich CLI interface
├── tests/
│   ├── test_models.py       # Data model & discrepancy tests
│   ├── test_sampler.py      # CIDR parsing tests
│   ├── test_ripe.py         # RIPE parser mock tests
│   ├── test_providers.py    # Provider parser mock tests
│   └── test_geofeed_and_trace.py # Geofeed & active trace tests
├── pyproject.toml           # Project metadata & entrypoints
├── requirements.txt         # Package dependencies
├── GEMINI.md                # Architecture, design decisions & geofeed guide
└── README.md                # Documentation & usage guide
```

---

## 📜 License

MIT License.
