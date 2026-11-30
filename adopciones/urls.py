from django.urls import include, path
from . import views, views_dashboard, views_tienda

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

    # Sprint 4: tienda (Alexis)
    path('tienda/', views_tienda.product_list, name='product_list'),
    path('tienda/<uuid:pk>/agregar/', views_tienda.add_to_cart, name='add_to_cart'),

    # Sprint 4: carrito (Lara)
    path('carrito/', views_tienda.cart_detail, name='cart_detail'),
    path('carrito/<uuid:pk>/cantidad/', views_tienda.update_quantity, name='cart_update'),
    path('carrito/<uuid:pk>/eliminar/', views_tienda.remove_item, name='cart_remove'),
]
