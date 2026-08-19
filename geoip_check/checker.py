"""
Orchestrator for RIPE and GeoIP checks with discrepancy analysis and pooling.
"""

import asyncio
from typing import List, Optional, Callable, Dict
import httpx

from .models import RipeRegistrationInfo, GeoResult, IpCheckReport, PoolCheckReport
from .ripe import get_ripe_info
from .providers import query_all_providers, GeoIPProvider, DEFAULT_PROVIDERS


async def check_single_ip(
    ip: str,
    providers: Optional[List[GeoIPProvider]] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> IpCheckReport:
    """Run full RIPE and multi-provider GeoIP check on a single IP address."""
    close_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)
        close_client = True

    try:
        # Run RIPE lookup and GeoIP lookups concurrently
        ripe_task = get_ripe_info(ip, client=client)
        geo_task = query_all_providers(ip, providers=providers, client=client)

        ripe_info, geo_results = await asyncio.gather(ripe_task, geo_task)

        return IpCheckReport(
            ip=ip,
            ripe=ripe_info,
            geo_results=geo_results,
        )
    finally:
        if close_client:
            await client.aclose()


async def check_ip_pool(
    ips: List[str],
    target_name: str = "Pool",
    providers: Optional[List[GeoIPProvider]] = None,
    concurrency: int = 4,
    delay_between_batches: float = 0.5,
    progress_callback: Optional[Callable[[int, int, IpCheckReport], None]] = None,
) -> PoolCheckReport:
    """
    Check a list/pool of IP addresses with concurrency limits and progress tracking.
    """
    if providers is None:
        providers = DEFAULT_PROVIDERS

    semaphore = asyncio.Semaphore(concurrency)
    client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)

    results: List[IpCheckReport] = []
    completed_count = 0
    total = len(ips)

    async def _worker(ip: str) -> IpCheckReport:
        nonlocal completed_count
        async with semaphore:
            res = await check_single_ip(ip, providers=providers, client=client)
            completed_count += 1
            if progress_callback:
                progress_callback(completed_count, total, res)
            if delay_between_batches > 0:
                await asyncio.sleep(delay_between_batches)
            return res

    try:
        tasks = [_worker(ip) for ip in ips]
        results = await asyncio.gather(*tasks)
    finally:
        await client.aclose()

    # Aggregate pool statistics
    country_counts_by_provider: Dict[str, Dict[str, int]] = {}
    for p in providers:
        country_counts_by_provider[p.name] = {}

    discrepancy_ips = []
    ripe_country = None

    for report in results:
        if report.ripe and report.ripe.country and not ripe_country:
            ripe_country = report.ripe.country.upper()

        if report.has_discrepancy:
            discrepancy_ips.append(report.ip)

        for p_name, geo in report.geo_results.items():
            if p_name not in country_counts_by_provider:
                country_counts_by_provider[p_name] = {}
            
            c = geo.country_code.upper() if geo.success and geo.country_code else "UNKNOWN/FAILED"
            country_counts_by_provider[p_name][c] = country_counts_by_provider[p_name].get(c, 0) + 1

    return PoolCheckReport(
        target=target_name,
        total_ips_sampled=total,
        results=results,
        ripe_country=ripe_country,
        country_counts_by_provider=country_counts_by_provider,
        discrepancy_ips=discrepancy_ips,
    )
