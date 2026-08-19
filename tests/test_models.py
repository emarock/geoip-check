"""
Tests for data models and discrepancy logic.
"""

from geoip_check.models import RipeRegistrationInfo, GeoResult, IpCheckReport


def test_discrepancy_detection_match():
    ripe = RipeRegistrationInfo(ip="178.99.0.1", country="IT", netname="FIBERCOP-NET")
    res1 = GeoResult(provider="ip-api.com", ip="178.99.0.1", country_code="IT", success=True)
    res2 = GeoResult(provider="ipwhois.app", ip="178.99.0.1", country_code="IT", success=True)

    report = IpCheckReport(
        ip="178.99.0.1",
        ripe=ripe,
        geo_results={"ip-api.com": res1, "ipwhois.app": res2},
    )
    assert not report.has_discrepancy
    assert len(report.discrepancies) == 0


def test_discrepancy_detection_mismatch():
    ripe = RipeRegistrationInfo(ip="178.99.0.1", country="IT", netname="FIBERCOP-NET")
    res1 = GeoResult(provider="ip-api.com", ip="178.99.0.1", country_code="GB", success=True)
    res2 = GeoResult(provider="ipwhois.app", ip="178.99.0.1", country_code="IT", success=True)

    report = IpCheckReport(
        ip="178.99.0.1",
        ripe=ripe,
        geo_results={"ip-api.com": res1, "ipwhois.app": res2},
    )
    assert report.has_discrepancy
    assert len(report.discrepancies) == 1
    assert "ip-api.com (reports GB, expected IT)" in report.discrepancies[0]
