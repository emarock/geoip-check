"""
Data models for RIPE registration and GeoIP query results.
"""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class RipeRegistrationInfo(BaseModel):
    """Structured information retrieved from RIPE NCC (RDAP / RIPE Stat)."""
    ip: str
    inetnum: Optional[str] = None
    netname: Optional[str] = None
    descr: List[str] = Field(default_factory=list)
    country: Optional[str] = None  # Expected 2-letter ISO country code (e.g. IT)
    org: Optional[str] = None
    org_name: Optional[str] = None
    status: Optional[str] = None
    mnt_by: List[str] = Field(default_factory=list)
    route_origin: Optional[str] = None  # e.g., AS3269, AS61175
    last_modified: Optional[str] = None
    remarks: List[str] = Field(default_factory=list)
    rdap_url: Optional[str] = None
    geofeed_url: Optional[str] = None
    geofeed_status: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None


class GeoResult(BaseModel):
    """Geolocation result from a specific GeoIP provider."""
    provider: str
    ip: str
    country_code: Optional[str] = None  # 2-letter ISO code (e.g. IT, GB)
    country_name: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    postal: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    isp: Optional[str] = None
    org: Optional[str] = None
    as_number: Optional[str] = None
    as_name: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None
    response_time_ms: Optional[float] = None


class IpCheckReport(BaseModel):
    """Aggregated analysis report for a single IP address."""
    ip: str
    ripe: Optional[RipeRegistrationInfo] = None
    geo_results: Dict[str, GeoResult] = Field(default_factory=dict)
    
    @property
    def ripe_country(self) -> Optional[str]:
        if self.ripe and self.ripe.country:
            return self.ripe.country.upper()
        return None

    @property
    def discrepancies(self) -> List[str]:
        """List of providers that report a country different from RIPE country."""
        expected = self.ripe_country
        if not expected:
            return []
        
        mismatches = []
        for name, res in self.geo_results.items():
            if res.success and res.country_code:
                if res.country_code.upper() != expected:
                    mismatches.append(f"{name} (reports {res.country_code.upper()}, expected {expected})")
        return mismatches

    @property
    def has_discrepancy(self) -> bool:
        return len(self.discrepancies) > 0


class PoolCheckReport(BaseModel):
    """Summary report for a pool or list of IP addresses."""
    target: str  # e.g., '178.99.0.0/16' or list of IPs
    total_ips_sampled: int = 0
    results: List[IpCheckReport] = Field(default_factory=list)
    ripe_country: Optional[str] = None
    country_counts_by_provider: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    discrepancy_ips: List[str] = Field(default_factory=list)
