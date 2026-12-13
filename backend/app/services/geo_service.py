from dataclasses import dataclass
import ipaddress
import logging

from fastapi import Request
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class GeoResult:
    country: str | None = None
    country_code: str | None = None
    region: str | None = None
    city: str | None = None
    provider: str = "none"
    status: str = "unavailable"


class RuntimeProviderState:
    """Mutable runtime overrides for deterministic provider fallback/failure demos."""

    def __init__(self) -> None:
        settings = get_settings()
        self.geo_provider_a_mode: str = settings.GEO_PROVIDER_A_MODE
        self.geo_provider_b_mode: str = settings.GEO_PROVIDER_B_MODE
        self.email_mode: str = settings.EMAIL_MODE

    def reset_from_settings(self) -> None:
        settings = get_settings()
        self.geo_provider_a_mode = settings.GEO_PROVIDER_A_MODE
        self.geo_provider_b_mode = settings.GEO_PROVIDER_B_MODE
        self.email_mode = settings.EMAIL_MODE


runtime_provider_state = RuntimeProviderState()


def extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        first_ip = forwarded_for.split(",")[0].strip()
        try:
            ipaddress.ip_address(first_ip)
            return first_ip
        except ValueError:
            pass
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


def is_public_routable_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
        return not (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_reserved
            or addr.is_multicast
        )
    except ValueError:
        return False


def _query_provider_a(ip_str: str, mode: str, timeout: float, base_url: str) -> GeoResult:
    if mode == "down":
        raise RuntimeError("Geo Provider A is configured as down")
    if mode == "mock":
        return GeoResult(
            country="United States",
            country_code="US",
            region="California",
            city="San Francisco",
            provider="ip-api",
            status="enriched",
        )
    if not is_public_routable_ip(ip_str):
        raise RuntimeError(f"Non-routable IP {ip_str} skipped for live ip-api lookup")

    url = f"{base_url.rstrip('/')}/{ip_str}?fields=status,message,country,countryCode,regionName,city"
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(url)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != "success":
        raise RuntimeError(f"ip-api returned non-success: {data.get('message', 'unknown')}")

    return GeoResult(
        country=data.get("country"),
        country_code=data.get("countryCode"),
        region=data.get("regionName"),
        city=data.get("city"),
        provider="ip-api",
        status="enriched",
    )


def _query_provider_b(ip_str: str, mode: str, timeout: float, base_url: str) -> GeoResult:
    if mode == "down":
        raise RuntimeError("Geo Provider B is configured as down")
    if mode == "mock":
        return GeoResult(
            country="Germany",
            country_code="DE",
            region="Berlin",
            city="Berlin",
            provider="ipapi.co",
            status="enriched",
        )
    if not is_public_routable_ip(ip_str):
        raise RuntimeError(f"Non-routable IP {ip_str} skipped for live ipapi.co lookup")

    url = f"{base_url.rstrip('/')}/{ip_str}/json/"
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(url, headers={"User-Agent": "FlyRank-Widget-Platform/1.0"})
        resp.raise_for_status()
        data = resp.json()

    if data.get("error"):
        raise RuntimeError(f"ipapi.co returned error: {data.get('reason', 'unknown')}")

    return GeoResult(
        country=data.get("country_name"),
        country_code=data.get("country_code"),
        region=data.get("region"),
        city=data.get("city"),
        provider="ipapi.co",
        status="enriched",
    )


def enrich_ip_with_fallback(ip_str: str) -> GeoResult:
    """Resolve visitor IP using Provider A -> Provider B -> graceful degradation."""
    settings = get_settings()
    mode_a = runtime_provider_state.geo_provider_a_mode
    mode_b = runtime_provider_state.geo_provider_b_mode

    try:
        return _query_provider_a(ip_str, mode_a, settings.GEO_TIMEOUT_SECONDS, settings.GEO_PROVIDER_A_URL)
    except Exception as exc_a:
        logger.warning("Geo Provider A failed (%s); falling back to Provider B", exc_a)

    try:
        return _query_provider_b(ip_str, mode_b, settings.GEO_TIMEOUT_SECONDS, settings.GEO_PROVIDER_B_URL)
    except Exception as exc_b:
        logger.warning("Geo Provider B failed (%s); storing submission without geo", exc_b)

    if not is_public_routable_ip(ip_str) and mode_a == "live" and mode_b == "live":
        return GeoResult(provider="none", status="skipped_private_ip")
    return GeoResult(provider="none", status="unavailable")
