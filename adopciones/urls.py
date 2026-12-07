from django.urls import path

from . import views, views_compras, views_productos, views_tienda

urlpatterns = [
    # Público y login
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('pets/<uuid:pk>/', views.pet_detail, name='pet_detail'),

    # Solicitudes del adoptante
    path('pets/<uuid:pet_id>/adopt/', views.request_create, name='request_create'),
    path('my-requests/', views.my_requests, name='my_requests'),
    path('my-requests/<uuid:pk>/edit/', views.request_update, name='request_update'),
    path('my-requests/<uuid:pk>/cancel/', views.request_cancel, name='request_cancel'),

    # Sprint 4: tienda (Alexis)
    path('tienda/', views_tienda.product_list, name='product_list'),
    path('tienda/<uuid:pk>/agregar/', views_tienda.add_to_cart, name='add_to_cart'),

    # Sprint 4: detalle de producto (Mariano)
    path('tienda/producto/<uuid:pk>/', views_tienda.product_detail, name='product_detail'),

    # Sprint 4: carrito (Lara)
    path('carrito/', views_tienda.cart_detail, name='cart_detail'),
    path('carrito/<uuid:pk>/cantidad/', views_tienda.update_quantity, name='cart_update'),
    path('carrito/<uuid:pk>/eliminar/', views_tienda.remove_item, name='cart_remove'),

    # Sprint 4: vaciar carrito (Said)
    path('carrito/vaciar/', views_tienda.clear_cart, name='cart_clear'),

    # Sprint 5: confirmar compra y mis pedidos (Lara)
    path('carrito/comprar/', views_compras.checkout, name='checkout'),
    path('mis-pedidos/', views_compras.mis_pedidos, name='mis_pedidos'),
    path('mis-pedidos/<uuid:pk>/', views_compras.pedido_detalle, name='pedido_detalle'),

    # Panel
    path('dashboard/', views.dashboard, name='dashboard'),

    # Mascotas
    path('manage/pets/', views.pet_list, name='pet_list'),
    path('manage/pets/new/', views.pet_create, name='pet_create'),
    path('manage/pets/<uuid:pk>/edit/', views.pet_update, name='pet_update'),
    path('manage/pets/<uuid:pk>/delete/', views.pet_delete, name='pet_delete'),

    # Solicitudes (refugio)
    path('manage/requests/', views.shelter_requests, name='shelter_requests'),
    path('manage/requests/<uuid:pk>/approve/', views.request_approve, name='request_approve'),
    path('manage/requests/<uuid:pk>/reject/', views.request_reject, name='request_reject'),
    path('manage/requests/<uuid:pk>/delete/', views.request_delete, name='request_delete'),

    # Usuarios
    path('manage/users/', views.user_list, name='user_list'),
    path('manage/users/<uuid:pk>/edit/', views.user_update, name='user_update'),
    path('manage/users/<uuid:pk>/delete/', views.user_delete, name='user_delete'),

    # Sprint 5: administrar productos (Mariano)
    path('manage/productos/', views_productos.producto_admin_list, name='producto_admin_list'),
    path('manage/productos/new/', views_productos.producto_create, name='producto_create'),
    path('manage/productos/<uuid:pk>/edit/', views_productos.producto_update, name='producto_update'),
    path('manage/productos/<uuid:pk>/delete/', views_productos.producto_delete, name='producto_delete'),

    # Refugios, especies y razas (SIEMPRE al final por el <str:kind>)
    path('manage/<str:kind>/', views.catalog_list, name='catalog_list'),
    path('manage/<str:kind>/new/', views.catalog_create, name='catalog_create'),
    path('manage/<str:kind>/<uuid:pk>/edit/', views.catalog_update, name='catalog_update'),
    path('manage/<str:kind>/<uuid:pk>/delete/', views.catalog_delete, name='catalog_delete'),
]