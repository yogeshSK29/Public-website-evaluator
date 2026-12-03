from app.core.security import is_safe_public_url


def test_public_valid_urls():
    valid_urls = [
        "https://www.google.com",
        "https://www.wikipedia.org",
        "http://example.com",
        "https://www.w3.org/WAI/standards-guidelines/wcag/",
    ]
    for url in valid_urls:
        is_safe, msg = is_safe_public_url(url, block_private_ips=True)
        assert is_safe is True, f"Expected {url} to be safe, got: {msg}"


def test_blocked_private_and_localhost_urls():
    blocked_urls = [
        "http://localhost",
        "http://localhost:8080",
        "http://127.0.0.1",
        "http://127.0.0.1:8000/admin",
        "http://0.0.0.0",
        "ftp://example.com",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ]
    for url in blocked_urls:
        is_safe, msg = is_safe_public_url(url, block_private_ips=True)
        assert is_safe is False, f"Expected {url} to be blocked, but was accepted: {msg}"
