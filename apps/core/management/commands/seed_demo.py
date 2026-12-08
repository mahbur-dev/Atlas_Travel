"""Seed a coherent local demo dataset: destinations, hotels, inventory, packages.

Idempotent: running it twice updates the same records instead of duplicating.
Every number here is demo data, clearly labelled as such in the docs.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.agencies.models import Agency, AgencyMembership, AgencyStatus
from apps.core.models import SiteSetting
from apps.destinations.models import Attraction, City, Country, Destination, DestinationCategory
from apps.hotels.models import (
    Amenity,
    Hotel,
    HotelFacility,
    HotelImage,
    HotelStatus,
    MealPlan,
    PropertyType,
    RoomType,
)
from apps.inventory.services import get_or_create_inventory_day
from apps.packages.models import (
    CostComponentType,
    CostSheetStatus,
    DepartureStatus,
    Package,
    PackageCategory,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageDeparture,
    PackageHotelComponent,
    PackagePricing,
    PackageStatus,
    PackageType,
    PackageVersion,
    VersionStatus,
)
from apps.pricing.models import (
    Coupon,
    Currency,
    FxRate,
    PriceBook,
    PriceBookRule,
    PriceRuleKind,
    PriceSegment,
)

User = get_user_model()

PACKAGES = [
    {
        "name": "Cox's Bazar Long Weekend",
        "slug": "coxs-bazar-long-weekend",
        "code": "CXB-4D",
        "summary": "Four days of sea air, seafood and a sunrise that justifies the early alarm.",
        "summary_bn": "সমুদ্রের বাতাস, সামুদ্রিক খাবার আর ভোরের ঘুম ভাঙানো সূর্যোদয় — চার দিন।",
        "description": (
            "A short, unhurried beach break built for Dhaka weekends. Two nights on "
            "Cox's Bazar's main beach, one night in Himchari, sea-view rooms throughout, "
            "and a reserved beach cabana for the group."
        ),
        "description_bn": (
            "ঢাকার সপ্তাহান্তের জন্য ছোট, তাড়াহুড়াহীন সৈকত বিরতি। কক্সবাজারের মূল "
            "সৈকতে দুই রাত, হিমছড়িতে এক রাত, সবসময় সমুদ্রমুখী রুম এবং দলের জন্য "
            "সংরক্ষিত সৈকত কেবানা।"
        ),
        "name_bn": "কক্সবাজার দীর্ঘ সপ্তাহান্ত",
        "highlights_bn": ["মূল সৈকতে সূর্যাস্ত", "হিমছড়ি ও ইনানী",
                          "মেরিন ড্রাইভ", "সামুদ্রিক খাবারের রাত"],
        "inclusions_bn": ["আবাসন ও যাতায়াত", "তালিকাভুক্ত কার্যক্রম", "প্রতিদিনের নাস্তা"],
        "exclusions_bn": ["আন্তর্জাতিক ফ্লাইট", "ভিসা", "ব্যক্তিগত খরচ", "টিপস"],
        "terms_bn": "মূল্য প্রতি দলের জন্য। বুকিংয়ের ২৪ ঘণ্টার মধ্যে সম্পূর্ণ পেমেন্ট দিতে হবে।",
        "category": "Beach",
        "package_type": PackageType.DOMESTIC,
        "days": [
            ("Arrival and beach evening", "Transfer from Cox's Bazar airport, check in, sunset walk along the main beach, dinner at a local seafood restaurant."),
            ("Himchari and Inani", "Morning at Himchari waterfall, afternoon at Inani beach, evening free."),
            ("Marine Drive and market", "Full drive along Marine Drive with stops, afternoon at the Burmese market."),
            ("Departure", "Breakfast, late check-out, transfer to the airport."),
        ],
        "days_bn": [
            ("আগমন ও সৈকতে সন্ধ্যা", "কক্সবাজার বিমানবন্দর থেকে ট্রান্সফার, চেক-ইন, মূল সৈকতে সূর্যাস্তের হাঁটা এবং স্থানীয় সামুদ্রিক খাবারের রেস্তোরাঁয় রাতের খাবার।"),
            ("হিমছড়ি ও ইনানী", "সকালে হিমছড়ি ঝরনা, দুপুরে ইনানী সৈকত, সন্ধ্যা ফাঁকা।"),
            ("মেরিন ড্রাইভ ও বাজার", "বিরতি নিয়ে পুরো মেরিন ড্রাইভ, দুপুরে বার্মিজ বাজার।"),
            ("প্রস্থান", "নাস্তা, দেরিতে চেক-আউট, বিমানবন্দরে ট্রান্সফার।"),
        ],
        "adults": 2,
        "children": 1,
        "rooms": 1,
        "duration": 4,
        "seat_capacity": 20,
        "hotel": "Ocean Crest Resort",
        "cost_per_night": Decimal("9500.00"),
        "transport": Decimal("18000.00"),
        "activities": Decimal("4200.00"),
        "markup": Decimal("24.00"),
        "b2b": Decimal("138000.00"),
    },
    {
        "name": "Bangkok & Ayutthaya in Five Days",
        "slug": "bangkok-ayutthaya-five-days",
        "code": "BKK-5D",
        "summary": "Temples, street food and one very good hotel rooftop.",
        "summary_bn": "মন্দির, রাস্তার খাবার আর এক দুর্দান্ত হোটেলের ছাদ।",
        "description": (
            "An international city break with a guided Ayutthaya day trip, BTS-friendly "
            "accommodation and enough free time to actually enjoy Bangkok."
        ),
        "description_bn": (
            "গাইডসহ আয়ুত্থায়া দিনের ভ্রমণ, বিটিএস-সুবিধাজনক আবাসন এবং ব্যাংকক সত্যিই "
            "উপভোগ করার মতো যথেষ্ট অবসরসহ আন্তর্জাতিক শহর ভ্রমণ।"
        ),
        "name_bn": "ব্যাংকক ও আয়ুত্থায়া পাঁচ দিনে",
        "highlights_bn": ["গ্র্যান্ড প্যালেস ও ওয়াট ফো", "আয়ুত্থায়া গাইডেড ভ্রমণ",
                          "চাটুচাক বাজার", "ছাদে রাতের খাবার"],
        "inclusions_bn": ["আবাসন ও যাতায়াত", "গাইডেড ভ্রমণ", "প্রতিদিনের নাস্তা"],
        "exclusions_bn": ["আন্তর্জাতিক ফ্লাইট", "ভিসা", "ব্যক্তিগত খরচ", "টিপস"],
        "terms_bn": "মূল্য প্রতি দলের জন্য। বুকিংয়ের ২৪ ঘণ্টার মধ্যে সম্পূর্ণ পেমেন্ট দিতে হবে।",
        "category": "City",
        "package_type": PackageType.INTERNATIONAL,
        "days": [
            ("Arrive Bangkok", "Airport transfer, check in, evening at Asiatique."),
            ("Grand Palace and Wat Pho", "Guided morning, free afternoon, rooftop dinner."),
            ("Ayutthaya day trip", "Full-day guided tour with lunch."),
            ("Chatuchak and spa", "Morning market, afternoon Thai massage, free evening."),
            ("Departure", "Breakfast and airport transfer."),
        ],
        "days_bn": [
            ("ব্যাংককে আগমন", "বিমানবন্দর থেকে ট্রান্সফার, চেক-ইন, সন্ধ্যায় এশিয়াটিক।"),
            ("গ্র্যান্ড প্যালেস ও ওয়াট ফো", "সকালে গাইডসহ ভ্রমণ, দুপুর ফাঁকা, ছাদে রাতের খাবার।"),
            ("আয়ুত্থায়া দিনের ভ্রমণ", "দুপুরের খাবারসহ সারাদিনের গাইডেড ভ্রমণ।"),
            ("চাটুচাক ও স্পা", "সকালে বাজার, দুপুরে থাই ম্যাসাজ, সন্ধ্যা ফাঁকা।"),
            ("প্রস্থান", "নাস্তা ও বিমানবন্দরে ট্রান্সফার।"),
        ],
        "adults": 2,
        "children": 0,
        "rooms": 1,
        "duration": 5,
        "seat_capacity": 16,
        "hotel": "Siam Garden Hotel",
        "cost_per_night": Decimal("7200.00"),
        "transport": Decimal("46000.00"),
        "activities": Decimal("9800.00"),
        "markup": Decimal("26.00"),
        "b2b": Decimal("168000.00"),
    },
]


class Command(BaseCommand):
    help = "Create the local demo dataset (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding Atlas demo data…")
        users = self._users()
        destinations = self._destinations()
        hotels = self._hotels(destinations)
        self._inventory(hotels)
        packages = self._packages(destinations, hotels, users)
        self._agency(users, packages)
        self._pricing()
        # Count the stored rows, not the helper dictionaries: the seed touches
        # cities, countries and amenity lookups that are not catalogue pages.
        self.stdout.write(self.style.SUCCESS(
            f"Done: {Destination.objects.count()} destinations, "
            f"{Hotel.objects.count()} hotels, {Package.objects.count()} packages."
        ))

    # -- users ---------------------------------------------------------
    def _users(self) -> dict:
        admin, _ = User.objects.get_or_create(
            email="admin@atlas.local",
            defaults={"first_name": "Atlas", "last_name": "Admin", "is_staff": True,
                      "is_superuser": True, "is_active": True, "role": "SUPER_ADMIN"},
        )
        admin.is_staff = True
        admin.is_superuser = True
        admin.role = "SUPER_ADMIN"
        admin.email_verified_at = timezone.now()
        admin.set_password("AtlasDemo!2026")
        admin.save()

        ops, _ = User.objects.get_or_create(
            email="ops@atlas.local",
            defaults={"first_name": "Nusrat", "last_name": "Ops", "is_staff": True, "is_active": True,
                      "role": "BOOKING_MANAGER"},
        )
        ops.email_verified_at = timezone.now()
        ops.set_password("AtlasDemo!2026")
        ops.save()

        customer, _ = User.objects.get_or_create(
            email="customer@atlas.local",
            defaults={"first_name": "Rafi", "last_name": "Traveller", "is_active": True},
        )
        customer.role = "CUSTOMER"
        customer.email_verified_at = timezone.now()
        customer.set_password("AtlasDemo!2026")
        customer.save()
        CustomerProfile.objects.get_or_create(
            user=customer, defaults={"city": "Dhaka", "country": "Bangladesh",
                                 "emergency_contact_phone": "+8801700000000"}
        )

        agency_user, _ = User.objects.get_or_create(
            email="agency@atlas.local",
            defaults={"first_name": "Shahid", "last_name": "Agency", "is_active": True},
        )
        agency_user.role = "AGENCY_OWNER"
        agency_user.email_verified_at = timezone.now()
        agency_user.set_password("AtlasDemo!2026")
        agency_user.save()
        return {"admin": admin, "ops": ops, "customer": customer, "agency": agency_user}

    # -- catalogue -----------------------------------------------------
    def _destinations(self) -> dict:
        bangladesh, _ = Country.objects.update_or_create(
            iso2="BD",
            defaults={"iso3": "BGD", "name": "Bangladesh", "name_bn": "বাংলাদেশ",
                      "slug": "bangladesh", "dial_code": "+880", "currency_code": "BDT",
                      "is_popular": True},
        )
        thailand, _ = Country.objects.update_or_create(
            iso2="TH",
            defaults={"iso3": "THA", "name": "Thailand", "name_bn": "থাইল্যান্ড",
                      "slug": "thailand", "dial_code": "+66", "currency_code": "THB",
                      "is_popular": True},
        )
        chittagong, _ = City.objects.update_or_create(
            country=bangladesh, slug="coxs-bazar",
            defaults={"name": "Cox's Bazar", "name_bn": "কক্সবাজার"},
        )
        bangkok, _ = City.objects.update_or_create(
            country=thailand, slug="bangkok",
            defaults={"name": "Bangkok", "name_bn": "ব্যাংকক"},
        )

        beach, _ = DestinationCategory.objects.get_or_create(
            slug="beach", defaults={"name": "Beach", "name_bn": "সমুদ্র সৈকত"}
        )
        city_cat, _ = DestinationCategory.objects.get_or_create(
            slug="city", defaults={"name": "City break", "name_bn": "শহর ভ্রমণ"}
        )

        coxs, _ = Destination.objects.update_or_create(
            slug="coxs-bazar",
            defaults={
                "name": "Cox's Bazar", "name_bn": "কক্সবাজার", "city": chittagong,
                "country": bangladesh, "is_domestic": True, "is_featured": True,
                "short_description": "The world's longest natural sea beach, four hours from Dhaka by air.",
                "short_description_bn": "বিশ্বের দীর্ঘতম প্রাকৃতিক সমুদ্র সৈকত, ঢাকা থেকে বিমানে চার ঘণ্টা।",
                "description": (
                    "Cox's Bazar runs for 120 unbroken kilometres of sand. The main beach is "
                    "busy and sociable; Himchari and Inani are quieter. Best between November "
                    "and March, when the sea is calm enough to swim."
                ),
                "description_bn": (
                    "কক্সবাজারের সৈকত ১২০ কিলোমিটার অবিচ্ছিন্ন বালুর বিস্তৃতি। মূল সৈকত "
                    "ব্যস্ত ও প্রাণবন্ত; হিমছড়ি ও ইনানী শান্ত। নভেম্বর থেকে মার্চ সেরা "
                    "সময়, যখন সমুদ্র সাঁতারের মতো শান্ত থাকে।"
                ),
                "best_season": "November–March", "average_temp_c": 27,
                "meta_title": "Cox's Bazar travel packages",
            },
        )
        coxs.categories.add(beach)

        bangkok_dest, _ = Destination.objects.update_or_create(
            slug="bangkok",
            defaults={
                "name": "Bangkok", "name_bn": "ব্যাংকক", "city": bangkok,
                "country": thailand, "is_domestic": False, "is_featured": True,
                "short_description": "Temples, markets and the best street food in Southeast Asia.",
                "short_description_bn": "মন্দির, বাজার আর দক্ষিণ-পূর্ব এশিয়ার সেরা রাস্তার খাবার।",
                "description": (
                    "Bangkok rewards both planning and wandering: the Grand Palace in the "
                    "morning, Chatuchak on a weekend, and a long-tail boat through the canals "
                    "when the heat peaks."
                ),
                "description_bn": (
                    "ব্যাংকক পরিকল্পনা ও ঘুরে বেড়ানো—দুটোকেই পুরস্কৃত করে: সকালে গ্র্যান্ড "
                    "প্যালেস, সপ্তাহান্তে চাটুচাক, আর গরম বাড়লে খালে লং-টেইল নৌকা।"
                ),
                "best_season": "November–February", "average_temp_c": 31,
            },
        )
        bangkok_dest.categories.add(city_cat)

        Attraction.objects.update_or_create(
            destination=coxs, slug="himchari-falls",
            defaults={"name": "Himchari Falls", "name_bn": "হিমছড়ি ঝরনা",
                      "description": "A short walk from the road, best just after rain.",
                      "entry_fee": Decimal("50.00"), "currency": "BDT"},
        )
        Attraction.objects.update_or_create(
            destination=bangkok_dest, slug="grand-palace",
            defaults={"name": "Grand Palace", "name_bn": "গ্র্যান্ড প্যালেস",
                      "description": "The ceremonial heart of the Thai monarchy.",
                      "entry_fee": Decimal("500.00"), "currency": "THB"},
        )
        return {"coxs": coxs, "bangkok": bangkok_dest, "bd": bangladesh, "th": thailand}

    def _hotels(self, destinations: dict) -> dict:
        wifi, _ = HotelFacility.objects.get_or_create(slug="wifi", defaults={"name": "Wi-Fi"})
        pool, _ = HotelFacility.objects.get_or_create(slug="pool", defaults={"name": "Pool"})
        breakfast, _ = MealPlan.objects.update_or_create(
            code="BB",
            defaults={"name": "Bed & breakfast", "price_per_person_per_night": Decimal("650.00"),
                      "currency": "BDT"},
        )
        half_board, _ = MealPlan.objects.update_or_create(
            code="HB",
            defaults={"name": "Half board", "price_per_person_per_night": Decimal("1250.00"),
                      "currency": "BDT"},
        )
        sea_view, _ = Amenity.objects.get_or_create(
            slug="sea-view", defaults={"name": "Sea view"}
        )
        aircon, _ = Amenity.objects.get_or_create(slug="aircon", defaults={"name": "Air conditioning"})

        ocean, _ = Hotel.objects.update_or_create(
            slug="ocean-crest-resort",
            defaults={
                "name": "Ocean Crest Resort", "name_bn": "ওশান ক্রেস্ট রিসোর্ট",
                "destination": destinations["coxs"],
                "city": destinations["coxs"].city, "property_type": PropertyType.RESORT,
                "star_rating": 4, "address": "Marine Drive, Cox's Bazar",
                "phone": "+880341000000", "email": "stay@oceancrest.local",
                "short_description": "Sea-view rooms a two-minute walk from the main beach.",
                "short_description_bn": "প্রধান সৈকত থেকে দুই মিনিট হাঁটার দূরত্বে সমুদ্রমুখী রুম।",
                "description": (
                    "Forty rooms facing the Bay of Bengal, a small pool, and a kitchen that "
                    "will grill whatever the boats bring in that morning."
                ),
                "description_bn": (
                    "বঙ্গোপসাগরের মুখোমুখি চল্লিশটি রুম, ছোট পুল, আর এমন রান্নাঘর যা সকালে "
                    "জেলেদের আনা মাছ গ্রিল করে দেয়।"
                ),
                "status": HotelStatus.ACTIVE, "is_featured": True, "tax_pct": Decimal("5.00"),
                "check_in_time": "14:00", "check_out_time": "12:00",
                "verified_at": timezone.now(),
            },
        )
        ocean.facilities.add(wifi, pool)

        deluxe, _ = RoomType.objects.update_or_create(
            hotel=ocean, code="DLX",
            defaults={
                "name": "Deluxe sea view", "name_bn": "ডিলাক্স সমুদ্রমুখী", "max_adults": 2, "max_children": 1,
                "max_occupancy": 3, "bed_configuration": "King bed",
                "base_price": Decimal("9500.00"), "currency": "BDT",
                "default_inventory": 12, "extra_bed_price": Decimal("1800.00"),
                "max_extra_beds": 1, "size_sqm": 32,
            },
        )
        deluxe.amenities.add(sea_view, aircon)
        deluxe.meal_plans.add(breakfast, half_board)

        family, _ = RoomType.objects.update_or_create(
            hotel=ocean, code="FAM",
            defaults={
                "name": "Family suite", "name_bn": "ফ্যামিলি স্যুট", "max_adults": 3, "max_children": 2,
                "max_occupancy": 5, "bed_configuration": "Twin + double",
                "base_price": Decimal("14200.00"), "currency": "BDT",
                "default_inventory": 6, "extra_bed_price": Decimal("1800.00"),
                "max_extra_beds": 2, "size_sqm": 48,
            },
        )
        family.amenities.add(sea_view, aircon)
        family.meal_plans.add(breakfast, half_board)

        siam, _ = Hotel.objects.update_or_create(
            slug="siam-garden-hotel",
            defaults={
                "name": "Siam Garden Hotel", "name_bn": "সিয়াম গার্ডেন হোটেল",
                "destination": destinations["bangkok"],
                "city": destinations["bangkok"].city, "property_type": PropertyType.HOTEL,
                "star_rating": 4, "address": "Sukhumvit Soi 11, Bangkok",
                "phone": "+6620000000", "email": "stay@siamgarden.local",
                "short_description": "Quiet courtyard hotel five minutes from the BTS.",
                "short_description_bn": "বিটিএস থেকে পাঁচ মিনিটের দূরত্বে শান্ত উঠানওয়ালা হোটেল।",
                "description": (
                    "A restored shophouse hotel with a courtyard pool and a rooftop bar, "
                    "walking distance to Sukhumvit's food scene."
                ),
                "description_bn": (
                    "উঠানের পুল ও ছাদে বারসহ পুনরুদ্ধার করা শপহাউস হোটেল, সুখুমভিটের "
                    "খাবারের জগতে হাঁটা দূরত্বে।"
                ),
                "status": HotelStatus.ACTIVE, "is_featured": True, "tax_pct": Decimal("7.00"),
                "check_in_time": "14:00", "check_out_time": "12:00",
                "verified_at": timezone.now(),
            },
        )
        siam.facilities.add(wifi, pool)

        garden, _ = RoomType.objects.update_or_create(
            hotel=siam, code="GRD",
            defaults={
                "name": "Garden room", "name_bn": "গার্ডেন রুম", "max_adults": 2, "max_children": 1,
                "max_occupancy": 3, "bed_configuration": "Queen bed",
                "base_price": Decimal("7200.00"), "currency": "BDT",
                "default_inventory": 15, "extra_bed_price": Decimal("1500.00"),
                "max_extra_beds": 1, "size_sqm": 26,
            },
        )
        garden.amenities.add(aircon)
        garden.meal_plans.add(breakfast)

        one, _ = Hotel.objects.update_or_create(
            slug="sundarbans-eco-lodge",
            defaults={
                "name": "Sundarbans Eco Lodge", "name_bn": "সুন্দরবন ইকো লজ",
                "destination": destinations["coxs"],
                "property_type": PropertyType.HOMESTAY, "star_rating": 3,
                "address": "Mongla, Bagerhat",
                "short_description": "Solar-powered cabins at the mangrove's edge.",
                "short_description_bn": "ম্যানগ্রোভের কিনারায় সৌরবিদ্যুতের কেবিন।",
                "description": "Twelve cabins, guided mangrove walks, and no mobile signal.",
                "description_bn": "বারোটি কেবিন, গাইডসহ ম্যানগ্রোভ হাঁটা, আর কোনো মোবাইল সিগন্যাল নেই।",
                "status": HotelStatus.ACTIVE, "tax_pct": Decimal("5.00"),
            },
        )
        cabin, _ = RoomType.objects.update_or_create(
            hotel=one, code="CBN",
            defaults={"name": "Cabin", "name_bn": "কেবিন", "max_adults": 2, "max_children": 0,
                      "max_occupancy": 2, "bed_configuration": "Twin beds",
                      "base_price": Decimal("5200.00"), "currency": "BDT",
                      "default_inventory": 5},
        )
        cabin.meal_plans.add(breakfast)

        return {"ocean": ocean, "siam": siam, "sundarbans": one,
                "deluxe": deluxe, "family": family, "garden": garden, "cabin": cabin}

    def _inventory(self, hotels: dict) -> None:
        today = timezone.localdate()
        room_types = RoomType.objects.filter(
            hotel__in=[hotels["ocean"], hotels["siam"], hotels["sundarbans"]]
        )
        for room_type in room_types:
            for offset in range(-5, 121):
                day = get_or_create_inventory_day(room_type, today + timedelta(days=offset))
                if day.total_rooms != room_type.default_inventory:
                    day.total_rooms = room_type.default_inventory
                    day.save(update_fields=["total_rooms", "updated_at"])

    # -- packages ------------------------------------------------------
    def _packages(self, destinations: dict, hotels: dict, users: dict) -> list:
        created = []
        for spec in PACKAGES:
            existing = Package.objects.filter(slug=spec["slug"]).first()
            if existing and existing.versions.filter(
                status=VersionStatus.PUBLISHED
            ).exists():
                # Published content is immutable by design. Re-running the seed
                # must not attempt a rewrite; only departures are topped up.
                self._departures(
                    existing.versions.filter(status=VersionStatus.PUBLISHED).first(), spec
                )
                created.append(existing)
                continue
            category, _ = PackageCategory.objects.get_or_create(
                slug=spec["category"].lower(),
                defaults={"name": spec["category"]},
            )
            hotel = hotels["ocean"] if spec["package_type"] == PackageType.DOMESTIC else hotels["siam"]
            room = hotels["deluxe"] if spec["package_type"] == PackageType.DOMESTIC else hotels["garden"]
            destination = (destinations["coxs"] if spec["package_type"] == PackageType.DOMESTIC
                           else destinations["bangkok"])

            package, _ = Package.objects.update_or_create(
                slug=spec["slug"],
                defaults={
                    "name": spec["name"], "name_bn": spec.get("name_bn", ""),
                    "code": spec["code"], "category": category,
                    "package_type": spec["package_type"], "summary": spec["summary"],
                    "summary_bn": spec.get("summary_bn", ""),
                    "description": spec["description"],
                    "description_bn": spec.get("description_bn", ""),
                    "highlights": ["Sea air", "Local food", "Guided days"],
                    "highlights_bn": spec.get("highlights_bn", []),
                    "inclusions": ["Accommodation and transfers", "Listed activities",
                                   "Daily breakfast"],
                    "inclusions_bn": spec.get("inclusions_bn", []),
                    "exclusions": ["International flights", "Visas", "Personal expenses",
                                   "Tips"],
                    "exclusions_bn": spec.get("exclusions_bn", []),
                    "terms": "Prices are per party. Full payment is due within 24 hours of booking.",
                    "terms_bn": spec.get("terms_bn", ""),
                    "status": PackageStatus.DRAFT, "is_featured": True,
                },
            )
            package.destinations.add(destination)

            version, _ = PackageVersion.objects.get_or_create(
                package=package, version_number=1,
                defaults={
                    "status": VersionStatus.DRAFT, "party_adults": spec["adults"],
                    "party_children": spec["children"], "party_rooms": spec["rooms"],
                    "duration_days": spec["duration"], "seat_capacity": spec["seat_capacity"],
                    "tax_pct": Decimal("5.00"), "change_summary": "Initial published version",
                },
            )

            days_bn = spec.get("days_bn", [])
            for index, (title, body) in enumerate(spec["days"], start=1):
                title_bn, body_bn = (days_bn[index - 1] if index <= len(days_bn)
                                     else ("", ""))
                PackageDay.objects.update_or_create(
                    version=version, day_number=index,
                    defaults={"title": title, "description": body,
                              "title_bn": title_bn, "description_bn": body_bn},
                )

            nights = spec["duration"] - 1
            PackageHotelComponent.objects.update_or_create(
                version=version, hotel=hotel, room_type=room,
                defaults={
                    "day_from": 1, "day_to": 1 + nights // 2, "rooms": spec["rooms"],
                    "cost_per_night": spec["cost_per_night"], "currency": "BDT",
                },
            )
            sheet, _ = PackageCostSheet.objects.update_or_create(
                version=version,
                defaults={
                    "currency": "BDT", "status": CostSheetStatus.APPROVED,
                    "markup_pct": spec["markup"], "approved_by": users["admin"],
                    "approved_at": timezone.now(),
                },
            )
            sheet.components.all().delete()
            for component_type, description, amount in [
                (CostComponentType.HOTEL, f"{hotel.name} — {nights} nights",
                 spec["cost_per_night"] * nights),
                (CostComponentType.TRANSPORT, "Return transfers and ground transport",
                 spec["transport"]),
                (CostComponentType.ACTIVITY, "Guided activities", spec["activities"]),
            ]:
                PackageCostComponent.objects.create(
                    cost_sheet=sheet, component_type=component_type,
                    description=description, quantity=Decimal("1"),
                    unit_cost=amount, amount=amount, currency="BDT",
                    converted_amount=amount, fx_rate_value=Decimal("1.00000000"), fx_derived=True,
                    fx_rate_date=timezone.localdate(),
                )

            from apps.packages.costing import recalculate_totals

            recalculate_totals(sheet, actor=users["admin"])
            sheet.refresh_from_db()

            selling = (sheet.final_cost * (Decimal("100") + spec["markup"]) / Decimal("100")
                       ).quantize(Decimal("0.01"))
            PackagePricing.objects.update_or_create(
                cost_sheet=sheet,
                defaults={
                    "currency": "BDT", "calculated_selling_price": selling,
                    "b2c_selling_price": selling, "b2b_selling_price": spec["b2b"],
                    "approved_by": users["admin"], "approved_at": timezone.now(),
                },
            )

            # Publishing goes through the domain service so readiness checks and
            # the package's own published state stay consistent.
            version.publish(users["admin"])
            package.refresh_from_db()

            self._departures(version, spec)
            created.append(package)
        return created

    def _departures(self, version, spec: dict) -> None:
        """Create the demo departures; safe to re-run after publication."""
        today = timezone.localdate()
        for weeks in (3, 5, 8):
            departure_date = today + timedelta(weeks=weeks)
            PackageDeparture.objects.update_or_create(
                version=version, departure_date=departure_date,
                defaults={
                    "return_date": departure_date + timedelta(days=spec["duration"] - 1),
                    "seat_capacity": spec["seat_capacity"] // 2,
                    "status": DepartureStatus.SCHEDULED,
                },
            )

    # -- agency and pricing -------------------------------------------
    def _agency(self, users: dict, packages: list) -> None:
        agency, _ = Agency.objects.get_or_create(
            slug="dhaka-travel-partners",
            defaults={
                "name": "Dhaka Travel Partners", "code": "DTP",
                "legal_name": "Dhaka Travel Partners Ltd",
                "status": AgencyStatus.ACTIVE, "tier": "GOLD",
                "billing_mode": "RESELLER", "commission_pct": Decimal("8.00"),
                "currency": "BDT", "credit_limit": Decimal("500000.00"),
                "contact_name": "Shahid Agency", "contact_email": "agency@atlas.local",
                "contact_phone": "+8801800000000", "city": "Dhaka",
                "country": Country.objects.get(iso2="BD"),
                "owner": users["agency"],
                "approved_at": timezone.now(),
            },
        )
        AgencyMembership.objects.get_or_create(
            agency=agency, user=users["agency"],
            defaults={"role": "OWNER", "can_view_financials": True},
        )

    def _pricing(self) -> None:
        Currency.objects.get_or_create(code="BDT", defaults={"name": "Bangladeshi Taka",
                                                            "symbol": "৳"})
        Currency.objects.get_or_create(code="USD", defaults={"name": "US Dollar",
                                                            "symbol": "$"})
        FxRate.objects.get_or_create(
            base_currency="USD", quote_currency="BDT",
            effective_date=timezone.localdate(),
            defaults={"rate": Decimal("120.00000000"), "source": "SEED"},
        )
        PriceBook.objects.get_or_create(
            name="B2C default 2026", segment=PriceSegment.B2C, currency="BDT",
            valid_from=date(timezone.localdate().year, 1, 1),
            valid_to=date(timezone.localdate().year, 12, 31),
            defaults={"priority": 10},
        )
        b2b_book, _ = PriceBook.objects.get_or_create(
            name="B2B agency 2026", segment=PriceSegment.B2B, currency="BDT",
            valid_from=date(timezone.localdate().year, 1, 1),
            valid_to=date(timezone.localdate().year, 12, 31),
            defaults={"priority": 10, "notes": "Standing agency net rate."},
        )
        PriceBookRule.objects.get_or_create(
            price_book=b2b_book, kind=PriceRuleKind.BASE,
            name="Agency net rate",
            defaults={"adjustment_pct": Decimal("-8.00"), "priority": 10},
        )
        Coupon.objects.get_or_create(
            code="ATLAS10",
            defaults={
                "name": "Ten percent welcome", "discount_pct": Decimal("10.00"),
                "min_spend": Decimal("20000.00"), "valid_from": timezone.localdate(),
                "valid_to": timezone.localdate() + timedelta(days=90),
                "max_uses": 200, "is_active": True,
            },
        )
        SiteSetting.get("CHECKOUT_HOLD_MINUTES")
