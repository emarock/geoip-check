"""
RFC 8805 Geofeed verification and parser.
"""

import ipaddress
import re
from typing import Optional, List, Dict
import httpx
from pydantic import BaseModel


class GeofeedEntry(BaseModel):
    prefix: str
    country_code: str
    region_code: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None


class GeofeedCheckResult(BaseModel):
    has_geofeed_link: bool = False
    geofeed_url: Optional[str] = None
    matching_entry: Optional[GeofeedEntry] = None
    total_entries_in_feed: int = 0
    status_message: str = ""


def extract_geofeed_urls_from_remarks(remarks: List[str]) -> List[str]:
    """Find URLs following 'geofeed' in RIPE remarks."""
    urls = []
    for remark in remarks:
        # Match "geofeed http://..." or "Geofeed: https://..."
        match = re.search(r"geofeed[:\s]+(https?://[^\s]+)", remark, re.IGNORECASE)
        if match:
            urls.append(match.group(1))
    return urls


async def fetch_and_parse_geofeed(url: str, client: httpx.AsyncClient) -> List[GeofeedEntry]:
    """Download and parse an RFC 8805 CSV geofeed."""
    entries = []
    try:
        resp = await client.get(url, timeout=10.0, headers={"User-Agent": "geoip-check/0.1.0"})
        resp.raise_for_status()
        lines = resp.text.splitlines()
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                prefix = parts[0]
                country = parts[1].upper()
                region = parts[2] if len(parts) > 2 and parts[2] else None
                city = parts[3] if len(parts) > 3 and parts[3] else None
                postal = parts[4] if len(parts) > 4 and parts[4] else None
                entries.append(
                    GeofeedEntry(
                        prefix=prefix,
                        country_code=country,
                        region_code=region,
                        city=city,
                        postal_code=postal,
                    )
                )
    except Exception:
        pass
    return entries


async def check_rfc8805_geofeed(ip: str, remarks: List[str], client: httpx.AsyncClient) -> GeofeedCheckResult:
    """Check if the IP is published in an RFC 8805 Geofeed referenced by RIPE remarks."""
    urls = extract_geofeed_urls_from_remarks(remarks)
    if not urls:
        return GeofeedCheckResult(
            has_geofeed_link=False,
            status_message="No RFC 8805 Geofeed declared in RIPE remarks (Recommended for Google/Cloudflare automated ingestion)",
        )

    target_ip = ipaddress.ip_address(ip)
    geofeed_url = urls[0]
    entries = await fetch_and_parse_geofeed(geofeed_url, client)

    # Find matching prefix
    matching = None
    for entry in entries:
        try:
            net = ipaddress.ip_network(entry.prefix, strict=False)
            if target_ip in net:
                matching = entry
                break
        except ValueError:
            continue

    if matching:
        return GeofeedCheckResult(
            has_geofeed_link=True,
            geofeed_url=geofeed_url,
            matching_entry=matching,
            total_entries_in_feed=len(entries),
            status_message=f"Found in RFC 8805 feed ({matching.country_code}, {matching.city or 'N/A'}) via {geofeed_url}",
        )

    return GeofeedCheckResult(
        has_geofeed_link=True,
        geofeed_url=geofeed_url,
        total_entries_in_feed=len(entries),
        status_message=f"Geofeed URL found ({geofeed_url}), but IP {ip} is not explicitly listed in CSV entries",
    )
