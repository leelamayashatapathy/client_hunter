"""URL helpers."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse, urlunparse, unquote



def unwrap_redirect(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc:
        query = parse_qs(parsed.query)
        if query.get("uddg"):
            return unquote(query["uddg"][0])
    return url



def clean_url(url: str) -> str:
    value = unwrap_redirect(url)
    parsed = urlparse(value)
    if not parsed.scheme:
        return value
    clean_query = parse_qs(parsed.query)
    for key in ("utm_source", "utm_medium", "utm_campaign", "ref_src", "ref"):
        clean_query.pop(key, None)
    query_parts = []
    for key, values in clean_query.items():
        for item in values:
            query_parts.append(f"{key}={item}")
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "&".join(query_parts), ""))



def domain_matches(url: str, allowed_domains: tuple[str, ...]) -> bool:
    parsed = urlparse(clean_url(url))
    host = parsed.netloc.lower()
    return any(host == domain or host.endswith(f".{domain}") for domain in allowed_domains)



def extract_post_id(url: str) -> str:
    parsed = urlparse(clean_url(url))
    parts = [part for part in parsed.path.split("/") if part]
    for index, part in enumerate(parts):
        if part in {"comments", "status", "thread"} and index + 1 < len(parts):
            return parts[index + 1]
    return parts[-1] if parts else ""
