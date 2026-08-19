"""
Tests for RIPE RDAP and RIPE Stat parser logic.
"""

import pytest
import httpx
from geoip_check.ripe import fetch_ripe_rdap, fetch_ripe_stat_whois, get_ripe_info


@pytest.mark.asyncio
async def test_fetch_ripe_rdap_mock(monkeypatch):
    sample_rdap_response = {
        "handle": "178.99.0.0 - 178.99.255.255",
        "name": "IT-ISP-EXAMPLE-2026",
        "country": "IT",
        "type": "ALLOCATED PA",
        "entities": [
            {
                "handle": "ISP-CONTACT",
                "roles": ["registrant"],
                "vcardArray": ["vcard", [["fn", {}, "text", "Example Broadband S.p.A."]]]
            }
        ],
        "events": [
            {"eventAction": "last changed", "eventDate": "2026-08-06T11:45:33Z"}
        ]
    }

    class MockResponse:
        status_code = 200
        def json(self):
            return sample_rdap_response
        def raise_for_status(self):
            pass

    async def mock_get(*args, **kwargs):
        return MockResponse()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        info = await fetch_ripe_rdap(client, "178.99.0.1")
        assert info is not None
        assert info.inetnum == "178.99.0.0 - 178.99.255.255"
        assert info.netname == "IT-ISP-EXAMPLE-2026"
        assert info.country == "IT"
        assert info.org_name == "Example Broadband S.p.A."
        assert info.last_modified == "2026-08-06T11:45:33Z"


@pytest.mark.asyncio
async def test_fetch_ripe_rdap_with_geofeed_link(monkeypatch):
    sample_rdap_response = {
        "handle": "178.99.0.0 - 178.99.255.255",
        "name": "IT-FIBERCOP-SPA-20091118",
        "country": "IT",
        "type": "ALLOCATED PA",
        "links": [
            {
                "value": "https://rdap.db.ripe.net/ip/178.99.0.1",
                "rel": "geofeed",
                "href": "https://market.fibercop.com/wp-content/uploads/2026/08/geofeed.csv",
                "type": "application/geofeed+csv",
            }
        ],
    }

    class MockResponse:
        status_code = 200
        def json(self):
            return sample_rdap_response
        def raise_for_status(self):
            pass

    async def mock_get(*args, **kwargs):
        return MockResponse()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        info = await fetch_ripe_rdap(client, "178.99.0.1")
        assert info is not None
        assert info.geofeed_url == "https://market.fibercop.com/wp-content/uploads/2026/08/geofeed.csv"


@pytest.mark.asyncio
async def test_fetch_ripe_stat_whois_with_geofeed(monkeypatch):
    sample_whois_response = {
        "data": {
            "records": [
                [
                    {"key": "inetnum", "value": "178.99.0.0/16"},
                    {"key": "netname", "value": "IT-FIBERCOP-SPA-20091118"},
                    {"key": "country", "value": "IT"},
                    {"key": "geofeed", "value": "https://example.com/geofeed.csv"},
                    {"key": "status", "value": "ALLOCATED PA"},
                ]
            ]
        }
    }

    class MockResponse:
        status_code = 200
        def json(self):
            return sample_whois_response
        def raise_for_status(self):
            pass

    async def mock_get(*args, **kwargs):
        return MockResponse()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        info = await fetch_ripe_stat_whois(client, "178.99.0.1")
        assert info is not None
        assert info.geofeed_url == "https://example.com/geofeed.csv"
        assert info.country == "IT"
