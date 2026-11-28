from django.urls import path
from . import views_requests

urlpatterns = [
    # Adoptante
    path('pets/<uuid:pet_id>/adopt/', views_requests.request_create, name='request_create'),
    path('my-requests/<uuid:pk>/edit/', views_requests.request_update, name='request_update'),
    path('my-requests/<uuid:pk>/cancel/', views_requests.request_cancel, name='request_cancel'),

    # Refugio / admin
    path('manage/requests/', views_requests.shelter_requests, name='shelter_requests'),
    path('manage/requests/<uuid:pk>/approve/', views_requests.request_approve, name='request_approve'),
    path('manage/requests/<uuid:pk>/reject/', views_requests.request_reject, name='request_reject'),
    path('manage/requests/<uuid:pk>/delete/', views_requests.request_delete, name='request_delete'),
]
