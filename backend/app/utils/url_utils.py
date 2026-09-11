from urllib.parse import parse_qsl, urlencode, urldefrag, urlparse, urlunparse

TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
BINARY_SUFFIXES = (".7z", ".avi", ".css", ".doc", ".docx", ".gif", ".ico", ".jpeg", ".jpg", ".js", ".mp3", ".mp4", ".pdf", ".png", ".svg", ".webm", ".webp", ".woff", ".woff2", ".xls", ".xlsx", ".zip")


def normalize_url(url: str) -> str:
    clean, _ = urldefrag(url.strip())
    parsed = urlparse(clean)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Please enter a valid HTTP or HTTPS website URL.")
    path = parsed.path.rstrip("/") or "/"
    query = urlencode([(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True) if not key.lower().startswith("utm_") and key.lower() not in TRACKING_KEYS])
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", query, ""))


def is_internal_html_url(url: str, domain: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and parsed.netloc.lower() == domain.lower() and not parsed.path.lower().endswith(BINARY_SUFFIXES)

