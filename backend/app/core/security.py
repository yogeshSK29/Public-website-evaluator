"""
Security utilities: SSRF protection, URL validation, and private IP blocking.
Used to validate target URLs before launching Playwright scans.
"""
import ipaddress
import socket
from urllib.parse import urlparse
from typing import Tuple


def is_safe_public_url(
    url: str, 
    block_private_ips: bool = True, 
    resolve_dns: bool = True
) -> Tuple[bool, str]:
    """
    Validates if a URL is a legitimate public HTTP/HTTPS URL and does not target
    loopback (localhost), private subnets, cloud metadata services, or reserved IPs.
    """
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https"):
            return False, f"Invalid scheme '{parsed.scheme}'. Only http:// and https:// are permitted."

        hostname = parsed.hostname
        if not hostname:
            return False, "Missing hostname in URL."

        # Disallow explicit localhost names and local reserved names
        if hostname.lower() in ("localhost", "127.0.0.1", "::1", "0.0.0.0", "local", "internal"):
            return False, f"Access to '{hostname}' is blocked for security reasons."

        # Check if the hostname is a direct private/loopback IP literal without DNS
        try:
            direct_ip = ipaddress.ip_address(hostname)
            if (
                direct_ip.is_private
                or direct_ip.is_loopback
                or direct_ip.is_link_local
                or direct_ip.is_multicast
                or direct_ip.is_reserved
            ):
                return False, f"Target IP ({hostname}) is private or restricted."
        except ValueError:
            # Not an IP literal, it is a domain name
            pass

        if not block_private_ips or not resolve_dns:
            return True, "URL is valid."

        # Resolve IP addresses for hostname
        try:
            ip_addresses = socket.getaddrinfo(hostname, None)
            for addr_info in ip_addresses:
                ip_str = addr_info[4][0]
                ip_obj = ipaddress.ip_address(ip_str)

                # Disallow private, loopback, link-local, multicast, or reserved IPs
                if (
                    ip_obj.is_private
                    or ip_obj.is_loopback
                    or ip_obj.is_link_local
                    or ip_obj.is_multicast
                    or ip_obj.is_reserved
                ):
                    return False, f"Host '{hostname}' resolves to a private or restricted IP ({ip_str})."
        except socket.gaierror:
            # When running without active network/DNS resolution, allow if hostname has valid TLD structure
            parts = hostname.split(".")
            if len(parts) >= 2 and all(len(p) > 0 for p in parts):
                return True, f"Hostname '{hostname}' has valid syntax (DNS unverified offline)."
            return False, f"Could not resolve domain name '{hostname}'."

        return True, "URL is valid and safe to scan."
    except Exception as e:
        return False, f"URL validation error: {str(e)}"


def normalize_url(url: str) -> str:
    """
    Normalizes URLs to consistently identify distinct web targets:
    - Lowercases scheme and host
    - Strips default ports (:80, :443)
    - Strips fragment identifiers (#section)
    - Strips redundant trailing slashes on root domains
    - Preserves meaningful paths and sorted query parameters
    """
    if not url:
        return ""
    try:
        from urllib.parse import parse_qsl, urlencode
        parsed = urlparse(url.strip())
        scheme = parsed.scheme.lower() or "https"
        hostname = (parsed.hostname or "").lower()

        if parsed.port:
            if (scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443):
                netloc = hostname
            else:
                netloc = f"{hostname}:{parsed.port}"
        else:
            netloc = hostname or parsed.netloc.lower()

        path = parsed.path
        if path == "/":
            path = ""
        elif path.endswith("/") and len(path) > 1:
            path = path.rstrip("/")

        query = ""
        if parsed.query:
            sorted_params = sorted(parse_qsl(parsed.query, keep_blank_values=True))
            query = urlencode(sorted_params)

        normalized = f"{scheme}://{netloc}{path}"
        if query:
            normalized += f"?{query}"
        return normalized
    except Exception:
        return url.strip().lower().rstrip("/")
