# Technical Decisions & Architecture Notes (`GEMINI.md`)

This document records the architectural decisions, design rationale, investigative findings on the `178.99.0.0/16` pool, and remediation procedures for IP geolocation lag.

---

## 1. Context & Problem Statement

IPv4 exhaustion has led to frequent transfers, mergers, and reallocations of address blocks across organizations and national borders. When an Italian Internet Service Provider (ISP) acquires an address block (such as the `178.99.0.0/16` pool, previously used in the UK as part of MBB mobile broadband / legacy allocations), the official Regional Internet Registry (**RIPE NCC**) database is updated to reflect Italian ownership (`country: IT`).

However, third-party geolocation databases (MaxMind, DB-IP, IP2Location, and services scraping or caching them) update at varying intervals:
- Commercial GeoIP databases with daily/weekly updates generally picked up the transfer quickly.
- Free/cached tiers, legacy datasets, and unmaintained scrapers continue to associate `178.99.0.0/16` with the UK (e.g. Hatfield, England, MBB Pools).
- End users on these broadband connections experience geo-blocking, incorrect localized currency/language on streaming services or e-commerce sites, and misrouted traffic.

---

## 2. Architectural Decisions & Design Rationale

### 2.1 RIPE NCC Integration Strategy
- **Primary Source: RDAP (`https://rdap.db.ripe.net/ip/{ip}`)**:
  - RDAP (Registration Data Access Protocol) is the modern IETF standard (RFC 7480-7484) replacing WHOIS port 43.
  - Returns clean, structured JSON with handles, organization names, maintainers, country codes, and event timestamps.
- **Secondary / Enrichment: RIPE Stat Data API (`https://stat.ripe.net/data/`)**:
  - RIPE Stat provides open, unauthenticated REST endpoints.
  - Used for fallback whois queries and querying BGP routing origin (`/routing-status`), which shows active origin AS numbers.

### 2.2 Public GeoIP Providers Selection
We selected public providers that meet three criteria:
1. **Zero-friction access**: Usable without mandatory paid subscriptions or complex setup.
2. **HTTPS transport**: Prevents corporate firewall / proxy interception (which commonly blocks or injects HTML into plaintext `http://` API calls).
3. **Diversity of underlying data sources**:
   - `maxmind-web`: Official MaxMind GeoIP2 Precision demo web service with automatic token acquisition.
   - `ipwho.is` / `ipwhois.io`: High-frequency updated commercial IP database.
   - `geoiplookup.io`: Good barometer for older/secondary GeoIP feeds (accurately captures the UK lag).
   - `freeipapi.com`: Fast public API based on open datasets (also reveals lag).
   - `ipinfo.io`: Authoritative industry-standard IP data (with optional token support).
   - `ipapi.co`: Widely used public GeoIP API.
   - `country.is`: Ultra-low latency country-level routing database.
   - `db-ip.com`: Free API for city/region resolution.
   - `ip2location.io`: Established commercial database provider.
   - `ipdata.co`: Enterprise IP intelligence with embedded key support.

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
   - **Inetnum**: `178.99.0.0 - 178.99.255.255` (`178.99.0.0/16`)
   - **Netname**: `IT-FIBERCOP-SPA-20091118`
   - **Country**: `IT` (Italy)
   - **Status**: `ALLOCATED PA`
   - **Origin ASN**: `AS213677` / `AS3269`
   - **RFC 9092 / RFC 8805 Geofeed**: `https://market.fibercop.com/wp-content/uploads/2026/08/geofeed.csv` (published by FiberCop S.p.A., maps subnet blocks such as `178.99.0.0/19` to Rome / Milan, IT)

2. **GeoIP Provider Split**:
   - **`maxmind-web`**: ✅ `IT` (Formia, Lazio, Fibercop S.p.A., AS213677)
   - **`ipwho.is`**: ✅ `IT` (Milan, Lombardy)
   - **`ipinfo.io`**: ✅ `IT` (Milan, Lombardy)
   - **`ipapi.co`**: ✅ `IT` (Marco / Trentino-Alto Adige)
   - **`db-ip.com`**: ✅ `IT` (Milan, Lombardy)
   - **`ip2location.io`**: ✅ `IT` (Marco / Trentino-Alto Adige)
   - **`country.is`**: ✅ `IT`
   - **`ripestat-geoloc`**: ✅ `IT`
   - **`geoiplookup.io`**: ❌ `GB` (Hatfield, England, MBB-POOLS)
   - **`freeipapi.com`**: ❌ `GB` (Hatfield, England)
   - **`ipdata.co`**: ❌ `GB` (EE Limited)

**Conclusion**: The official RIPE registration, RFC 9092 geofeed publication, and Tier-1 GeoIP providers (`maxmind-web`, `ipinfo.io`, `ipwho.is`, `ip2location.io`, `db-ip.com`) have updated to Italy. However, downstream scrapers and legacy secondary datasets (`geoiplookup.io`, `freeipapi.com`, `ipdata.co`) still retain stale UK allocation data.

---

## 4. Remediation Guide for Network Operators (RFC 8805 & RFC 9092 Geofeeds)

For network operators experiencing geolocation lag after an IP prefix transfer:

### 1. Publish RFC 9092 Geofeed in RIPE Database
Add the standardized `geofeed` attribute directly to the `inetnum` object in the RIPE Database (RFC 9092 Section 2.1):
```text
inetnum:        178.99.0.0/16
netname:        IT-BROADBAND-POOL
country:        IT
geofeed:        https://geofeed.example.com/geofeed.csv
status:         ALLOCATED PA
```
*(For older RIR databases or backwards compatibility, `remarks: Geofeed https://geofeed.example.com/geofeed.csv` is also recognized).*

The CSV hosted at that URL must follow RFC 8805:
```csv
# IP prefix, ISO country code, region code, city name, postal code
178.99.0.0/19,IT,IT-62,Roma,00100
178.99.128.0/19,IT,IT-25,Milano,20100
```

Major automated ingestion crawlers (Google, Cloudflare, Akamai, AWS, Microsoft) discover this URL via RDAP `rel="geofeed"` links and WHOIS attributes within 24–72 hours.

### 2. Submit Correction Requests to Major Providers
- **MaxMind GeoIP2 / GeoLite2**: [MaxMind Geolocation Correction Portal](https://www.maxmind.com/en/geoip-location-correction)
- **IPinfo.io**: [IPinfo Correction Form](https://ipinfo.io/corrections)
- **DB-IP**: Submit via `support@db-ip.com` or their web form.
- **IP2Location**: [IP2Location Correction Submission](https://www.ip2location.com/contact)
- **Google Public DNS / YouTube / Google Services**: Publish `geofeed` in WHOIS/RDAP, which Google crawler regularly ingests.
