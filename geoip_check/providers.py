"""
Adapters for various public IP Geolocation services with HTTPS endpoints.
"""

import time
import asyncio
from typing import Dict, List, Optional
import httpx

from .models import GeoResult


class GeoIPProvider:
    """Base interface for a GeoIP provider."""
    name: str = "base"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        raise NotImplementedError


class IpWhoisProvider(GeoIPProvider):
    """ipwho.is / ipwhois.io provider (free tier, HTTPS)."""
    name = "ipwho.is"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://ipwho.is/{ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            data = resp.json()
            if not data.get("success", True):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("message", "Lookup failed"),
                    response_time_ms=elapsed,
                )

            conn = data.get("connection", {})
            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country_code"),
                country_name=data.get("country"),
                region=data.get("region"),
                city=data.get("city"),
                postal=data.get("postal"),
                latitude=float(data.get("latitude")) if data.get("latitude") is not None else None,
                longitude=float(data.get("longitude")) if data.get("longitude") is not None else None,
                isp=conn.get("isp"),
                org=conn.get("org"),
                as_number=f"AS{conn.get('asn')}" if conn.get("asn") else None,
                as_name=conn.get("org"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class DbIpProvider(GeoIPProvider):
    """api.db-ip.com free tier provider (HTTPS)."""
    name = "db-ip.com"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://api.db-ip.com/v2/free/{ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json()

            if data.get("error"):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("error"),
                    response_time_ms=elapsed,
                )

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("countryCode"),
                country_name=data.get("countryName"),
                region=data.get("stateProv"),
                city=data.get("city"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class Ip2LocationIoProvider(GeoIPProvider):
    """api.ip2location.io provider (free tier, HTTPS)."""
    name = "ip2location.io"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://api.ip2location.io/?ip={ip}"
        if self.api_key:
            url += f"&key={self.api_key}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json()

            if data.get("error"):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("error", {}).get("error_message", "Lookup failed"),
                    response_time_ms=elapsed,
                )

            asn_val = data.get("asn")
            asn_str = f"AS{asn_val}" if asn_val and not str(asn_val).startswith("AS") else asn_val

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country_code"),
                country_name=data.get("country_name"),
                region=data.get("region_name"),
                city=data.get("city_name"),
                postal=data.get("zip_code"),
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
                isp=data.get("as"),
                org=data.get("as"),
                as_number=asn_str,
                as_name=data.get("as"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class RipeStatGeolocProvider(GeoIPProvider):
    """RIPE Stat official geolocation dataset API."""
    name = "ripestat-geoloc"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://stat.ripe.net/data/geoloc/data.json?resource={ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json().get("data", {})
            loc_resources = data.get("located_resources", [])
            
            country = None
            city = None
            lat = None
            lon = None
            if loc_resources:
                locations = loc_resources[0].get("locations", [])
                if locations:
                    loc0 = locations[0]
                    country = loc0.get("country")
                    city = loc0.get("city") or None
                    lat = loc0.get("latitude")
                    lon = loc0.get("longitude")

            if country:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    country_code=country,
                    city=city,
                    latitude=lat,
                    longitude=lon,
                    response_time_ms=elapsed,
                    success=True,
                )
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message="No location found in RIPE Stat geoloc",
                response_time_ms=elapsed,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class GeoIpLookupProvider(GeoIPProvider):
    """json.geoiplookup.io provider (HTTPS)."""
    name = "geoiplookup.io"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://json.geoiplookup.io/{ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json()

            if data.get("success") is False:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Lookup unsuccessful",
                    response_time_ms=elapsed,
                )

            asn_str = str(data.get("asn_number", ""))
            asn = f"AS{asn_str}" if asn_str and asn_str != "0" else (data.get("asn") or None)

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country_code"),
                country_name=data.get("country_name"),
                region=data.get("region"),
                city=data.get("city"),
                postal=data.get("postal_code"),
                latitude=float(data.get("latitude")) if data.get("latitude") is not None else None,
                longitude=float(data.get("longitude")) if data.get("longitude") is not None else None,
                isp=data.get("isp"),
                org=data.get("org"),
                as_number=asn,
                as_name=data.get("asn_org"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class FreeIpApiProvider(GeoIPProvider):
    """freeipapi.com open provider (HTTPS)."""
    name = "freeipapi.com"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://freeipapi.com/api/json/{ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json()

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("countryCode"),
                country_name=data.get("countryName"),
                region=data.get("regionName"),
                city=data.get("cityName"),
                postal=data.get("zipCode"),
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class IpInfoProvider(GeoIPProvider):
    """ipinfo.io provider (free tier or token, HTTPS)."""
    name = "ipinfo.io"

    def __init__(self, token: Optional[str] = None):
        self.token = token

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://ipinfo.io/{ip}/json"
        if self.token:
            url += f"?token={self.token}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            if resp.status_code == 429:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Rate limit exceeded (429)",
                    response_time_ms=elapsed,
                )
            resp.raise_for_status()
            data = resp.json()

            loc = data.get("loc", "")
            lat, lon = None, None
            if "," in loc:
                parts = loc.split(",")
                try:
                    lat, lon = float(parts[0]), float(parts[1])
                except ValueError:
                    pass

            org_str = data.get("org", "")
            as_num = org_str.split()[0] if org_str.startswith("AS") else None
            as_name = " ".join(org_str.split()[1:]) if org_str.startswith("AS") else org_str

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country"),
                country_name=None,
                region=data.get("region"),
                city=data.get("city"),
                postal=data.get("postal"),
                latitude=lat,
                longitude=lon,
                isp=data.get("org"),
                org=data.get("org"),
                as_number=as_num,
                as_name=as_name,
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class IpApiCoProvider(GeoIPProvider):
    """ipapi.co provider (free tier: 1000 req/day, HTTPS)."""
    name = "ipapi.co"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://ipapi.co/{ip}/json/"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            if resp.status_code == 429:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Rate limit exceeded (429)",
                    response_time_ms=elapsed,
                )
            resp.raise_for_status()
            data = resp.json()
            if data.get("error"):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("reason", "Lookup failed"),
                    response_time_ms=elapsed,
                )

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country_code"),
                country_name=data.get("country_name"),
                region=data.get("region"),
                city=data.get("city"),
                postal=data.get("postal"),
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
                isp=data.get("org"),
                org=data.get("org"),
                as_number=data.get("asn"),
                as_name=data.get("org"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class CountryIsProvider(GeoIPProvider):
    """api.country.is lightweight provider (HTTPS)."""
    name = "country.is"

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        url = f"https://api.country.is/{ip}"
        start = time.perf_counter()
        try:
            resp = await client.get(url, timeout=8.0, headers={"User-Agent": "geoip-check/0.1.0"})
            elapsed = (time.perf_counter() - start) * 1000.0
            resp.raise_for_status()
            data = resp.json()

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country"),
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class MaxMindMmdbProvider(GeoIPProvider):
    """Local MaxMind GeoLite2 / GeoIP2 .mmdb reader provider."""
    name = "maxmind-local"

    def __init__(self, mmdb_path: str):
        self.mmdb_path = mmdb_path
        self._reader = None

    def _get_reader(self):
        if self._reader is None:
            try:
                import maxminddb
                self._reader = maxminddb.open_database(self.mmdb_path)
            except Exception as e:
                self._reader = e
        return self._reader

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        start = time.perf_counter()
        reader = self._get_reader()
        if isinstance(reader, Exception):
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=f"Failed to open MMDB: {reader}",
                response_time_ms=elapsed,
            )
        try:
            data = reader.get(ip)
            elapsed = (time.perf_counter() - start) * 1000.0
            if not data:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="IP not found in MMDB",
                    response_time_ms=elapsed,
                )

            country = data.get("country", {}).get("iso_code") or data.get("registered_country", {}).get("iso_code")
            city = data.get("city", {}).get("names", {}).get("en")
            subdivisions = data.get("subdivisions", [])
            region = subdivisions[0].get("names", {}).get("en") if subdivisions else None
            postal = data.get("postal", {}).get("code")
            location = data.get("location", {})
            lat = location.get("latitude")
            lon = location.get("longitude")

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=country,
                city=city,
                region=region,
                postal=postal,
                latitude=lat,
                longitude=lon,
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


DEFAULT_IPDATA_KEY = "eca677b284b3bac29eb72f5e496aa9047f26543605efe99ff2ce35c9"


class IpDataProvider(GeoIPProvider):
    """ipdata.co provider (HTTPS). Uses embedded web key by default if none provided."""
    name = "ipdata.co"

    def __init__(self, api_key: Optional[str] = None):
        import os
        self.api_key = api_key or os.environ.get("IPDATA_API_KEY") or DEFAULT_IPDATA_KEY

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        if not self.api_key:
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message="Requires API key (pass --ipdata-key or set IPDATA_API_KEY)",
            )
        url = f"https://api.ipdata.co/{ip}?api-key={self.api_key}"
        start = time.perf_counter()
        try:
            headers = {
                "User-Agent": "geoip-check/0.1.0",
                "Referer": "https://ipdata.co/",
                "Origin": "https://ipdata.co",
            }
            resp = await client.get(url, timeout=8.0, headers=headers)
            elapsed = (time.perf_counter() - start) * 1000.0
            if resp.status_code in (401, 403):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Invalid or unauthorized API key (or IP not in whitelist)",
                    response_time_ms=elapsed,
                )
            if resp.status_code == 429:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Rate limit exceeded (429)",
                    response_time_ms=elapsed,
                )
            resp.raise_for_status()
            data = resp.json()

            if "message" in data and "country_code" not in data:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("message", "Lookup failed"),
                    response_time_ms=elapsed,
                )

            asn_info = data.get("asn", {})
            asn_val = asn_info.get("asn") if isinstance(asn_info, dict) else None
            as_name = asn_info.get("name") if isinstance(asn_info, dict) else None
            company_info = data.get("company", {})
            company_name = company_info.get("name") if isinstance(company_info, dict) else None

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=data.get("country_code"),
                country_name=data.get("country_name"),
                region=data.get("region"),
                city=data.get("city"),
                postal=data.get("postal"),
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
                isp=company_name or as_name,
                org=company_name,
                as_number=asn_val,
                as_name=as_name,
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


class MaxMindWebProvider(GeoIPProvider):
    """MaxMind GeoIP2 Web Services Demo provider (HTTPS).

    Scrapes the demo CSRF token and requests a demo Bearer JWT to query the
    official GeoIP2 Precision City web endpoint.
    """
    name = "maxmind-web"

    def __init__(self, token: Optional[str] = None):
        import os
        self._custom_token = bool(token or os.environ.get("MAXMIND_DEMO_TOKEN"))
        self._token: Optional[str] = token or os.environ.get("MAXMIND_DEMO_TOKEN")
        self._lock = asyncio.Lock()

    async def _fetch_token(self, client: httpx.AsyncClient) -> str:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        r = await client.get("https://www.maxmind.com/en/geoip-web-services-demo", headers=headers, timeout=8.0)
        r.raise_for_status()

        import re
        csrf = None
        for pattern in [
            r"name=[\"\x27]csrf_token[\"\x27]\s+value=[\"\x27]([^\x27\"]+)[\"\x27]",
            r"value=[\"\x27]([^\x27\"]+)[\"\x27]\s+name=[\"\x27]csrf_token[\"\x27]",
            r"name=[\"\x27]csrf-token[\"\x27]\s+content=[\"\x27]([^\x27\"]+)[\"\x27]",
            r"content=[\"\x27]([^\x27\"]+)[\"\x27]\s+name=[\"\x27]csrf-token[\"\x27]",
            r"[\"\x27]csrfToken[\"\x27]\s*:\s*[\"\x27]([^\x27\"]+)[\"\x27]",
        ]:
            m = re.search(pattern, r.text, re.IGNORECASE)
            if m:
                csrf = m.group(1)
                break

        if not csrf:
            raise RuntimeError("Could not find CSRF token on MaxMind demo page")

        token_headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Origin": "https://www.maxmind.com",
            "Referer": "https://www.maxmind.com/en/geoip-web-services-demo",
            "X-CSRF-Token": csrf,
        }
        token_res = await client.post("https://www.maxmind.com/en/geoip2/demo/token", headers=token_headers, timeout=8.0)
        token_res.raise_for_status()
        token_data = token_res.json()
        token = token_data.get("token")
        if not token:
            raise RuntimeError("No token returned by MaxMind demo token endpoint")
        return token

    async def _get_token(self, client: httpx.AsyncClient) -> str:
        if self._token:
            return self._token
        async with self._lock:
            if self._token:
                return self._token
            self._token = await self._fetch_token(client)
            return self._token

    async def lookup(self, ip: str, client: httpx.AsyncClient) -> GeoResult:
        start = time.perf_counter()
        try:
            token = await self._get_token(client)
            geo_headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "*/*",
                "Authorization": f"Bearer {token}",
                "Origin": "https://www.maxmind.com",
                "Referer": "https://www.maxmind.com/",
            }
            url = f"https://geoip.maxmind.com/geoip/v2.1/city/{ip}?demo=1"
            resp = await client.get(url, headers=geo_headers, timeout=8.0)

            # Retry once if token expired and wasn't manually set
            if resp.status_code in (401, 403) and not self._custom_token:
                async with self._lock:
                    self._token = None
                token = await self._get_token(client)
                geo_headers["Authorization"] = f"Bearer {token}"
                resp = await client.get(url, headers=geo_headers, timeout=8.0)

            elapsed = (time.perf_counter() - start) * 1000.0

            if resp.status_code in (401, 403):
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Invalid or expired MaxMind demo token",
                    response_time_ms=elapsed,
                )
            if resp.status_code == 429:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message="Rate limit exceeded (429)",
                    response_time_ms=elapsed,
                )

            resp.raise_for_status()
            data = resp.json()

            if "error" in data:
                return GeoResult(
                    provider=self.name,
                    ip=ip,
                    success=False,
                    error_message=data.get("error", "Lookup failed"),
                    response_time_ms=elapsed,
                )

            country_info = data.get("country") or data.get("registered_country") or {}
            country_code = country_info.get("iso_code")
            country_name = country_info.get("names", {}).get("en")
            city = data.get("city", {}).get("names", {}).get("en")
            subdivisions = data.get("subdivisions", [])
            region = subdivisions[0].get("names", {}).get("en") if subdivisions else None
            postal = data.get("postal", {}).get("code")
            location = data.get("location", {})
            lat = location.get("latitude")
            lon = location.get("longitude")

            traits = data.get("traits", {})
            isp = traits.get("isp") or traits.get("organization")
            org = traits.get("organization") or traits.get("isp")
            asn_val = traits.get("autonomous_system_number")
            asn_str = f"AS{asn_val}" if asn_val and not str(asn_val).startswith("AS") else (str(asn_val) if asn_val else None)
            as_name = traits.get("autonomous_system_organization")

            return GeoResult(
                provider=self.name,
                ip=ip,
                country_code=country_code,
                country_name=country_name,
                region=region,
                city=city,
                postal=postal,
                latitude=lat,
                longitude=lon,
                isp=isp,
                org=org,
                as_number=asn_str,
                as_name=as_name,
                response_time_ms=elapsed,
                success=True,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000.0
            return GeoResult(
                provider=self.name,
                ip=ip,
                success=False,
                error_message=str(e),
                response_time_ms=elapsed,
            )


DEFAULT_PROVIDERS: List[GeoIPProvider] = [
    IpWhoisProvider(),
    DbIpProvider(),
    Ip2LocationIoProvider(),
    RipeStatGeolocProvider(),
    GeoIpLookupProvider(),
    FreeIpApiProvider(),
    IpInfoProvider(),
    IpApiCoProvider(),
    CountryIsProvider(),
    IpDataProvider(),
    MaxMindWebProvider(),
]


async def query_all_providers(
    ip: str,
    providers: Optional[List[GeoIPProvider]] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, GeoResult]:
    """Query multiple GeoIP providers concurrently for a single IP."""
    if providers is None:
        providers = DEFAULT_PROVIDERS

    close_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)
        close_client = True

    try:
        tasks = [p.lookup(ip, client) for p in providers]
        results_list = await asyncio.gather(*tasks, return_exceptions=False)
        return {res.provider: res for res in results_list}
    finally:
        if close_client:
            await client.aclose()
