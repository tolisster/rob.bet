import ipaddress
import os
import time
from urllib.request import urlopen


LOCAL_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)

PUBLIC_IP_CACHE_SECONDS = 300
PUBLIC_IP_URL = "https://api.ipify.org"
_public_ip_cache = {"value": None, "expires_at": 0}


def get_dynamic_public_ip():
    now = time.monotonic()
    if _public_ip_cache["expires_at"] > now:
        return _public_ip_cache["value"]

    url = os.environ.get("LOCAL_PUBLIC_IP_URL", PUBLIC_IP_URL)
    try:
        with urlopen(url, timeout=2) as response:
            candidate = response.read().decode("ascii").strip()
        address = ipaddress.ip_address(candidate)
        if address.version != 4:
            return None
        value = str(address)
    except (OSError, UnicodeDecodeError, ValueError):
        value = None

    _public_ip_cache["value"] = value
    _public_ip_cache["expires_at"] = now + PUBLIC_IP_CACHE_SECONDS
    return value


def get_client_ip(request):
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        candidate = forwarded_for.split(",", 1)[0].strip()
        if candidate:
            return candidate

    return request.headers.get("X-Real-IP") or request.remote


def is_local_client(request):
    candidate = get_client_ip(request)
    if not candidate:
        return False

    candidate = candidate.strip("[]")
    try:
        address = ipaddress.ip_address(candidate)
    except ValueError:
        return False

    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped

    for network in LOCAL_NETWORKS:
        if address.version == network.version and address in network:
            return True

    configured_ips = os.environ.get("LOCAL_CLIENT_IPS", "")
    exact_ips = tuple(ip.strip() for ip in configured_ips.split(",") if ip.strip())
    dynamic_public_ip = get_dynamic_public_ip()
    if dynamic_public_ip:
        exact_ips += (dynamic_public_ip,)
    return candidate in exact_ips
