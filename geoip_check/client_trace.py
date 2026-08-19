"""
Diagnostic module to inspect how major platforms (Cloudflare CDN, Netflix Open Connect)
geolocate the active client connection.
"""

import asyncio
from typing import Optional, List, Dict
import httpx
from pydantic import BaseModel


class CloudflareTraceResult(BaseModel):
    client_ip: Optional[str] = None
    country_code: Optional[str] = None
    edge_colo: Optional[str] = None  # Airport code (e.g. MXP for Milan, FCO for Rome, LHR for London)
    tls_version: Optional[str] = None
    http_version: Optional[str] = None
    raw_lines: Dict[str, str] = {}
    success: bool = True
    error_message: Optional[str] = None


class NetflixTraceResult(BaseModel):
    client_ip: Optional[str] = None
    client_asn: Optional[str] = None
    client_country: Optional[str] = None
    client_city: Optional[str] = None
    serving_oca_locations: List[Dict[str, str]] = []  # Nearest Netflix Open Connect servers
    success: bool = True
    error_message: Optional[str] = None


class ActiveClientTraceReport(BaseModel):
    cloudflare: CloudflareTraceResult
    netflix: NetflixTraceResult


async def trace_cloudflare(client: httpx.AsyncClient) -> CloudflareTraceResult:
    """Fetch Cloudflare CDN trace metadata for the active connection."""
    url = "https://www.cloudflare.com/cdn-cgi/trace"
    try:
        resp = await client.get(url, timeout=8.0)
        resp.raise_for_status()
        lines = resp.text.strip().splitlines()
        parsed = {}
        for line in lines:
            if "=" in line:
                k, v = line.split("=", 1)
                parsed[k.strip()] = v.strip()

        return CloudflareTraceResult(
            client_ip=parsed.get("ip"),
            country_code=parsed.get("loc"),
            edge_colo=parsed.get("colo"),
            tls_version=parsed.get("tls"),
            http_version=parsed.get("http"),
            raw_lines=parsed,
            success=True,
        )
    except Exception as e:
        return CloudflareTraceResult(
            success=False,
            error_message=str(e),
        )


async def trace_netflix_fast(client: httpx.AsyncClient) -> NetflixTraceResult:
    """Fetch Netflix Open Connect client geolocation via Fast.com API."""
    url = "https://api.fast.com/netflix/speedtest/v2?https=true&token=YXNkZmFzZGxmbnNkYWZoYXNkZmhrYWxm"
    try:
        resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
        resp.raise_for_status()
        data = resp.json()

        client_info = data.get("client", {})
        loc_info = client_info.get("location", {})

        targets = data.get("targets", [])
        oca_locs = []
        for t in targets:
            t_loc = t.get("location", {})
            if t_loc:
                oca_locs.append({
                    "city": t_loc.get("city", ""),
                    "country": t_loc.get("country", ""),
                    "name": t.get("name", "")
                })

        return NetflixTraceResult(
            client_ip=client_info.get("ip"),
            client_asn=client_info.get("asn"),
            client_country=loc_info.get("country"),
            client_city=loc_info.get("city"),
            serving_oca_locations=oca_locs,
            success=True,
        )
    except Exception as e:
        return NetflixTraceResult(
            success=False,
            error_message=str(e),
        )


async def run_client_trace() -> ActiveClientTraceReport:
    """Run concurrent diagnostic trace on Cloudflare and Netflix."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        cf_res, nflx_res = await asyncio.gather(
            trace_cloudflare(client),
            trace_netflix_fast(client),
        )
        return ActiveClientTraceReport(cloudflare=cf_res, netflix=nflx_res)
