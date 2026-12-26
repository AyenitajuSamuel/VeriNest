from django.urls import path

from . import views

urlpatterns = [
    path("csrf/", views.csrf_token, name="csrf-token"),
    path("listings/", views.public_listings, name="public-listings"),
    path("images/<int:image_id>/", views.public_listing_image, name="public-listing-image"),
    path("listings/submit/", views.submit_listing, name="submit-listing"),
    path("listings/<uuid:listing_id>/", views.public_listing_detail, name="public-listing-detail"),
    path("listings/<uuid:listing_id>/inspection/", views.create_inspection_request, name="inspection-request"),
    path("listings/<uuid:listing_id>/reports/", views.create_listing_report, name="listing-report"),
    path("admin/session/", views.admin_session, name="admin-session"),
    path("admin/login/", views.admin_login, name="admin-login"),
    path("admin/logout/", views.admin_logout, name="admin-logout"),
    path("admin/overview/", views.admin_overview, name="admin-overview"),
    path("admin/images/<int:image_id>/", views.admin_listing_image, name="admin-listing-image"),
    path("admin/listings/<uuid:listing_id>/", views.admin_listing_detail, name="admin-listing-detail"),
    path("admin/listings/<uuid:listing_id>/action/", views.admin_listing_action, name="admin-listing-action"),
    path("admin/requests/<uuid:request_id>/", views.admin_update_inspection, name="admin-update-inspection"),
    path("admin/reports/<uuid:report_id>/", views.admin_update_report, name="admin-update-report"),
]
