"""Login throttling helpers: trusted-proxy IP resolution and progressive lockout.

IPs are only taken from ``X-Forwarded-For`` when the immediate peer is a configured
trusted proxy. Nothing here trusts a header from an arbitrary client.
"""
from __future__ import annotations

import time

from django.conf import settings
from django.core.cache import cache

ACCOUNT_LOCK_KEY = "atlas:login:lock:{email}"
ACCOUNT_LOCK_COUNT_KEY = "atlas:login:locks:{email}"
ACCOUNT_FAIL_KEY = "atlas:login:fail:{email}"
IP_LOCK_KEY = "atlas:login:ip:lock:{ip}"
IP_FAIL_KEY = "atlas:login:ip:fail:{ip}"


def trusted_proxies() -> set[str]:
    return set(settings.ATLAS.get("TRUSTED_PROXIES", []))


def client_ip(request) -> str | None:
    """The real client IP, honouring forwarding headers only from trusted peers."""
    if request is None:
        return None
    remote = (request.META.get("REMOTE_ADDR") or "").strip()
    trusted = trusted_proxies()
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded and remote in trusted:
        chain = [part.strip() for part in forwarded.split(",") if part.strip()]
        chain.append(remote)
        for hop in reversed(chain):
            if hop not in trusted:
                return hop[:45]
        return chain[0][:45] if chain else remote[:45]
    return remote[:45] or None


def _remaining(key: str) -> int:
    expires_at = cache.get(key)
    if not expires_at:
        return 0
    try:
        return max(int(float(expires_at) - time.time()), 0)
    except (TypeError, ValueError):
        return 0


def account_lock_seconds(email: str) -> int:
    return _remaining(ACCOUNT_LOCK_KEY.format(email=email))


def ip_lock_seconds(ip: str | None) -> int:
    if not ip:
        return 0
    return _remaining(IP_LOCK_KEY.format(ip=ip))


def register_failure(email: str, ip: str | None) -> None:
    """Record a failed attempt and escalate an account/IP lock at the threshold.

    A single typo must never lock an account: the lock is only written once the
    configured number of failures occurred inside the lockout window.
    """
    window = int(settings.ATLAS["LOGIN_LOCKOUT_MINUTES"]) * 60
    max_failures = int(settings.ATLAS["LOGIN_MAX_FAILURES"])
    fail_key = ACCOUNT_FAIL_KEY.format(email=email)
    if cache.add(fail_key, 1, window):
        failures = 1
    else:
        try:
            failures = cache.incr(fail_key)
        except ValueError:
            cache.set(fail_key, 1, window)
            failures = 1

    if failures >= max_failures:
        count_key = ACCOUNT_LOCK_COUNT_KEY.format(email=email)
        # Escalating account lock: 15 min, 30 min, 60 min maximum within a day.
        lockouts = int(cache.get(count_key, 0) or 0) + 1
        cache.set(count_key, lockouts, 24 * 60 * 60)
        lock_for = min(window * (2 ** (lockouts - 1)), 60 * 60)
        cache.set(ACCOUNT_LOCK_KEY.format(email=email), time.time() + lock_for, lock_for)
        cache.delete(fail_key)

    if ip:
        window = int(settings.ATLAS["LOGIN_IP_WINDOW_MINUTES"]) * 60
        ip_key = IP_FAIL_KEY.format(ip=ip)
        if cache.add(ip_key, 1, window):
            failures = 1
        else:
            try:
                failures = cache.incr(ip_key)
            except ValueError:
                cache.set(ip_key, 1, window)
                failures = 1
        if failures >= int(settings.ATLAS["LOGIN_IP_MAX_FAILURES"]):
            cache.set(IP_LOCK_KEY.format(ip=ip), time.time() + window, window)
            cache.delete(ip_key)


def register_success(email: str, ip: str | None) -> None:
    cache.delete(ACCOUNT_LOCK_KEY.format(email=email))
    cache.delete(ACCOUNT_LOCK_COUNT_KEY.format(email=email))
    cache.delete(ACCOUNT_FAIL_KEY.format(email=email))
    if ip:
        cache.delete(IP_FAIL_KEY.format(ip=ip))
