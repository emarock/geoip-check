"""
Tests for GeoIP provider response parsing.
"""

import pytest
import httpx
from geoip_check.providers import IpWhoisProvider, GeoIpLookupProvider, FreeIpApiProvider, CountryIsProvider


@pytest.mark.asyncio
async def test_ipwhois_provider_parsing(monkeypatch):
    provider = IpWhoisProvider()
    mock_data = {
        "success": True,
        "country": "Italy",
        "country_code": "IT",
        "region": "Lombardy",
        "city": "Milan",
        "latitude": 45.4642,
        "longitude": 9.1900,
        "connection": {
            "asn": 213677,
            "org": "Broadband Provider S.p.A.",
            "isp": "Broadband Provider S.p.A."
        }
    }

    class MockResp:
        status_code = 200
        def json(self):
            return mock_data

    async def mock_get(*args, **kwargs):
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await provider.lookup("178.99.0.1", client)
        assert res.success
        assert res.country_code == "IT"
        assert res.city == "Milan"
        assert res.as_number == "AS213677"
        assert res.isp == "Broadband Provider S.p.A."


@pytest.mark.asyncio
async def test_geoiplookup_provider_parsing(monkeypatch):
    provider = GeoIpLookupProvider()
    mock_data = {
        "success": True,
        "country_code": "GB",
        "country_name": "United Kingdom",
        "city": "Hatfield",
        "region": "England",
        "isp": "MBB-POOLS",
        "org": "MBB Pools",
        "asn_number": 0
    }

    class MockResp:
        status_code = 200
        def raise_for_status(self):
            pass
        def json(self):
            return mock_data

    async def mock_get(*args, **kwargs):
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await provider.lookup("178.99.0.1", client)
        assert res.success
        assert res.country_code == "GB"
        assert res.city == "Hatfield"
        assert res.isp == "MBB-POOLS"


@pytest.mark.asyncio
async def test_ipdata_provider_parsing(monkeypatch):
    from geoip_check.providers import IpDataProvider
    provider = IpDataProvider(api_key="dummy-test-key")
    mock_data = {
        "ip": "178.99.0.1",
        "country_name": "Italy",
        "country_code": "IT",
        "region": "Lombardy",
        "city": "Milan",
        "postal": "20121",
        "latitude": 45.4642,
        "longitude": 9.1900,
        "asn": {
            "asn": "AS213677",
            "name": "Broadband Provider S.p.A.",
        },
        "company": {
            "name": "Broadband Provider S.p.A.",
        }
    }

    class MockResp:
        status_code = 200
        def raise_for_status(self):
            pass
        def json(self):
            return mock_data

    async def mock_get(*args, **kwargs):
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await provider.lookup("178.99.0.1", client)
        assert res.success
        assert res.country_code == "IT"
        assert res.city == "Milan"
        assert res.as_number == "AS213677"
        assert res.isp == "Broadband Provider S.p.A."
