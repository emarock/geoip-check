# geoip-check 🌍🔍

A Python CLI tool and library to verify official **RIPE NCC** registry status and cross-reference geolocation across multiple public **GeoIP providers** to detect regional discrepancies.

---

## 📌 Context: The `178.99.0.0/16` FiberCop Pool

The `178.99.0.0/16` IPv4 address block was previously assigned in the United Kingdom (often labeled as *MBB Pools / Hatfield, England*). It has recently been acquired/reallocated by **FiberCop S.p.A.** (`AS213677` / `AS3269`) for broadband services in **Italy**.

While the official **RIPE NCC** registry properly shows `IT-FIBERCOP-SPA-20091118` in Italy (`IT`), several public geolocation databases and CDN/geo feeds still lag behind, misidentifying users with these IP addresses as being located in Great Britain (`GB`).

`geoip-check` allows network operators, engineers, and users to:
1. Fetch the authoritative RIPE registration details via RDAP and RIPE Stat APIs.
2. Query multiple independent public GeoIP providers in parallel.
3. Flag any provider reporting mismatched countries (e.g. `GB` vs `IT`).
4. Sample across large CIDR blocks (such as `/16` or `/24` subnets) to generate statistical discrepancy reports.
5. Export detailed reports to JSON and CSV formats.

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

Once the virtual environment is activated, you can use either the `geoip-check` CLI command or `python -m geoip_check`.

### 1. Check a Single IP Address

```bash
geoip-check check 178.99.0.1
# or
python -m geoip_check check 178.99.0.1
```

**Sample Output:**
```
╭─ RIPE NCC Official Registration: 178.99.0.1 ─╮
│ Inetnum:       178.99.0.0 - 178.99.255.255   │
│ Netname:       IT-FIBERCOP-SPA-20091118      │
│ Country (RIPE): IT                           │
│ Organization:  FIBERCOP-CONTACT              │
│ Status:        ALLOCATED PA                  │
│ Last Modified: 2026-08-06T11:45:33Z          │
╰──────────────────────────────────────────────╯
                   Public GeoIP Provider Lookups (178.99.0.1)                   
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ Provider       ┃ Country ┃ Region   ┃ Org     ┃ ASN      ┃ Latency ┃ vs RIPE ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ ipwho.is       │ IT      │ Milan    │ Fiberc… │ AS213677 │   118ms │  MATCH  │
│ geoiplookup.io │ GB      │ Hatfield │ MBB-PO… │ -        │   157ms │ MISMATCH│
│ freeipapi.com  │ GB      │ Hatfield │ -       │ -        │   147ms │ MISMATCH│
│ ipinfo.io      │ IT      │ Milan    │ Fiberc… │ AS213677 │   221ms │  MATCH  │
│ ipapi.co       │ IT      │ Marco    │ -       │ -        │   280ms │  MATCH  │
│ country.is     │ IT      │ -        │ -       │ -        │    93ms │  MATCH  │
└────────────────┴─────────┴──────────┴─────────┴──────────┴─────────┴─────────┘
⚠️  Discrepancies detected: 2 provider(s) still geolocate this IP outside of official RIPE registry country (IT).
  • geoiplookup.io (reports GB, expected IT)
  • freeipapi.com (reports GB, expected IT)
```

---

### 2. Sample and Inspect an Entire Pool (`/16` or `/24`)

When testing an address pool like `178.99.0.0/16`, `geoip-check` automatically partitions the space into representative subnets (e.g. `/24` sub-blocks) and probes sample IPs across the pool.

```bash
# Check 10 evenly distributed sample IPs across 178.99.0.0/16
geoip-check check 178.99.0.0/16 --samples 10

# Export results to JSON and CSV
geoip-check check 178.99.0.0/16 --samples 20 --export-json report.json --export-csv report.csv
```

---

### 3. Compare Multiple Specific IPs

```bash
geoip-check compare 178.99.0.1 178.99.50.1 178.99.120.1
```

---

### 4. CLI Options & Flags

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `target` | (arg) | `178.99.0.0/16` | Target IP address or CIDR notation |
| `--samples` | `-n` | `10` | Number of sample IPs to query when target is a CIDR |
| `--sample-subnet`| `-s` | `24` | Subnet mask size to step through when sampling (e.g. `24` for `/24`s) |
| `--concurrency` | `-c` | `3` | Maximum number of concurrent queries |
| `--delay` | `-d` | `0.5` | Delay in seconds between provider batches to respect rate limits |
| `--ipinfo-token` | | `None` | Optional API token for `ipinfo.io` (higher quota) |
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
│   ├── providers.py         # Multi-provider GeoIP adapters (HTTPS)
│   ├── sampler.py           # CIDR stepping & IP sampling utilities
│   ├── checker.py           # Orchestration & discrepancy engine
│   └── cli.py               # Typer & Rich CLI interface
├── tests/
│   ├── test_models.py       # Data model & discrepancy tests
│   ├── test_sampler.py      # CIDR parsing tests
│   ├── test_ripe.py         # RIPE parser mock tests
│   └── test_providers.py    # Provider parser mock tests
├── pyproject.toml           # Project metadata & entrypoints
├── requirements.txt         # Package dependencies
├── GEMINI.md                # Architecture, design decisions & geofeed guide
└── README.md                # Documentation & usage guide
```

---

## 📜 License

MIT License.
