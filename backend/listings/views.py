import json
import mimetypes
import re
from functools import wraps
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.contrib.auth import authenticate, login, logout
from django.db.models import Q
from django.http import FileResponse, JsonResponse
from django.middleware.csrf import get_token
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import InspectionRequest, ListingImage, ListingReport, ListingStatusChange, PropertyListing

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMAGES_PER_LISTING = 8
ILORIN_AREAS = {"Tanke", "Fate", "GRA", "Basin", "Adewole", "Unity", "Sango", "Agbo-Oba", "Taiwo", "Kulende", "Other in Ilorin"}
IMAGE_SIGNATURES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP",
}
IMAGE_EXTENSIONS = {"image/jpeg": {".jpg", ".jpeg"}, "image/png": {".png"}, "image/webp": {".webp"}}


def json_data(request):
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
    return request.POST


def fail(message, status=400, fields=None):
    payload = {"error": message}
    if fields:
        payload["fields"] = fields
    return JsonResponse(payload, status=status)


def public_image(image, request, private=False):
    if image.remote_url:
        return {"url": image.remote_url, "alt": image.alt_text}
    if image.image:
        endpoint = f"/api/admin/images/{image.id}/" if private else f"/api/images/{image.id}/"
        return {"url": endpoint, "alt": image.alt_text}
    return None


def listing_data(listing, request, private=False):
    payload = {
        "id": str(listing.id),
        "title": listing.title,
        "property_type": listing.property_type,
        "property_type_label": listing.get_property_type_display(),
        "area": listing.area,
        "address": listing.address,
        "rent_amount": str(listing.rent_amount),
        "rent_period": listing.rent_period,
        "agency_fee": str(listing.agency_fee) if listing.agency_fee is not None else None,
        "legal_fee": str(listing.legal_fee) if listing.legal_fee is not None else None,
        "caution_fee": str(listing.caution_fee) if listing.caution_fee is not None else None,
        "bedrooms": listing.bedrooms,
        "bathrooms": listing.bathrooms,
        "description": listing.description,
        "facilities": listing.facilities,
        "availability": listing.availability,
        "status": listing.status,
        "agent": {
            "name": listing.submitter_name,
            "phone": listing.submitter_phone,
            "role": listing.submitter_role,
            "identity_review": listing.identity_review,
            "identity_reviewed_at": listing.identity_reviewed_at.isoformat() if listing.identity_reviewed_at else None,
        },
        "property_inspected": listing.property_inspected,
        "property_inspected_at": listing.property_inspected_at.isoformat() if listing.property_inspected_at else None,
        "is_demo": listing.is_demo,
        "images": [item for item in (public_image(image, request, private=private) for image in listing.images.all()) if item],
        "created_at": listing.created_at.isoformat(),
        "updated_at": listing.updated_at.isoformat(),
    }
    if private:
        payload.update({
            "submitter_email": listing.submitter_email,
            "status_reason": listing.status_reason,
            "reviewed_at": listing.reviewed_at.isoformat() if listing.reviewed_at else None,
            "status_history": [
                {
                    "from_status": entry.from_status,
                    "to_status": entry.to_status,
                    "reason": entry.reason,
                    "changed_by": entry.changed_by.get_username() if entry.changed_by else "System",
                    "created_at": entry.created_at.isoformat(),
                }
                for entry in listing.status_history.select_related("changed_by")
            ],
        })
    return payload


def staff_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return fail("Sign in to continue.", status=401)
        if not request.user.is_staff:
            return fail("Administrator access is required.", status=403)
        return view(request, *args, **kwargs)

    return wrapped


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_GET
def public_listings(request):
    listings = PropertyListing.objects.filter(status=PropertyListing.Status.APPROVED, availability=True).prefetch_related("images")
    query = request.GET.get("q", "").strip()
    area = request.GET.get("area", "").strip()
    property_type = request.GET.get("type", "").strip()
    rent_period = request.GET.get("period", "").strip()
    min_rent = request.GET.get("min_rent", "").strip()
    max_rent = request.GET.get("max_rent", "").strip()
    bedrooms = request.GET.get("bedrooms", "").strip()

    if query:
        listings = listings.filter(Q(title__icontains=query) | Q(area__icontains=query) | Q(address__icontains=query) | Q(description__icontains=query))
    if area:
        listings = listings.filter(area__icontains=area)
    if property_type:
        listings = listings.filter(property_type=property_type)
    if rent_period:
        if rent_period not in PropertyListing.RentPeriod.values:
            return fail("Choose a valid rent period.", fields={"period": "Choose yearly or monthly rent."})
        listings = listings.filter(rent_period=rent_period)
    if bedrooms:
        try:
            bedroom_count = int(bedrooms)
            if not 0 <= bedroom_count <= 30:
                raise ValueError
            listings = listings.filter(bedrooms__gte=bedroom_count)
        except ValueError:
            return fail("Bedrooms must be a whole number.", fields={"bedrooms": "Enter a valid bedroom count."})
    for key, value, lookup in (("min_rent", min_rent, "rent_amount__gte"), ("max_rent", max_rent, "rent_amount__lte")):
        if value:
            try:
                amount = Decimal(value)
                if amount < 0:
                    raise InvalidOperation
                listings = listings.filter(**{lookup: amount})
            except InvalidOperation:
                return fail("Rent filters must be valid amounts.", fields={key: "Enter a valid amount."})

    sort = request.GET.get("sort", "newest")
    listings = listings.order_by("rent_amount" if sort == "rent_asc" else "-rent_amount" if sort == "rent_desc" else "-created_at")
    results = [listing_data(listing, request) for listing in listings[:100]]
    return JsonResponse({"count": len(results), "results": results})


@require_GET
def public_listing_detail(request, listing_id):
    try:
        listing = PropertyListing.objects.prefetch_related("images").get(
            id=listing_id,
            status=PropertyListing.Status.APPROVED,
            availability=True,
        )
    except PropertyListing.DoesNotExist:
        return fail("This listing is not available.", status=404)
    return JsonResponse(listing_data(listing, request))


@require_GET
def public_listing_image(request, image_id):
    try:
        image = ListingImage.objects.select_related("listing").get(
            id=image_id,
            listing__status=PropertyListing.Status.APPROVED,
            listing__availability=True,
        )
    except ListingImage.DoesNotExist:
        return fail("This property photo is not available.", status=404)
    return serve_listing_image(image)


@require_GET
@staff_required
def admin_listing_image(request, image_id):
    try:
        image = ListingImage.objects.select_related("listing").get(id=image_id)
    except ListingImage.DoesNotExist:
        return fail("Property photo not found.", status=404)
    return serve_listing_image(image, private=True)


def serve_listing_image(image, private=False):
    if not image.image:
        return fail("Property photo not found.", status=404)
    content_type = mimetypes.guess_type(image.image.name)[0] or "application/octet-stream"
    response = FileResponse(image.image.open("rb"), content_type=content_type)
    response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, no-store" if private else "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def validate_uploaded_image(upload):
    if upload.size > MAX_UPLOAD_BYTES:
        return "Each photo must be 5 MB or smaller."
    checker = IMAGE_SIGNATURES.get(upload.content_type)
    if not checker:
        return "Use a JPG, PNG or WebP photo."
    if Path(upload.name).suffix.lower() not in IMAGE_EXTENSIONS[upload.content_type]:
        return "The photo extension and file type must match. Use JPG, PNG or WebP."
    header = upload.read(16)
    upload.seek(0)
    if not checker(header):
        return "The selected file does not appear to be a valid image."
    return None


@require_POST
@csrf_protect
def submit_listing(request):
    form = request.POST
    required = ("title", "property_type", "area", "address", "rent_amount", "rent_period", "description", "submitter_name", "submitter_phone", "submitter_role")
    missing = [name for name in required if not form.get(name, "").strip()]
    if missing:
        return fail("Complete the required fields to submit your property.", fields={name: "This field is required." for name in missing})
    if form.get("authorized") != "true":
        return fail("Please confirm that the information is accurate and that you are authorised to advertise this property.", fields={"authorized": "Confirmation is required."})
    if form.get("property_type") not in PropertyListing.PropertyType.values:
        return fail("Choose a property type from the list.", fields={"property_type": "Choose a valid property type."})
    if form.get("rent_period") not in PropertyListing.RentPeriod.values:
        return fail("Choose a rent period from the list.", fields={"rent_period": "Choose a valid rent period."})
    if form.get("submitter_role") not in ("agent", "landlord"):
        return fail("Choose agent or landlord.", fields={"submitter_role": "Choose a valid role."})
    if form.get("area", "").strip() not in ILORIN_AREAS:
        return fail("VeriNest currently accepts properties in Ilorin only.", fields={"area": "Choose an Ilorin area."})
    if len(form.get("title", "")) > 180 or len(form.get("area", "")) > 120 or len(form.get("address", "")) > 240:
        return fail("One or more property details are too long.", fields={"title": "Check the length of the property details."})
    if len(form.get("description", "")) > 6000:
        return fail("The description must be 6,000 characters or fewer.", fields={"description": "Keep the description under 6,000 characters."})
    if not 7 <= len(re.sub(r"\D", "", form.get("submitter_phone", ""))) <= 15:
        return fail("Enter a valid phone number.", fields={"submitter_phone": "Enter between 7 and 15 digits."})
    if form.get("submitter_email", "").strip():
        try:
            validate_email(form.get("submitter_email", "").strip())
        except ValidationError:
            return fail("Enter a valid email address.", fields={"submitter_email": "Enter a valid email address."})
    try:
        rent = Decimal(form.get("rent_amount", ""))
        if rent <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return fail("Enter a valid rent amount greater than zero.", fields={"rent_amount": "Enter an amount greater than zero."})

    photo_files = request.FILES.getlist("photos")
    if not photo_files:
        return fail("Add at least one property photo.", fields={"photos": "Add at least one photo."})
    if len(photo_files) > MAX_IMAGES_PER_LISTING:
        return fail(f"You can upload up to {MAX_IMAGES_PER_LISTING} photos.", fields={"photos": f"Choose no more than {MAX_IMAGES_PER_LISTING} files."})
    for photo in photo_files:
        validation_error = validate_uploaded_image(photo)
        if validation_error:
            return fail(validation_error, fields={"photos": validation_error})

    def optional_amount(key):
        value = form.get(key, "").strip()
        if not value:
            return None
        try:
            amount = Decimal(value)
            return amount if amount >= 0 else None
        except InvalidOperation:
            return None

    def optional_rooms(key):
        value = form.get(key, "").strip()
        if not value:
            return None
        try:
            rooms = int(value)
            return rooms if 0 <= rooms <= 30 else None
        except ValueError:
            return None

    amount_errors = {}
    for field in ("agency_fee", "legal_fee", "caution_fee"):
        raw = form.get(field, "").strip()
        if raw and optional_amount(field) is None:
            amount_errors[field] = "Enter a non-negative amount or leave this blank if it is not provided."
    room_errors = {}
    for field in ("bedrooms", "bathrooms"):
        raw = form.get(field, "").strip()
        if raw and optional_rooms(field) is None:
            room_errors[field] = "Enter a whole number from 0 to 30."
    if amount_errors or room_errors:
        return fail("Check the amounts and room counts.", fields={**amount_errors, **room_errors})

    facilities = form.getlist("facilities")
    allowed_facilities = {"Parking", "Water supply", "Prepaid meter", "Fitted kitchen", "Wardrobes", "Security", "Balcony", "Tiled floors"}
    listing = PropertyListing.objects.create(
        title=form.get("title", "").strip(),
        property_type=form.get("property_type"),
        area=form.get("area", "").strip(),
        address=form.get("address", "").strip(),
        rent_amount=rent,
        rent_period=form.get("rent_period"),
        agency_fee=optional_amount("agency_fee"),
        legal_fee=optional_amount("legal_fee"),
        caution_fee=optional_amount("caution_fee"),
        bedrooms=optional_rooms("bedrooms"),
        bathrooms=optional_rooms("bathrooms"),
        description=form.get("description", "").strip(),
        facilities=[item for item in facilities if item in allowed_facilities],
        submitter_name=form.get("submitter_name", "").strip(),
        submitter_phone=form.get("submitter_phone", "").strip(),
        submitter_email=form.get("submitter_email", "").strip(),
        submitter_role=form.get("submitter_role"),
        status=PropertyListing.Status.PENDING,
    )
    for photo in photo_files:
        ListingImage.objects.create(listing=listing, image=photo, alt_text=f"{listing.title} property photo")
    ListingStatusChange.objects.create(listing=listing, to_status=listing.status, reason="Listing submitted for administrator review.")
    return JsonResponse({"id": str(listing.id), "reference": str(listing.id).split("-")[0].upper(), "status": listing.status}, status=201)


@require_POST
@csrf_protect
def create_inspection_request(request, listing_id):
    try:
        listing = PropertyListing.objects.get(id=listing_id, status=PropertyListing.Status.APPROVED, availability=True)
    except PropertyListing.DoesNotExist:
        return fail("This listing is not available.", status=404)
    data = json_data(request)
    if data is None:
        return fail("Send a valid request form.")
    required = ("tenant_name", "tenant_phone")
    missing = [name for name in required if not str(data.get(name, "")).strip()]
    if missing:
        return fail("Add your name and phone number so the agent can follow up.", fields={name: "This field is required." for name in missing})
    item = InspectionRequest.objects.create(
        listing=listing,
        tenant_name=str(data["tenant_name"]).strip()[:120],
        tenant_phone=str(data["tenant_phone"]).strip()[:32],
        preferred_datetime=str(data.get("preferred_datetime", "")).strip()[:80],
        message=str(data.get("message", "")).strip()[:2000],
    )
    return JsonResponse({"id": str(item.id), "status": item.status}, status=201)


@require_POST
@csrf_protect
def create_listing_report(request, listing_id):
    try:
        listing = PropertyListing.objects.get(id=listing_id, status=PropertyListing.Status.APPROVED, availability=True)
    except PropertyListing.DoesNotExist:
        return fail("This listing is not available.", status=404)
    data = json_data(request)
    if data is None or not str(data.get("reason", "")).strip():
        return fail("Choose a reason for reporting this listing.", fields={"reason": "A reason is required."})
    item = ListingReport.objects.create(
        listing=listing,
        reason=str(data["reason"]).strip()[:120],
        details=str(data.get("details", "")).strip()[:2000],
        reporter_contact=str(data.get("reporter_contact", "")).strip()[:120],
    )
    return JsonResponse({"id": str(item.id), "status": item.status}, status=201)


@require_GET
def admin_session(request):
    return JsonResponse({"authenticated": request.user.is_authenticated and request.user.is_staff, "username": request.user.get_username() if request.user.is_authenticated and request.user.is_staff else None})


@require_POST
@csrf_protect
def admin_login(request):
    data = json_data(request)
    if data is None:
        return fail("Send a valid sign-in form.")
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_staff or not user.is_active:
        return fail("Those sign-in details were not recognised.", status=401)
    login(request, user)
    return JsonResponse({"authenticated": True, "username": user.get_username()})


@require_POST
@csrf_protect
def admin_logout(request):
    logout(request)
    return JsonResponse({"authenticated": False})


def admin_inspection_data(item, request):
    return {
        "id": str(item.id),
        "listing_id": str(item.listing_id),
        "listing_title": item.listing.title,
        "tenant_name": item.tenant_name,
        "tenant_phone": item.tenant_phone,
        "preferred_datetime": item.preferred_datetime,
        "message": item.message,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
    }


def admin_report_data(item):
    return {
        "id": str(item.id),
        "listing_id": str(item.listing_id),
        "listing_title": item.listing.title,
        "reason": item.reason,
        "details": item.details,
        "reporter_contact": item.reporter_contact,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
    }


@require_GET
@staff_required
def admin_overview(request):
    pending = PropertyListing.objects.filter(status__in=(PropertyListing.Status.PENDING, PropertyListing.Status.CORRECTIONS)).prefetch_related("images")
    inspection_requests = InspectionRequest.objects.filter(
        status__in=(InspectionRequest.Status.NEW, InspectionRequest.Status.CONTACTED)
    ).select_related("listing")[:10]
    reports = ListingReport.objects.exclude(status=ListingReport.Status.CLOSED).select_related("listing")[:10]
    return JsonResponse({
        "counts": {
            "pending": PropertyListing.objects.filter(status__in=(PropertyListing.Status.PENDING, PropertyListing.Status.CORRECTIONS)).count(),
            "published": PropertyListing.objects.filter(status=PropertyListing.Status.APPROVED, availability=True).count(),
            "inspection_requests": InspectionRequest.objects.filter(status=InspectionRequest.Status.NEW).count(),
            "reports": ListingReport.objects.filter(status=ListingReport.Status.OPEN).count(),
        },
        "listings": [listing_data(item, request, private=True) for item in pending[:30]],
        "inspection_requests": [admin_inspection_data(item, request) for item in inspection_requests],
        "reports": [admin_report_data(item) for item in reports],
    })


@require_GET
@staff_required
def admin_listing_detail(request, listing_id):
    try:
        listing = PropertyListing.objects.prefetch_related("images", "status_history__changed_by").get(id=listing_id)
    except PropertyListing.DoesNotExist:
        return fail("Listing not found.", status=404)
    return JsonResponse(listing_data(listing, request, private=True))


@require_POST
@csrf_protect
@staff_required
def admin_listing_action(request, listing_id):
    try:
        listing = PropertyListing.objects.get(id=listing_id)
    except PropertyListing.DoesNotExist:
        return fail("Listing not found.", status=404)
    data = json_data(request)
    if data is None:
        return fail("Send a valid review action.")
    action = str(data.get("action", ""))
    reason = str(data.get("reason", "")).strip()
    old_status = listing.status

    if action in ("reject", "request_corrections", "unpublish") and not reason:
        return fail("Add a short note for the submitter or review record.", fields={"reason": "A reason is required."})
    if action == "approve":
        listing.status = PropertyListing.Status.APPROVED
        listing.availability = True
        listing.reviewed_at = timezone.now()
        listing.status_reason = ""
    elif action == "reject":
        listing.status = PropertyListing.Status.REJECTED
        listing.reviewed_at = timezone.now()
        listing.status_reason = reason
    elif action == "request_corrections":
        listing.status = PropertyListing.Status.CORRECTIONS
        listing.reviewed_at = timezone.now()
        listing.status_reason = reason
    elif action == "unpublish":
        listing.status = PropertyListing.Status.UNPUBLISHED
        listing.reviewed_at = timezone.now()
        listing.status_reason = reason
    elif action == "mark_unavailable":
        listing.status = PropertyListing.Status.UNAVAILABLE
        listing.availability = False
        listing.reviewed_at = timezone.now()
        listing.status_reason = reason or "Marked unavailable by administrator."
    elif action == "mark_available":
        if listing.status not in (PropertyListing.Status.UNAVAILABLE, PropertyListing.Status.UNPUBLISHED):
            return fail("Only unpublished or unavailable listings can be restored.")
        listing.status = PropertyListing.Status.APPROVED
        listing.availability = True
        listing.status_reason = ""
        listing.reviewed_at = timezone.now()
    elif action == "mark_agent_reviewed":
        listing.identity_review = PropertyListing.IdentityReview.REVIEWED
        listing.identity_reviewed_at = timezone.now()
        reason = reason or "Agent details reviewed by administrator."
    elif action == "mark_inspected":
        if not reason:
            return fail("Record when or how the property inspection was completed.", fields={"reason": "An inspection record is required."})
        listing.property_inspected = True
        listing.property_inspected_at = timezone.now()
        reason = f"Physical inspection recorded: {reason}"
    else:
        return fail("Choose a supported review action.")

    listing.save()
    ListingStatusChange.objects.create(
        listing=listing,
        from_status=old_status,
        to_status=listing.status,
        reason=reason,
        changed_by=request.user,
    )
    return JsonResponse(listing_data(listing, request, private=True))


@require_POST
@csrf_protect
@staff_required
def admin_update_inspection(request, request_id):
    try:
        item = InspectionRequest.objects.select_related("listing").get(id=request_id)
    except InspectionRequest.DoesNotExist:
        return fail("Inspection request not found.", status=404)
    data = json_data(request)
    status = str(data.get("status", "")) if data else ""
    if status not in InspectionRequest.Status.values:
        return fail("Choose a valid request status.")
    item.status = status
    item.save(update_fields=("status",))
    return JsonResponse(admin_inspection_data(item, request))


@require_POST
@csrf_protect
@staff_required
def admin_update_report(request, report_id):
    try:
        item = ListingReport.objects.select_related("listing").get(id=report_id)
    except ListingReport.DoesNotExist:
        return fail("Listing report not found.", status=404)
    data = json_data(request)
    status = str(data.get("status", "")) if data else ""
    if status not in ListingReport.Status.values:
        return fail("Choose a valid report status.")
    item.status = status
    item.save(update_fields=("status",))
    return JsonResponse(admin_report_data(item))
