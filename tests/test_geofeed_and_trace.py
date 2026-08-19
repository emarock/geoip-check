"""
Tests for RFC 8805 geofeed parser and client trace logic.
"""

import pytest
import httpx
from geoip_check.geofeed import extract_geofeed_urls_from_remarks, fetch_and_parse_geofeed, check_rfc8805_geofeed
from geoip_check.client_trace import trace_cloudflare, trace_netflix_fast


def test_extract_geofeed_urls():
    remarks = [
        "Network infrastructure",
        "Geofeed https://geofeed.example.com/geofeed.csv",
        "Contact: admin@example.com"
    ]
    urls = extract_geofeed_urls_from_remarks(remarks)
    assert len(urls) == 1
    assert urls[0] == "https://geofeed.example.com/geofeed.csv"


@pytest.mark.asyncio
async def test_parse_geofeed_mock(monkeypatch):
    csv_content = """# RFC 8805 Geofeed
178.99.0.0/16,IT,IT-25,Milan,20121
192.0.2.0/24,US,US-CA,San Jose,95134
"""
    class MockResp:
        status_code = 200
        text = csv_content
        def raise_for_status(self):
            pass

    async def mock_get(*args, **kwargs):
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        entries = await fetch_and_parse_geofeed("https://example.com/geofeed.csv", client)
        assert len(entries) == 2
        assert entries[0].prefix == "178.99.0.0/16"
        assert entries[0].country_code == "IT"
        assert entries[0].city == "Milan"

        check_res = await check_rfc8805_geofeed("178.99.0.1", remarks=["Geofeed https://example.com/geofeed.csv"], client=client)
        assert check_res.has_geofeed_link
        assert check_res.matching_entry is not None
        assert check_res.matching_entry.country_code == "IT"

        # Direct geofeed_url test (RFC 9092)
        check_direct = await check_rfc8805_geofeed("178.99.0.1", geofeed_url="https://example.com/geofeed.csv", client=client)
        assert check_direct.has_geofeed_link
        assert check_direct.matching_entry is not None
        assert check_direct.matching_entry.country_code == "IT"


@pytest.mark.asyncio
async def test_trace_cloudflare_mock(monkeypatch):
    trace_raw = """fl=525f184
h=www.cloudflare.com
ip=178.99.0.1
colo=MXP
loc=IT
tls=TLSv1.3
http=http/2
"""
    class MockResp:
        status_code = 200
        text = trace_raw
        def raise_for_status(self):
            pass

    async def mock_get(*args, **kwargs):
        return MockResp()

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "get", mock_get)
        res = await trace_cloudflare(client)
        assert res.success
        assert res.client_ip == "178.99.0.1"
        assert res.country_code == "IT"
        assert res.edge_colo == "MXP"
