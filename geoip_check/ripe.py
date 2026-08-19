"""
Client for official RIPE NCC registry data via RDAP and RIPE Stat APIs.
"""

import time
from typing import Optional
import httpx

from .models import RipeRegistrationInfo

RIPE_RDAP_BASE = "https://rdap.db.ripe.net/ip"
RIPE_STAT_WHOIS_BASE = "https://stat.ripe.net/data/whois/data.json"
RIPE_STAT_ROUTING_BASE = "https://stat.ripe.net/data/routing-status/data.json"


async def fetch_ripe_rdap(client: httpx.AsyncClient, ip: str) -> Optional[RipeRegistrationInfo]:
    """Fetch registration info from RIPE RDAP endpoint."""
    url = f"{RIPE_RDAP_BASE}/{ip}"
    try:
        resp = await client.get(url, timeout=10.0, headers={"Accept": "application/rdap+json"})
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        data = resp.json()

        inetnum = data.get("handle")
        netname = data.get("name")
        country = data.get("country")
        
        # Remarks / descriptions
        remarks = []
        descr = []
        for r in data.get("remarks", []):
            title = r.get("title", "")
            desc_lines = r.get("description", [])
            if title.lower() in ("description", "descr"):
                descr.extend(desc_lines)
            else:
                remarks.extend(desc_lines)

        # Links (RFC 9092 Geofeed link)
        geofeed_url = None
        for link in data.get("links", []):
            rel = str(link.get("rel", "")).lower()
            l_type = str(link.get("type", "")).lower()
            href = link.get("href")
            if (rel == "geofeed" or "geofeed" in l_type) and href:
                geofeed_url = href
                break

        # Entities
        org_name = None
        org_handle = None
        mnt_by = []
        for entity in data.get("entities", []):
            roles = entity.get("roles", [])
            handle = entity.get("handle")
            vcard = entity.get("vcardArray", [])
            name = None
            if len(vcard) > 1 and isinstance(vcard[1], list):
                for item in vcard[1]:
                    if item[0] == "fn":
                        name = item[3]
                        break
            
            if "registrant" in roles or "administrative" in roles:
                if not org_name and name:
                    org_name = name
                if not org_handle and handle:
                    org_handle = handle
            if "maintainer" in roles and handle:
                mnt_by.append(handle)

        # Events (last modified, registration)
        last_modified = None
        for ev in data.get("events", []):
            if ev.get("eventAction") == "last changed":
                last_modified = ev.get("eventDate")
            elif not last_modified and ev.get("eventAction") == "registration":
                last_modified = ev.get("eventDate")

        return RipeRegistrationInfo(
            ip=ip,
            inetnum=inetnum,
            netname=netname,
            descr=descr,
            country=country,
            org=org_handle,
            org_name=org_name,
            status=data.get("type"),
            mnt_by=mnt_by,
            last_modified=last_modified,
            remarks=remarks,
            rdap_url=url,
            geofeed_url=geofeed_url,
            success=True,
        )
    except Exception as e:
        return None


async def fetch_ripe_stat_whois(client: httpx.AsyncClient, ip: str) -> Optional[RipeRegistrationInfo]:
    """Fetch registration info from RIPE Stat Whois data API."""
    url = f"{RIPE_STAT_WHOIS_BASE}?resource={ip}"
    try:
        resp = await client.get(url, timeout=10.0)
        resp.raise_for_status()
        data = resp.json().get("data", {})
        records = data.get("records", [])

        inetnum = None
        netname = None
        descr = []
        country = None
        org = None
        status = None
        mnt_by = []
        last_modified = None
        remarks = []
        geofeed_url = None

        # Records are grouped by object type
        for rec in records:
            for attr in rec:
                key = attr.get("key", "").lower()
                val = attr.get("value", "")
                if key == "inetnum" and not inetnum:
                    inetnum = val
                elif key == "netname" and not netname:
                    netname = val
                elif key == "descr":
                    descr.append(val)
                elif key == "country" and not country:
                    country = val
                elif key == "org" and not org:
                    org = val
                elif key == "status" and not status:
                    status = val
                elif key == "mnt-by":
                    mnt_by.append(val)
                elif key in ("last-modified", "changed") and not last_modified:
                    last_modified = val
                elif key == "remarks":
                    remarks.append(val)
                elif key == "geofeed" and not geofeed_url:
                    geofeed_url = val

        if inetnum or country or netname:
            return RipeRegistrationInfo(
                ip=ip,
                inetnum=inetnum,
                netname=netname,
                descr=descr,
                country=country,
                org=org,
                status=status,
                mnt_by=mnt_by,
                last_modified=last_modified,
                remarks=remarks,
                geofeed_url=geofeed_url,
                success=True,
            )
        return None
    except Exception as e:
        return None


async def fetch_ripe_routing_status(client: httpx.AsyncClient, ip: str) -> Optional[str]:
    """Fetch routing origin AS from RIPE Stat routing status API."""
    url = f"{RIPE_STAT_ROUTING_BASE}?resource={ip}"
    try:
        resp = await client.get(url, timeout=10.0)
        resp.raise_for_status()
        data = resp.json().get("data", {})
        origins = data.get("origins", [])
        if origins:
            return ", ".join(origins)
        return None
    except Exception:
        return None


async def get_ripe_info(ip: str, client: Optional[httpx.AsyncClient] = None) -> RipeRegistrationInfo:
    """
    Get consolidated official RIPE registration details for an IP address.
    Tries RDAP first, then falls back to or enriches with RIPE Stat.
    """
    close_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)
        close_client = True

    try:
        info = await fetch_ripe_rdap(client, ip)
        if not info:
            info = await fetch_ripe_stat_whois(client, ip)

        if not info:
            info = RipeRegistrationInfo(
                ip=ip,
                success=False,
                error_message="Could not retrieve registration info from RIPE RDAP/Stat",
            )
        else:
            # Enrich with routing origin AS
            route_origin = await fetch_ripe_routing_status(client, ip)
            if route_origin:
                info.route_origin = route_origin

            # Check RFC 8805 / RFC 9092 geofeed
            from .geofeed import check_rfc8805_geofeed
            geofeed_res = await check_rfc8805_geofeed(
                ip,
                remarks=info.remarks,
                geofeed_url=info.geofeed_url,
                client=client,
            )
            info.geofeed_url = geofeed_res.geofeed_url
            info.geofeed_status = geofeed_res.status_message

        return info
    finally:
        if close_client:
            await client.aclose()
