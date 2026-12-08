"""Role and permission registry — the single source of truth for RBAC.

`sync_roles` builds Django groups from these tables, so the documented matrix,
the code and the database can never drift apart. See ``ROLES_PERMISSIONS.md``.

Two kinds of permission exist:

* **model permissions** created by Django for every model (view/add/change/delete),
  granted per application and access level by ``ROLE_APP_ACCESS``;
* **custom codenames** declared in each model's ``Meta.permissions`` and granted
  explicitly by ``ROLE_CUSTOM_PERMISSIONS``.
"""
from __future__ import annotations

from typing import NamedTuple

# ---------------------------------------------------------------------------
# Staff roles (8) — internal users
# ---------------------------------------------------------------------------
STAFF_ROLES: dict[str, str] = {
    "SUPER_ADMIN": "Super Admin",
    "ADMIN": "Admin",
    "CONTENT_MANAGER": "Content Manager",
    "INVENTORY_MANAGER": "Inventory Manager",
    "PACKAGE_MANAGER": "Package Manager",
    "PRICING_MANAGER": "Pricing Manager",
    "BOOKING_MANAGER": "Booking Manager",
    "FINANCE_MANAGER": "Finance Manager",
}

# ---------------------------------------------------------------------------
# Customer-side roles (5)
# ---------------------------------------------------------------------------
CUSTOMER_ROLES: dict[str, str] = {
    "CUSTOMER": "Customer",
    "AGENCY_OWNER": "Agency Owner",
    "AGENCY_MANAGER": "Agency Manager",
    "AGENCY_AGENT": "Agency Agent",
    "AGENCY_FINANCE": "Agency Finance",
}

ALL_ROLES: dict[str, str] = {**STAFF_ROLES, **CUSTOMER_ROLES}

ROLE_CHOICES = [(code, label) for code, label in ALL_ROLES.items()]

# Ordered tuples, not sets: the role list is serialised into a database check
# constraint, and a set's iteration order would make that migration unstable.
STAFF_ROLE_CODES = tuple(STAFF_ROLES)
CUSTOMER_ROLE_CODES = tuple(CUSTOMER_ROLES)
AGENCY_ROLE_CODES = ("AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_AGENT", "AGENCY_FINANCE")


class CustomPermission(NamedTuple):
    app_label: str
    model: str
    codename: str
    name: str


#: The 13 custom codenames introduced by decisions BD-01 (hotel inventory) and
#: BD-02 (hybrid costing). Declared in ``Meta.permissions`` where they live.
CUSTOM_PERMISSIONS: tuple[CustomPermission, ...] = (
    CustomPermission("inventory", "roominventoryday", "manage_room_inventory",
                     "Can manage the per-night room inventory ledger"),
    CustomPermission("inventory", "roominventoryday", "override_stop_sell",
                     "Can override stop-sell on a room night"),
    CustomPermission("inventory", "roomallotmentnight", "manage_room_allotment",
                     "Can create and edit room allotments"),
    CustomPermission("inventory", "roomallotmentnight", "release_allotment",
                     "Can release allotment rooms back to the pool"),
    CustomPermission("hotels", "hotel", "verify_hotel",
                     "Can verify and publish a hotel"),
    CustomPermission("pricing", "packagecostsheet", "manage_cost_sheet",
                     "Can create and edit package cost sheets"),
    CustomPermission("pricing", "packagecostsheet", "override_component_cost",
                     "Can override an individual component cost"),
    CustomPermission("pricing", "packagecostsheet", "override_total_cost",
                     "Can override the total package cost"),
    CustomPermission("pricing", "packagecostsheet", "set_markup",
                     "Can set markup and target margin"),
    CustomPermission("pricing", "packagecostsheet", "set_b2b_price",
                     "Can set B2B selling prices and floors"),
    CustomPermission("pricing", "packagecostsheet", "approve_negative_margin",
                     "Can approve a package priced below cost"),
    CustomPermission("pricing", "fxrate", "manage_fxrate",
                     "Can create manual FX rates"),
    CustomPermission("pricing", "packagecostsheet", "view_internal_cost",
                     "Can view internal cost and margin figures"),
)

CUSTOM_CODENAMES = frozenset(p.codename for p in CUSTOM_PERMISSIONS)

# ---------------------------------------------------------------------------
# Application access per staff role
#   F = view/add/change/delete, W = view/add/change, R = view, None = no access
# ---------------------------------------------------------------------------
ROLE_APP_ACCESS: dict[str, dict[str, str]] = {
    "SUPER_ADMIN": {},  # superuser: all permissions granted by Django itself
    "ADMIN": {
        "destinations": "F", "hotels": "F", "inventory": "F", "transport": "F",
        "experiences": "F", "packages": "F", "pricing": "R", "quotes": "F",
        "bookings": "F", "payments": "F", "finance": "F", "agencies": "F",
        "notifications": "F", "cms": "F", "reviews": "F", "accounts": "R", "core": "R",
    },
    "CONTENT_MANAGER": {
        "destinations": "W", "hotels": "R", "cms": "F", "reviews": "F",
        "packages": "R", "experiences": "R", "core": "R",
    },
    "INVENTORY_MANAGER": {
        "destinations": "R", "hotels": "F", "inventory": "F", "transport": "F",
        "experiences": "F", "packages": "R", "pricing": "R", "bookings": "R", "core": "R",
    },
    "PACKAGE_MANAGER": {
        "destinations": "R", "hotels": "R", "inventory": "R", "transport": "R",
        "experiences": "R", "packages": "F", "pricing": "R", "quotes": "R",
        "bookings": "R", "core": "R",
    },
    "PRICING_MANAGER": {
        "packages": "R", "pricing": "F", "inventory": "R", "hotels": "R",
        "bookings": "R", "finance": "R", "core": "R",
    },
    "BOOKING_MANAGER": {
        "packages": "R", "quotes": "F", "bookings": "F", "payments": "R",
        "inventory": "R", "hotels": "R", "destinations": "R", "core": "R",
    },
    "FINANCE_MANAGER": {
        "payments": "F", "finance": "F", "bookings": "R", "pricing": "R",
        "agencies": "F", "core": "R",
    },
}

#: Custom codenames granted to each staff role (SUPER_ADMIN is a superuser).
ROLE_CUSTOM_PERMISSIONS: dict[str, set[str]] = {
    "SUPER_ADMIN": set(CUSTOM_CODENAMES),
    "ADMIN": {"manage_room_inventory", "manage_room_allotment", "release_allotment",
              "verify_hotel", "view_internal_cost"},
    "CONTENT_MANAGER": set(),
    "INVENTORY_MANAGER": {"manage_room_inventory", "override_stop_sell",
                          "manage_room_allotment", "release_allotment", "verify_hotel"},
    "PACKAGE_MANAGER": {"manage_cost_sheet"},
    "PRICING_MANAGER": {"manage_cost_sheet", "override_component_cost", "override_total_cost",
                        "set_markup", "set_b2b_price", "approve_negative_margin",
                        "manage_fxrate", "view_internal_cost"},
    "BOOKING_MANAGER": set(),
    "FINANCE_MANAGER": {"view_internal_cost"},
}

#: Customer-side roles are plain groups with no Django model permissions; their
#: authority comes from ownership checks in the service layer, not from `auth`.
CUSTOMER_ROLE_PERMISSIONS: dict[str, set[str]] = {code: set() for code in CUSTOMER_ROLES}


def group_name(role_code: str) -> str:
    """Group names are stable, uppercase role codes (e.g. ``PRICING_MANAGER``)."""
    return role_code
