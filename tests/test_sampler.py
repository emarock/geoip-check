"""
Tests for sampler and CIDR generation.
"""

from geoip_check.sampler import sample_ips_from_cidr, parse_target_ips


def test_sample_ips_from_cidr_slash_16():
    ips = sample_ips_from_cidr("178.99.0.0/16", sample_count=5, sample_per_subnet=24)
    assert len(ips) == 5
    for ip in ips:
        assert ip.startswith("178.99.")


def test_sample_ips_from_cidr_single_host():
    ips = sample_ips_from_cidr("178.99.0.1/32")
    assert ips == ["178.99.0.1"]


def test_parse_target_ips_mixed():
    targets = ["178.99.1.1", "178.99.2.0/24", "178.99.1.1"]
    parsed = parse_target_ips(targets, max_samples=3, sample_per_subnet=24)
    assert "178.99.1.1" in parsed
    # Duplicates removed
    assert parsed.count("178.99.1.1") == 1
    assert len(parsed) <= 4
