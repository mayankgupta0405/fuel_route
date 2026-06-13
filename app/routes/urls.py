from django.urls import path
from routes.views import IndexView, RouteView

urlpatterns = [
    path('', IndexView.as_view(), name='index'),
    path('api/route/', RouteView.as_view(), name='route'),
]
