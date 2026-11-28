from django.urls import path
from . import views_pets

urlpatterns = [
    path('manage/pets/', views_pets.pet_list, name='pet_list'),
    path('manage/pets/new/', views_pets.pet_create, name='pet_create'),
    path('manage/pets/<uuid:pk>/edit/', views_pets.pet_update, name='pet_update'),
    path('manage/pets/<uuid:pk>/delete/', views_pets.pet_delete, name='pet_delete'),
]
