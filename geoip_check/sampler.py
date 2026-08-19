"""
IP address sampling and CIDR block splitting utilities.
"""

import ipaddress
from typing import List, Union


def sample_ips_from_cidr(
    cidr: str,
    sample_count: int = 10,
    sample_per_subnet: int = 24,
) -> List[str]:
    """
    Generate sample IP addresses from a CIDR range.
    
    Args:
        cidr: The CIDR string, e.g. '178.99.0.0/16' or '178.99.1.0/24'
        sample_count: If specified, pick N evenly distributed IPs across the CIDR.
        sample_per_subnet: If specified (e.g. 24), split CIDR into /24 subnets and pick 1 IP per subnet.
        
    Returns:
        List of IP address strings.
    """
    network = ipaddress.ip_network(cidr, strict=False)

    # If it's a single host (/32 for IPv4)
    if network.num_addresses <= 2:
        return [str(network.network_address)]

    # If subnet splitting is requested (e.g. /16 split into /24s)
    if sample_per_subnet > network.prefixlen and sample_per_subnet <= 32:
        subnets = list(network.subnets(new_prefix=sample_per_subnet))
        if sample_count and sample_count < len(subnets):
            # Evenly sample from subnets
            step = len(subnets) / float(sample_count)
            selected_subnets = [subnets[int(i * step)] for i in range(sample_count)]
        else:
            selected_subnets = subnets

        ips = []
        for sn in selected_subnets:
            # Pick the .1 host if available, else first usable host
            hosts = list(sn.hosts())
            if hosts:
                ips.append(str(hosts[0]))
            else:
                ips.append(str(sn.network_address))
        return ips

    # Otherwise, evenly spaced sample
    total_hosts = network.num_addresses - 2 if network.num_addresses > 2 else network.num_addresses
    count = min(sample_count, total_hosts) if sample_count else min(10, total_hosts)
    
    step = total_hosts / float(count) if count > 1 else 1
    hosts = list(network.hosts()) if network.num_addresses > 2 else [network.network_address]
    
    ips = [str(hosts[int(i * step)]) for i in range(count)]
    return ips


def parse_target_ips(targets: List[str], max_samples: int = 10, sample_per_subnet: int = 24) -> List[str]:
    """
    Parse a list of target IPs or CIDR notations and return a unified list of IPs to check.
    """
    all_ips = []
    for target in targets:
        target = target.strip()
        if not target:
            continue
        if "/" in target:
            sampled = sample_ips_from_cidr(target, sample_count=max_samples, sample_per_subnet=sample_per_subnet)
            all_ips.extend(sampled)
        else:
            all_ips.append(target)
    
    # Remove duplicates while preserving order
    seen = set()
    deduped = []
    for ip in all_ips:
        if ip not in seen:
            seen.add(ip)
            deduped.append(ip)
    return deduped
