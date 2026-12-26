from decimal import Decimal

from django.core.management.base import BaseCommand

from listings.models import ListingImage, ListingStatusChange, PropertyListing


SAMPLES = [
    {
        "title": "Three-bedroom apartment near Tanke",
        "property_type": "apartment",
        "area": "Tanke",
        "address": "Tanke, Ilorin",
        "rent_amount": "650000",
        "agency_fee": "65000",
        "legal_fee": "30000",
        "caution_fee": None,
        "bedrooms": 3,
        "bathrooms": 3,
        "facilities": ["Parking", "Water supply", "Prepaid meter", "Security"],
        "photo": "photo-1600585154340-be6161a56a0c",
    },
    {
        "title": "Bright two-bedroom flat in Fate",
        "property_type": "apartment",
        "area": "Fate",
        "address": "Fate, Ilorin",
        "rent_amount": "500000",
        "agency_fee": None,
        "legal_fee": "25000",
        "caution_fee": "50000",
        "bedrooms": 2,
        "bathrooms": 2,
        "facilities": ["Water supply", "Prepaid meter", "Fitted kitchen", "Balcony"],
        "photo": "photo-1600607687939-ce8a6c25118c",
    },
    {
        "title": "Four-bedroom duplex with a balcony",
        "property_type": "duplex",
        "area": "GRA",
        "address": "GRA, Ilorin",
        "rent_amount": "1200000",
        "agency_fee": "120000",
        "legal_fee": None,
        "caution_fee": "100000",
        "bedrooms": 4,
        "bathrooms": 4,
        "facilities": ["Parking", "Security", "Balcony", "Wardrobes"],
        "photo": "photo-1600607687920-4e2a09cf159d",
    },
    {
        "title": "Self-contained apartment in Basin",
        "property_type": "self_contained",
        "area": "Basin",
        "address": "Basin, Ilorin",
        "rent_amount": "280000",
        "agency_fee": None,
        "legal_fee": None,
        "caution_fee": None,
        "bedrooms": 1,
        "bathrooms": 1,
        "facilities": ["Water supply", "Prepaid meter", "Tiled floors"],
        "photo": "photo-1600566753086-00f18fb6b3ea",
    },
    {
        "title": "Two-bedroom home in Adewole",
        "property_type": "house",
        "area": "Adewole",
        "address": "Adewole, Ilorin",
        "rent_amount": "420000",
        "agency_fee": "42000",
        "legal_fee": "20000",
        "caution_fee": "40000",
        "bedrooms": 2,
        "bathrooms": 2,
        "facilities": ["Parking", "Water supply", "Fitted kitchen"],
        "photo": "photo-1600047509807-ba8f99d2cdde",
    },
    {
        "title": "Three-bedroom apartment in Unity",
        "property_type": "apartment",
        "area": "Unity",
        "address": "Unity Road, Ilorin",
        "rent_amount": "720000",
        "agency_fee": None,
        "legal_fee": "35000",
        "caution_fee": None,
        "bedrooms": 3,
        "bathrooms": 2,
        "facilities": ["Parking", "Prepaid meter", "Wardrobes", "Balcony"],
        "photo": "photo-1600607687939-ce8a6c25118c",
    },
]


class Command(BaseCommand):
    help = "Create clearly marked illustrative listings for a local VeriNest demo."

    def handle(self, *args, **options):
        created = 0
        for sample in SAMPLES:
            title = sample["title"]
            listing, was_created = PropertyListing.objects.get_or_create(
                title=title,
                is_demo=True,
                defaults={
                    **{key: value for key, value in sample.items() if key != "photo"},
                    "rent_amount": Decimal(sample["rent_amount"]),
                    "status": PropertyListing.Status.APPROVED,
                    "availability": True,
                    "is_demo": True,
                    "submitter_name": "Demo Agent",
                    "submitter_phone": "+2348000000000",
                    "submitter_role": "agent",
                    "description": "Illustrative sample listing for the VeriNest MVP. This demonstration record is not a real home or verified property; replace it with accurate, administrator-reviewed inventory before launch.",
                    "bedrooms": sample["bedrooms"],
                    "bathrooms": sample["bathrooms"],
                },
            )
            if not was_created:
                continue
            ListingImage.objects.create(
                listing=listing,
                remote_url=f"https://images.unsplash.com/{sample['photo']}?auto=format&fit=crop&w=1200&q=85",
                alt_text=f"Illustrative demo property image for {listing.title}",
            )
            ListingStatusChange.objects.create(
                listing=listing,
                to_status=listing.status,
                reason="Demonstration record created by seed_demo; not a real listing or verification.",
            )
            created += 1
        self.stdout.write(self.style.SUCCESS(f"Created {created} illustrative demo listings. Existing demo listings were left unchanged."))
