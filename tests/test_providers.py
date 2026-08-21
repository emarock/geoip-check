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


@pytest.mark.asyncio
async def test_maxmind_web_provider_parsing_with_token(monkeypatch):
    from geoip_check.providers import MaxMindWebProvider
    provider = MaxMindWebProvider(token="mock-token-xyz")
    mock_data = {
        "city": {"names": {"en": "Formia"}},
        "country": {"iso_code": "IT", "names": {"en": "Italy"}},
        "subdivisions": [{"names": {"en": "Lazio"}}],
        "postal": {"code": "04023"},
        "location": {"latitude": 41.2549, "longitude": 13.6110},
        "traits": {
            "autonomous_system_number": 213677,
            "autonomous_system_organization": "Fibercop S.p.A.",
            "isp": "Fibercop",
            "organization": "Fibercop",
        },
    }

    class MockResp:
        status_code = 200
        def raise_for_status(self):
            pass
        def json(self):
            return mock_data

    async def mock_get(url, *args, **kwargs):
        assert "geoip.maxmind.com" in url
        assert kwargs.get("headers", {}).get("Authorization") == "Bearer mock-token-xyz"
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await provider.lookup("178.99.0.1", client)
        assert res.success
        assert res.country_code == "IT"
        assert res.country_name == "Italy"
        assert res.city == "Formia"
        assert res.region == "Lazio"
        assert res.postal == "04023"
        assert res.latitude == 41.2549
        assert res.longitude == 13.6110
        assert res.as_number == "AS213677"
        assert res.as_name == "Fibercop S.p.A."
        assert res.isp == "Fibercop"


@pytest.mark.asyncio
async def test_maxmind_web_provider_auto_token_flow(monkeypatch):
    from geoip_check.providers import MaxMindWebProvider
    provider = MaxMindWebProvider()

    html_content = '<input type="hidden" value="sample_csrf_12345" name="csrf_token" />'
    geo_data = {
        "registered_country": {"iso_code": "AU", "names": {"en": "Australia"}},
        "traits": {
            "autonomous_system_number": 13335,
            "autonomous_system_organization": "Cloudflare, Inc.",
            "isp": "Cloudflare",
        },
    }

    class MockHtmlResp:
        status_code = 200
        text = html_content
        def raise_for_status(self):
            pass

    class MockTokenResp:
        status_code = 201
        def raise_for_status(self):
            pass
        def json(self):
            return {"token": "generated_jwt_token_999"}

    class MockGeoResp:
        status_code = 200
        def raise_for_status(self):
            pass
        def json(self):
            return geo_data

    async def mock_get(url, *args, **kwargs):
        if "geoip-web-services-demo" in url:
            return MockHtmlResp()
        elif "geoip.maxmind.com" in url:
            assert kwargs.get("headers", {}).get("Authorization") == "Bearer generated_jwt_token_999"
            return MockGeoResp()
        raise ValueError(f"Unexpected GET URL: {url}")

    async def mock_post(url, *args, **kwargs):
        if "demo/token" in url:
            assert kwargs.get("headers", {}).get("X-CSRF-Token") == "sample_csrf_12345"
            return MockTokenResp()
        raise ValueError(f"Unexpected POST URL: {url}")

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        monkeypatch.setattr(client, "post", mock_post)
        res = await provider.lookup("1.1.1.1", client)
        assert res.success
        assert res.country_code == "AU"
        assert res.as_number == "AS13335"
        assert res.isp == "Cloudflare"


@pytest.mark.asyncio
async def test_maxmind_web_provider_rate_limit(monkeypatch):
    from geoip_check.providers import MaxMindWebProvider
    provider = MaxMindWebProvider(token="test-token")

    class MockRateLimitResp:
        status_code = 429

    async def mock_get(url, *args, **kwargs):
        return MockRateLimitResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await provider.lookup("8.8.8.8", client)
        assert not res.success
        assert "Rate limit exceeded" in res.error_message
