from django.contrib import admin

from .models import InspectionRequest, ListingImage, ListingReport, ListingStatusChange, PropertyListing


class ListingImageInline(admin.TabularInline):
    model = ListingImage
    extra = 0


@admin.register(PropertyListing)
class PropertyListingAdmin(admin.ModelAdmin):
    list_display = ("title", "area", "rent_amount", "status", "availability", "identity_review", "property_inspected", "created_at")
    list_filter = ("status", "availability", "identity_review", "property_inspected", "property_type", "is_demo")
    search_fields = ("title", "area", "address", "submitter_name", "submitter_phone")
    readonly_fields = ("created_at", "updated_at", "reviewed_at")
    inlines = (ListingImageInline,)


@admin.register(InspectionRequest)
class InspectionRequestAdmin(admin.ModelAdmin):
    list_display = ("listing", "tenant_name", "tenant_phone", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("tenant_name", "tenant_phone", "listing__title")


@admin.register(ListingReport)
class ListingReportAdmin(admin.ModelAdmin):
    list_display = ("listing", "reason", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("listing__title", "reason", "reporter_contact")


@admin.register(ListingStatusChange)
class ListingStatusChangeAdmin(admin.ModelAdmin):
    list_display = ("listing", "from_status", "to_status", "changed_by", "created_at")
    list_filter = ("to_status", "created_at")
    readonly_fields = ("listing", "from_status", "to_status", "reason", "changed_by", "created_at")
