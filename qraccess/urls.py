from django.urls import path
from . import views

app_name = 'qraccess'

urlpatterns = [
    path('<int:visit_id>/grant/', views.create_grant, name='create_grant'),
    path('<int:grant_id>/qr.png', views.grant_qr_image, name='grant_qr_image'),
    path('<int:grant_id>/revoke/', views.revoke_grant, name='revoke_grant'),
    path('redeem/<uuid:token>/', views.redeem_grant, name='redeem'),
]
