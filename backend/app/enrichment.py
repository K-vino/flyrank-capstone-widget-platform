import ipaddress

import httpx


def enrich_ip(ip: str | None) -> tuple[str | None, str | None]:
    if not ip:
        return None, None
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return None, None
    if not address.is_global:
        return None, None

    providers = (
        (f"https://ipapi.co/{ip}/json/", ("country_name", "city")),
        (f"https://ipwho.is/{ip}", ("country", "city")),
    )
    for url, fields in providers:
        try:
            response = httpx.get(url, timeout=1.5, follow_redirects=False)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                continue
            if payload.get("success") is False:
                continue
            country, city = (payload.get(field) for field in fields)
            if country or city:
                return country, city
        except (httpx.HTTPError, ValueError, TypeError):
            continue
    return None, None
