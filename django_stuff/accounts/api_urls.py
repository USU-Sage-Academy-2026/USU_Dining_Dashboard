from django.urls import path
from . import views

urlpatterns = [
    path("order-meta/", views.order_meta),
    path("order-data/", views.order_data),
    path("csrf/", views.csrf),
    path("session/", views.session_status),
    path("upload/", views.upload_data),
    path("imports/", views.import_history),
    path("imports/<int:import_id>/delete/", views.delete_import),
]
