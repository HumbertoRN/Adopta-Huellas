from django.urls import include, path
from . import views, views_dashboard

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Mascotas (catálogo público)
    path('pets/<uuid:pk>/', views.pet_detail, name='pet_detail'),

    # Dashboard
    path('dashboard/', views_dashboard.dashboard, name='dashboard'),

    # Solicitudes del usuario
    path('my-requests/', views.my_requests, name='my_requests'),

    
    path('', include('adopciones.urls_pets')),

   
    path('', include('adopciones.urls_requests')),

    path('', include('adopciones.urls_catalog')),
]
