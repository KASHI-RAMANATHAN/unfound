"""Add verify_image_accessibility function to permissions.py"""

with open('intelligence_engine/images/permissions.py', 'r') as f:
    content = f.read()

# Add the verify_image_accessibility function at the end
verify_func = '''

def verify_image_accessibility(
    image_url: str,
    user_agent: str = "UNFOUND/1.0",
    timeout_seconds: float = 8.0,
) -> ImageDiscoveryStatus:
    """Verify via HTTP HEAD whether an image URL is reachable without downloading/rehosting it."""
    from intelligence_engine.quality.validation import is_safe_public_url

    if not is_safe_public_url(image_url, resolve_dns=True):
        return ImageDiscoveryStatus.UNREACHABLE

    import httpx
    try:
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": user_agent},
        ) as client:
            resp = client.head(image_url)
            if resp.status_code == 405:
                # Some CDNs disallow HEAD; inspect headers only via streaming GET
                with client.stream("GET", image_url) as stream_resp:
                    ok = 200 <= stream_resp.status_code < 400
                    ctype = stream_resp.headers.get("content-type", "").lower()
                    if ok and ("image/" in ctype or not ctype):
                        return ImageDiscoveryStatus.ACCESSIBLE
                    return ImageDiscoveryStatus.UNREACHABLE
            if 200 <= resp.status_code < 400:
                ctype = resp.headers.get("content-type", "").lower()
                if "image/" in ctype or not ctype:
                    return ImageDiscoveryStatus.ACCESSIBLE
            return ImageDiscoveryStatus.UNREACHABLE
    except httpx.HTTPError:
        return ImageDiscoveryStatus.UNREACHABLE
'''

if verify_func not in content:
    content += verify_func
    with open('intelligence_engine/images/permissions.py', 'w') as f:
        f.write(content)
    print("Added verify_image_accessibility function")
else:
    print("Function already exists")
