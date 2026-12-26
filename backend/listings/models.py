import uuid

from django.conf import settings
from django.db import models


class PropertyListing(models.Model):
    class PropertyType(models.TextChoices):
        APARTMENT = "apartment", "Apartment"
        SELF_CONTAINED = "self_contained", "Self-contained"
        DUPLEX = "duplex", "Duplex"
        HOUSE = "house", "House"

    class RentPeriod(models.TextChoices):
        YEAR = "year", "per year"
        MONTH = "month", "per month"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        CORRECTIONS = "corrections", "Corrections requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        UNPUBLISHED = "unpublished", "Unpublished"
        UNAVAILABLE = "unavailable", "Unavailable"

    class IdentityReview(models.TextChoices):
        NOT_REVIEWED = "not_reviewed", "Not reviewed"
        REVIEWED = "reviewed", "Agent details reviewed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=180)
    property_type = models.CharField(max_length=32, choices=PropertyType.choices)
    area = models.CharField(max_length=120)
    address = models.CharField(max_length=240)
    rent_amount = models.DecimalField(max_digits=12, decimal_places=2)
    rent_period = models.CharField(max_length=12, choices=RentPeriod.choices, default=RentPeriod.YEAR)
    agency_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    legal_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    caution_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    bedrooms = models.PositiveSmallIntegerField(null=True, blank=True)
    bathrooms = models.PositiveSmallIntegerField(null=True, blank=True)
    description = models.TextField()
    facilities = models.JSONField(default=list, blank=True)
    availability = models.BooleanField(default=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    submitter_name = models.CharField(max_length=120)
    submitter_phone = models.CharField(max_length=32)
    submitter_email = models.EmailField(blank=True)
    submitter_role = models.CharField(max_length=12, choices=(("agent", "Agent"), ("landlord", "Landlord")))
    identity_review = models.CharField(max_length=20, choices=IdentityReview.choices, default=IdentityReview.NOT_REVIEWED)
    identity_reviewed_at = models.DateTimeField(null=True, blank=True)
    property_inspected = models.BooleanField(default=False)
    property_inspected_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    status_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.title

    @property
    def is_public(self):
        return self.status == self.Status.APPROVED and self.availability


class ListingImage(models.Model):
    listing = models.ForeignKey(PropertyListing, related_name="images", on_delete=models.CASCADE)
    image = models.FileField(upload_to="listing-photos/%Y/%m/", blank=True)
    remote_url = models.URLField(blank=True)
    alt_text = models.CharField(max_length=180, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.alt_text or f"Photo for {self.listing_id}"


class ListingStatusChange(models.Model):
    listing = models.ForeignKey(PropertyListing, related_name="status_history", on_delete=models.CASCADE)
    from_status = models.CharField(max_length=16, blank=True)
    to_status = models.CharField(max_length=16, choices=PropertyListing.Status.choices)
    reason = models.TextField(blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)


class InspectionRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing = models.ForeignKey(PropertyListing, related_name="inspection_requests", on_delete=models.CASCADE)
    tenant_name = models.CharField(max_length=120)
    tenant_phone = models.CharField(max_length=32)
    preferred_datetime = models.CharField(max_length=80, blank=True)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)


class ListingReport(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REVIEWING = "reviewing", "Reviewing"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing = models.ForeignKey(PropertyListing, related_name="reports", on_delete=models.CASCADE)
    reason = models.CharField(max_length=120)
    details = models.TextField(blank=True)
    reporter_contact = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
