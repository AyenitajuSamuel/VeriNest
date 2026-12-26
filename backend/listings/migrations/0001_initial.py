import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="PropertyListing",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=180)),
                ("property_type", models.CharField(choices=[("apartment", "Apartment"), ("self_contained", "Self-contained"), ("duplex", "Duplex"), ("house", "House")], max_length=32)),
                ("area", models.CharField(max_length=120)),
                ("address", models.CharField(max_length=240)),
                ("rent_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("rent_period", models.CharField(choices=[("year", "per year"), ("month", "per month")], default="year", max_length=12)),
                ("agency_fee", models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ("legal_fee", models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ("caution_fee", models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ("bedrooms", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("bathrooms", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("description", models.TextField()),
                ("facilities", models.JSONField(blank=True, default=list)),
                ("availability", models.BooleanField(default=True)),
                ("status", models.CharField(choices=[("pending", "Pending review"), ("corrections", "Corrections requested"), ("approved", "Approved"), ("rejected", "Rejected"), ("unpublished", "Unpublished"), ("unavailable", "Unavailable")], db_index=True, default="pending", max_length=16)),
                ("submitter_name", models.CharField(max_length=120)),
                ("submitter_phone", models.CharField(max_length=32)),
                ("submitter_email", models.EmailField(blank=True, max_length=254)),
                ("submitter_role", models.CharField(choices=[("agent", "Agent"), ("landlord", "Landlord")], max_length=12)),
                ("identity_review", models.CharField(choices=[("not_reviewed", "Not reviewed"), ("reviewed", "Agent details reviewed")], default="not_reviewed", max_length=20)),
                ("identity_reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("property_inspected", models.BooleanField(default=False)),
                ("property_inspected_at", models.DateTimeField(blank=True, null=True)),
                ("is_demo", models.BooleanField(db_index=True, default=False)),
                ("status_reason", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.CreateModel(
            name="ListingReport",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("reason", models.CharField(max_length=120)),
                ("details", models.TextField(blank=True)),
                ("reporter_contact", models.CharField(blank=True, max_length=120)),
                ("status", models.CharField(choices=[("open", "Open"), ("reviewing", "Reviewing"), ("closed", "Closed")], db_index=True, default="open", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("listing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reports", to="listings.propertylisting")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.CreateModel(
            name="InspectionRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("tenant_name", models.CharField(max_length=120)),
                ("tenant_phone", models.CharField(max_length=32)),
                ("preferred_datetime", models.CharField(blank=True, max_length=80)),
                ("message", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("new", "New"), ("contacted", "Contacted"), ("closed", "Closed")], db_index=True, default="new", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("listing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="inspection_requests", to="listings.propertylisting")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.CreateModel(
            name="ListingImage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("image", models.FileField(blank=True, upload_to="listing-photos/%Y/%m/")),
                ("remote_url", models.URLField(blank=True)),
                ("alt_text", models.CharField(blank=True, max_length=180)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("listing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="images", to="listings.propertylisting")),
            ],
        ),
        migrations.CreateModel(
            name="ListingStatusChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("from_status", models.CharField(blank=True, max_length=16)),
                ("to_status", models.CharField(choices=[("pending", "Pending review"), ("corrections", "Corrections requested"), ("approved", "Approved"), ("rejected", "Rejected"), ("unpublished", "Unpublished"), ("unavailable", "Unavailable")], max_length=16)),
                ("reason", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("changed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("listing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="status_history", to="listings.propertylisting")),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
