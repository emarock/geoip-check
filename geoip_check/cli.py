"""
Command Line Interface (CLI) for geoip-check.
"""

import sys
import json
import csv
import asyncio
from typing import List, Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn

from .models import IpCheckReport, PoolCheckReport
from .checker import check_single_ip, check_ip_pool
from .sampler import parse_target_ips
from .providers import (
    DEFAULT_PROVIDERS,
    IpInfoProvider,
    Ip2LocationIoProvider,
    IpDataProvider,
    MaxMindMmdbProvider,
    GeoIPProvider,
)
from .client_trace import run_client_trace

app = typer.Typer(
    name="geoip-check",
    help="Check official RIPE NCC registration and compare multi-provider public geolocation.",
    add_completion=False,
)
console = Console()


def build_provider_list(
    ipinfo_token: Optional[str] = None,
    ip2location_key: Optional[str] = None,
    ipdata_key: Optional[str] = None,
    mmdb_path: Optional[str] = None,
) -> List[GeoIPProvider]:
    """Assemble configured list of GeoIP providers."""
    providers = list(DEFAULT_PROVIDERS)
    
    if ipinfo_token:
        providers = [p for p in providers if p.name != "ipinfo.io"] + [IpInfoProvider(token=ipinfo_token)]

    if ip2location_key:
        providers = [p for p in providers if p.name != "ip2location.io"] + [Ip2LocationIoProvider(api_key=ip2location_key)]

    if ipdata_key:
        providers = [p for p in providers if p.name != "ipdata.co"] + [IpDataProvider(api_key=ipdata_key)]

    if mmdb_path:
        providers.append(MaxMindMmdbProvider(mmdb_path=mmdb_path))

    return providers


def format_single_report(report: IpCheckReport) -> None:
    """Render a comprehensive visual report for a single IP check."""
    ripe = report.ripe
    ripe_country = report.ripe_country or "UNKNOWN"

    # RIPE NCC Summary Box
    ripe_text = Text()
    if ripe and ripe.success:
        ripe_text.append("Inetnum:          ", style="bold cyan")
        ripe_text.append(f"{ripe.inetnum or 'N/A'}\n")
        ripe_text.append("Netname:          ", style="bold cyan")
        ripe_text.append(f"{ripe.netname or 'N/A'}\n")
        ripe_text.append("Country (RIPE):   ", style="bold cyan")
        ripe_text.append(f" {ripe_country} ", style="bold black on green" if ripe_country == "IT" else "bold white on blue")
        ripe_text.append("\n")
        ripe_text.append("Organization:     ", style="bold cyan")
        ripe_text.append(f"{ripe.org_name or ripe.org or 'N/A'}\n")
        if ripe.descr:
            ripe_text.append("Description:      ", style="bold cyan")
            ripe_text.append(f"{', '.join(ripe.descr)}\n")
        if ripe.route_origin:
            ripe_text.append("Route Origin AS:  ", style="bold cyan")
            ripe_text.append(f"{ripe.route_origin}\n")
        if ripe.status:
            ripe_text.append("Status:           ", style="bold cyan")
            ripe_text.append(f"{ripe.status}\n")
        if ripe.last_modified:
            ripe_text.append("Last Modified:    ", style="bold cyan")
            ripe_text.append(f"{ripe.last_modified}\n")
        if ripe.geofeed_status:
            ripe_text.append("RFC 8805 Geofeed: ", style="bold cyan")
            if ripe.geofeed_url:
                ripe_text.append(f"{ripe.geofeed_status}\n", style="bold green")
            else:
                ripe_text.append(f"{ripe.geofeed_status}\n", style="yellow")
    else:
        err = ripe.error_message if ripe else "Failed"
        ripe_text.append(f"RIPE lookup failed: {err}", style="bold red")

    console.print(Panel(ripe_text, title=f"[bold yellow]RIPE NCC Official Registration: {report.ip}[/bold yellow]", expand=False))

    # Geolocation Providers Table
    table = Table(title=f"Public GeoIP Provider Lookups ({report.ip})", header_style="bold magenta")
    table.add_column("Provider", style="cyan", no_wrap=True)
    table.add_column("Country", style="bold")
    table.add_column("City / Region", style="white")
    table.add_column("ISP / Org", style="dim white")
    table.add_column("ASN", style="dim cyan")
    table.add_column("Latency", justify="right", style="dim")
    table.add_column("Status vs RIPE", justify="center")

    for p_name, geo in report.geo_results.items():
        if not geo.success:
            table.add_row(
                p_name,
                "[red]FAILED[/red]",
                "-",
                "-",
                "-",
                f"{geo.response_time_ms:.0f}ms" if geo.response_time_ms else "-",
                "[red]Error[/red]"
            )
            continue

        c_code = geo.country_code or "N/A"
        loc = []
        if geo.city:
            loc.append(geo.city)
        if geo.region and geo.region != geo.city:
            loc.append(geo.region)
        location_str = ", ".join(loc) if loc else "-"

        isp_org = geo.isp or geo.org or "-"
        asn = geo.as_number or "-"

        # Compare with RIPE country
        if ripe_country and c_code.upper() == ripe_country:
            status_str = "[bold green]MATCH (IT)[/bold green]" if ripe_country == "IT" else "[green]MATCH[/green]"
            country_display = f"[green]{c_code}[/green]"
        else:
            status_str = f"[bold red on white] MISMATCH ({c_code} != {ripe_country}) [/bold red on white]"
            country_display = f"[bold red]{c_code}[/bold red]"

        latency_str = f"{geo.response_time_ms:.0f}ms" if geo.response_time_ms is not None else "-"

        table.add_row(
            p_name,
            country_display,
            location_str,
            isp_org,
            asn,
            latency_str,
            status_str,
        )

    console.print(table)

    if report.has_discrepancy:
        console.print(f"[bold yellow]⚠️  Discrepancies detected:[/bold yellow] {len(report.discrepancies)} provider(s) still geolocate this IP outside of official RIPE registry country ({ripe_country}).")
        for disc in report.discrepancies:
            console.print(f"  • [red]{disc}[/red]")
    else:
        console.print(f"[bold green]✓ All responding GeoIP providers match official RIPE country ({ripe_country}).[/bold green]")
    console.print()


def export_reports_to_json(report: PoolCheckReport, filepath: str) -> None:
    """Export pool report to JSON file."""
    data = report.model_dump()
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    console.print(f"[green]Report exported to JSON:[/green] {filepath}")


def export_reports_to_csv(report: PoolCheckReport, filepath: str) -> None:
    """Export pool results to CSV file."""
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "IP",
            "RIPE_Country",
            "RIPE_Netname",
            "RIPE_Org",
            "Provider",
            "Provider_Country",
            "Provider_City",
            "Provider_ISP",
            "Provider_ASN",
            "Country_Match",
        ])
        for rep in report.results:
            ripe_c = rep.ripe_country or ""
            netname = rep.ripe.netname if rep.ripe else ""
            org = (rep.ripe.org_name or rep.ripe.org) if rep.ripe else ""
            for p_name, geo in rep.geo_results.items():
                if geo.success:
                    prov_c = geo.country_code or ""
                    match = "YES" if (ripe_c and prov_c.upper() == ripe_c.upper()) else "NO"
                    writer.writerow([
                        rep.ip,
                        ripe_c,
                        netname,
                        org,
                        p_name,
                        prov_c,
                        geo.city or "",
                        geo.isp or geo.org or "",
                        geo.as_number or "",
                        match,
                    ])
                else:
                    writer.writerow([
                        rep.ip,
                        ripe_c,
                        netname,
                        org,
                        p_name,
                        "ERROR",
                        "",
                        "",
                        "",
                        "ERROR",
                    ])
    console.print(f"[green]Report exported to CSV:[/green] {filepath}")


@app.command(name="check")
def check_cmd(
    target: str = typer.Argument("178.99.0.0/16", help="IP address or CIDR range (default: 178.99.0.0/16)"),
    samples: int = typer.Option(10, "--samples", "-n", help="Number of sample IPs to check if target is a CIDR"),
    sample_subnet: int = typer.Option(24, "--sample-subnet", "-s", help="Subnet mask size for sampling (e.g. 24 for /24s)"),
    concurrency: int = typer.Option(3, "--concurrency", "-c", help="Concurrent request limit"),
    delay: float = typer.Option(0.5, "--delay", "-d", help="Delay in seconds between provider queries to respect rate limits"),
    ipinfo_token: Optional[str] = typer.Option(None, "--ipinfo-token", help="Optional API token for ipinfo.io"),
    ip2location_key: Optional[str] = typer.Option(None, "--ip2location-key", help="Optional API key for ip2location.io"),
    ipdata_key: Optional[str] = typer.Option(None, "--ipdata-key", help="Optional API key for ipdata.co"),
    mmdb: Optional[str] = typer.Option(None, "--mmdb", help="Optional path to local MaxMind GeoLite2/GeoIP2 .mmdb file"),
    export_json: Optional[str] = typer.Option(None, "--export-json", help="Path to export report as JSON"),
    export_csv: Optional[str] = typer.Option(None, "--export-csv", help="Path to export report as CSV"),
):
    """
    Check RIPE registration and public geolocation for an IP or CIDR pool.
    """
    providers = build_provider_list(
        ipinfo_token=ipinfo_token,
        ip2location_key=ip2location_key,
        ipdata_key=ipdata_key,
        mmdb_path=mmdb,
    )

    # Determine if single IP or pool
    if "/" not in target and target.count(".") == 3:
        # Single IP mode
        console.print(f"\n[bold blue]Inspecting single IP:[/bold blue] [yellow]{target}[/yellow]...\n")
        report = asyncio.run(check_single_ip(target, providers=providers))
        format_single_report(report)
        if export_json:
            pool_rep = PoolCheckReport(target=target, total_ips_sampled=1, results=[report])
            export_reports_to_json(pool_rep, export_json)
        if export_csv:
            pool_rep = PoolCheckReport(target=target, total_ips_sampled=1, results=[report])
            export_reports_to_csv(pool_rep, export_csv)
        return

    # Pool / CIDR mode
    ips = parse_target_ips([target], max_samples=samples, sample_per_subnet=sample_subnet)
    console.print(f"\n[bold blue]Inspecting Pool:[/bold blue] [yellow]{target}[/yellow]")
    console.print(f"Sampled [bold green]{len(ips)}[/bold green] representative IP address(es) (step /24s: {sample_subnet}, max: {samples})\n")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"Checking {len(ips)} IPs across providers...", total=len(ips))

        def on_progress(done: int, total: int, rep: IpCheckReport):
            progress.update(task, completed=done, description=f"Checking {rep.ip} ({done}/{total})")

        pool_report = asyncio.run(
            check_ip_pool(
                ips=ips,
                target_name=target,
                providers=providers,
                concurrency=concurrency,
                delay_between_batches=delay,
                progress_callback=on_progress,
            )
        )

    console.print("\n")
    # Print individual reports if small batch
    if len(pool_report.results) <= 5:
        for rep in pool_report.results:
            format_single_report(rep)

    # Provider Breakdown Summary Table
    summary_table = Table(
        title=f"Geolocation Breakdown by Provider for {target} ({pool_report.total_ips_sampled} sampled IPs)",
        header_style="bold cyan",
    )
    summary_table.add_column("GeoIP Provider", style="bold magenta")
    summary_table.add_column("Country Distribution", style="white")
    summary_table.add_column("RIPE Match Rate", justify="right", style="bold")

    expected_country = pool_report.ripe_country or "IT"

    for p_name, dist in pool_report.country_counts_by_provider.items():
        total_p = sum(dist.values())
        dist_str_parts = []
        for c_code, count in sorted(dist.items(), key=lambda x: -x[1]):
            pct = (count / total_p * 100) if total_p > 0 else 0
            if c_code.upper() == expected_country:
                dist_str_parts.append(f"[green]{c_code}: {count} ({pct:.0f}%)[/green]")
            elif c_code in ("UK", "GB"):
                dist_str_parts.append(f"[bold red]{c_code}: {count} ({pct:.0f}%)[/bold red]")
            else:
                dist_str_parts.append(f"[yellow]{c_code}: {count} ({pct:.0f}%)[/yellow]")
        
        matches = dist.get(expected_country, 0)
        match_pct = (matches / total_p * 100) if total_p > 0 else 0
        match_style = "green" if match_pct == 100 else ("yellow" if match_pct >= 50 else "red")

        summary_table.add_row(
            p_name,
            ", ".join(dist_str_parts) if dist_str_parts else "[red]No responses[/red]",
            f"[{match_style}]{match_pct:.1f}% ({matches}/{total_p})[/{match_style}]",
        )

    console.print(summary_table)

    # Discrepancy Table
    if pool_report.discrepancy_ips:
        disc_table = Table(
            title=f"⚠️ Discrepant Sample IPs (Expected: {expected_country})",
            header_style="bold red",
        )
        disc_table.add_column("IP Address", style="bold cyan")
        disc_table.add_column("RIPE Country", style="green")
        disc_table.add_column("Mismatched Providers & Reported Country", style="yellow")

        for rep in pool_report.results:
            if rep.has_discrepancy:
                mismatches = []
                for p_name, geo in rep.geo_results.items():
                    if geo.success and geo.country_code and geo.country_code.upper() != expected_country:
                        mismatches.append(f"{p_name}: [bold red]{geo.country_code.upper()}[/bold red] ({geo.city or 'No city'})")
                disc_table.add_row(
                    rep.ip,
                    expected_country,
                    "; ".join(mismatches),
                )
        console.print(disc_table)
    else:
        console.print(f"[bold green]🎉 All sampled IPs ({len(ips)}) consistently geolocated in {expected_country} across all providers![/bold green]\n")

    # Exports
    if export_json:
        export_reports_to_json(pool_report, export_json)
    if export_csv:
        export_reports_to_csv(pool_report, export_csv)


@app.command(name="compare")
def compare_cmd(
    ips: List[str] = typer.Argument(..., help="List of specific IP addresses to compare"),
    ipinfo_token: Optional[str] = typer.Option(None, "--ipinfo-token", help="Optional API token for ipinfo.io"),
    ip2location_key: Optional[str] = typer.Option(None, "--ip2location-key", help="Optional API key for ip2location.io"),
    ipdata_key: Optional[str] = typer.Option(None, "--ipdata-key", help="Optional API key for ipdata.co"),
    mmdb: Optional[str] = typer.Option(None, "--mmdb", help="Optional path to local MaxMind GeoLite2/GeoIP2 .mmdb file"),
):
    """
    Compare multiple specific IP addresses side-by-side.
    """
    providers = build_provider_list(
        ipinfo_token=ipinfo_token,
        ip2location_key=ip2location_key,
        ipdata_key=ipdata_key,
        mmdb_path=mmdb,
    )

    for ip in ips:
        report = asyncio.run(check_single_ip(ip, providers=providers))
        format_single_report(report)


@app.command(name="myip")
def myip_cmd(
    ipinfo_token: Optional[str] = typer.Option(None, "--ipinfo-token", help="Optional API token for ipinfo.io"),
    ip2location_key: Optional[str] = typer.Option(None, "--ip2location-key", help="Optional API key for ip2location.io"),
    ipdata_key: Optional[str] = typer.Option(None, "--ipdata-key", help="Optional API key for ipdata.co"),
    mmdb: Optional[str] = typer.Option(None, "--mmdb", help="Optional path to local MaxMind GeoLite2/GeoIP2 .mmdb file"),
):
    """
    Diagnose active connection: Trace how Cloudflare CDN and Netflix Open Connect see your current IP.
    """
    console.print("\n[bold blue]Running Active Client Diagnostic Trace (Cloudflare CDN + Netflix Open Connect)...[/bold blue]\n")
    trace_report = asyncio.run(run_client_trace())

    detected_ip = None

    # Cloudflare Panel
    cf = trace_report.cloudflare
    cf_text = Text()
    if cf.success:
        detected_ip = cf.client_ip
        cf_text.append("Client Public IP:   ", style="bold cyan")
        cf_text.append(f"{cf.client_ip}\n")
        cf_text.append("Cloudflare Country: ", style="bold cyan")
        cf_text.append(f" {cf.country_code} ", style="bold black on green" if cf.country_code == "IT" else "bold white on blue")
        cf_text.append("\n")
        cf_text.append("Edge PoP (Colo):    ", style="bold cyan")
        cf_text.append(f"{cf.edge_colo}\n")
        cf_text.append("HTTP / TLS:         ", style="bold cyan")
        cf_text.append(f"{cf.http_version} / {cf.tls_version}\n")
    else:
        cf_text.append(f"Cloudflare trace error: {cf.error_message}", style="bold red")

    console.print(Panel(cf_text, title="[bold magenta]Cloudflare CDN Edge Trace[/bold magenta]", expand=False))

    # Netflix Panel
    nflx = trace_report.netflix
    nflx_text = Text()
    if nflx.success:
        if not detected_ip:
            detected_ip = nflx.client_ip
        nflx_text.append("Client IP:          ", style="bold cyan")
        nflx_text.append(f"{nflx.client_ip} (ASN {nflx.client_asn or 'N/A'})\n")
        nflx_text.append("Netflix Country:    ", style="bold cyan")
        nflx_text.append(f" {nflx.client_country} ", style="bold black on green" if nflx.client_country == "IT" else "bold white on blue")
        nflx_text.append(f" (City: {nflx.client_city or 'N/A'})\n")
        if nflx.serving_oca_locations:
            nflx_text.append("Serving OCAs:       ", style="bold cyan")
            oca_summary = [f"{o['city']}, {o['country']}" for o in nflx.serving_oca_locations[:3]]
            nflx_text.append(f"{'; '.join(oca_summary)}\n")
    else:
        nflx_text.append(f"Netflix/Fast.com error: {nflx.error_message}", style="bold red")

    console.print(Panel(nflx_text, title="[bold red]Netflix Open Connect (OCA) Geolocation[/bold red]", expand=False))

    # Also run full provider sweep on the detected IP
    if detected_ip:
        console.print(f"\n[bold blue]Cross-referencing RIPE and all GeoIP providers for detected IP:[/bold blue] [yellow]{detected_ip}[/yellow]\n")
        providers = build_provider_list(
            ipinfo_token=ipinfo_token,
            ip2location_key=ip2location_key,
            ipdata_key=ipdata_key,
            mmdb_path=mmdb,
        )
        report = asyncio.run(check_single_ip(detected_ip, providers=providers))
        format_single_report(report)


if __name__ == "__main__":
    app()
