# Technical Decisions & Architecture Notes (`GEMINI.md`)

This document records the architectural decisions, design rationale, investigative findings on the `178.99.0.0/16` pool, and remediation procedures for IP geolocation lag.

---

## 1. Context & Problem Statement

IPv4 exhaustion has led to frequent transfers, mergers, and reallocations of address blocks across organizations and national borders. When **FiberCop S.p.A.** acquired the `178.99.0.0/16` pool (previously used in the UK as part of MBB mobile broadband / legacy allocations), the official Regional Internet Registry (**RIPE NCC**) database was updated to reflect Italian ownership (`IT-FIBERCOP-SPA-20091118`, country `IT`).

However, third-party geolocation databases (MaxMind, DB-IP, IP2Location, and services scraping or caching them) update at varying intervals:
- Commercial GeoIP databases with daily/weekly updates generally picked up the transfer quickly.
- Free/cached tiers, legacy datasets, and unmaintained scrapers continue to associate `178.99.0.0/16` with the UK (e.g. Hatfield, England, MBB Pools).
- End users on these FiberCop connections experience geo-blocking, incorrect localized currency/language on streaming services or e-commerce sites, and misrouted traffic.

---

## 2. Architectural Decisions & Design Rationale

### 2.1 RIPE NCC Integration Strategy
- **Primary Source: RDAP (`https://rdap.db.ripe.net/ip/{ip}`)**:
  - RDAP (Registration Data Access Protocol) is the modern IETF standard (RFC 7480-7484) replacing WHOIS port 43.
  - Returns clean, structured JSON with handles, organization names, maintainers, country codes, and event timestamps.
- **Secondary / Enrichment: RIPE Stat Data API (`https://stat.ripe.net/data/`)**:
  - RIPE Stat provides open, unauthenticated REST endpoints.
  - Used for fallback whois queries and querying BGP routing origin (`/routing-status`), which shows active origin AS numbers (e.g., `AS213677` / `AS3269`).

### 2.2 Public GeoIP Providers Selection
We selected public providers that meet three criteria:
1. **Zero-friction access**: Usable without mandatory paid subscriptions or complex setup.
2. **HTTPS transport**: Prevents corporate firewall / proxy interception (which commonly blocks or injects HTML into plaintext `http://` API calls).
3. **Diversity of underlying data sources**:
   - `ipwho.is` / `ipwhois.io`: High-frequency updated commercial IP database.
   - `geoiplookup.io`: Good barometer for older/secondary GeoIP feeds (accurately captures the UK lag).
   - `freeipapi.com`: Fast public API based on open datasets (also reveals lag).
   - `ipinfo.io`: Authoritative industry-standard IP data (with optional token support).
   - `ipapi.co`: Widely used public GeoIP API.
   - `country.is`: Ultra-low latency country-level routing database.

### 2.3 Rate Limiting & Concurrency Architecture
- Implemented using Python's `asyncio` with `asyncio.Semaphore` to cap concurrent network connections.
- Configurable delay (`--delay 0.5s` default) between batches to respect free API rate limits (e.g., preventing HTTP 429 Too Many Requests).
- Graceful degradation: If a single provider times out or returns a rate limit error, the report marks that provider as failed while preserving results from all other providers.

### 2.4 Subnet Sampling & Pool Analysis
- A `/16` network contains 65,536 addresses.
- The `sampler.py` module partitions the prefix into `/24` subnets (256 subnets) and extracts evenly distributed probe IPs.
- This gives statistical confidence across the entire allocated range without needing 65,000 queries.

---

## 3. Investigation Findings (`178.99.0.0/16`)

Live verification conducted using this tool yielded the following findings:

1. **RIPE NCC Registry**:
   - **Inetnum**: `178.99.0.0 - 178.99.255.255`
   - **Netname**: `IT-FIBERCOP-SPA-20091118`
   - **Country**: `IT` (Italy)
   - **Organization**: `FIBERCOP-CONTACT`
   - **Status**: `ALLOCATED PA`
   - **Origin ASN**: `AS213677` / `AS3269`

2. **GeoIP Provider Split**:
   - **`ipwho.is`**: ✅ `IT` (Milan, Lombardy, AS213677 Fibercop S.p.A.)
   - **`ipinfo.io`**: ✅ `IT` (Milan, Lombardy, AS213677 Fibercop S.p.A.)
   - **`ipapi.co`**: ✅ `IT` (Marco / Trentino-Alto Adige)
   - **`country.is`**: ✅ `IT`
   - **`geoiplookup.io`**: ❌ `GB` (Hatfield, England, MBB-POOLS)
   - **`freeipapi.com`**: ❌ `GB` (Hatfield, England)

**Conclusion**: The official RIPE registration and Tier-1 GeoIP providers (`ipinfo.io`, `ipwho.is`) have updated to Italy. However, downstream services and secondary GeoIP databases still retain the legacy UK allocation data.

---

## 4. Remediation Guide for Network Operators (RFC 8805 & Geofeeds)

For network operators experiencing geolocation lag after an IP prefix transfer:

### 1. Publish RFC 8805 Geofeed in RIPE Database
Add a `geofeed` remark attribute to the `inetnum` object in the RIPE Database:
```text
inetnum:        178.99.0.0 - 178.99.255.255
netname:        IT-FIBERCOP-SPA-20091118
country:        IT
remarks:        Geofeed https://geofeed.fibercop.it/geofeed.csv
```

The CSV hosted at that URL should follow RFC 8805:
```csv
# IP prefix, ISO country code, region code, city name, postal code
178.99.0.0/16,IT,IT-25,Milan,20121
```

### 2. Submit Correction Requests to Major Providers
- **MaxMind GeoIP2 / GeoLite2**: [MaxMind Geolocation Correction Portal](https://www.maxmind.com/en/geoip-location-correction)
- **IPinfo.io**: [IPinfo Correction Form](https://ipinfo.io/corrections)
- **DB-IP**: Submit via `support@db-ip.com` or their web form.
- **IP2Location**: [IP2Location Correction Submission](https://www.ip2location.com/contact)
- **Google Public DNS / YouTube / Google Services**: Publish `geofeed` in WHOIS/RDAP, which Google crawler regularly ingests.
