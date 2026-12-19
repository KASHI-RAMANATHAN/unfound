import ipaddress, socket
from urllib.parse import urlparse
from app.core.errors import ForbiddenError

BLOCKED_HOSTS = {"localhost", "localhost.localdomain", "metadata.google.internal", "metadata"}

def validate_url_for_fetch(url: str) -> str:
    url = (url or "").strip()
    if not url:
        raise ForbiddenError("Empty URL")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ForbiddenError("Only HTTP/HTTPS URLs are allowed")
    host = (parsed.hostname or "").lower()
    if not host or host in BLOCKED_HOSTS or host.endswith(".local") or host.endswith(".internal"):
        raise ForbiddenError("Host is not allowed")
    if "169.254.169.254" in url:
        raise ForbiddenError("Metadata endpoints are blocked")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise ForbiddenError(f"DNS resolution failed: {e}") from e
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ForbiddenError(f"Resolved IP {ip} is not allowed")
    return url

def is_safe_redirect_target(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if not parsed.scheme and not parsed.netloc:
        return url.startswith("/") and not url.startswith("//")
    return False
