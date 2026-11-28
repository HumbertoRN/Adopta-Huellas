from django.urls import path
from . import views_catalog

urlpatterns = [
    # Usuarios y roles (van antes que <str:kind> para no confundirse)
    path('manage/users/', views_catalog.user_list, name='user_list'),
    path('manage/users/<uuid:pk>/edit/', views_catalog.user_update, name='user_update'),
    path('manage/users/<uuid:pk>/delete/', views_catalog.user_delete, name='user_delete'),

    # kind = shelters | species | breeds
    path('manage/<str:kind>/', views_catalog.catalog_list, name='catalog_list'),
    path('manage/<str:kind>/new/', views_catalog.catalog_create, name='catalog_create'),
    path('manage/<str:kind>/<uuid:pk>/edit/', views_catalog.catalog_update, name='catalog_update'),
    path('manage/<str:kind>/<uuid:pk>/delete/', views_catalog.catalog_delete, name='catalog_delete'),
]
