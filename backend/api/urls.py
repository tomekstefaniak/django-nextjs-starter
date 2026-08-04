from django.urls import include, path

from api.views import CsrfView


urlpatterns = [
    path('csrf/', CsrfView.as_view(), name='csrf'),
    path('users/', include('users.urls')),
    path('oauth/', include("oauth.urls")),
    path('billing/', include("billing.urls")),
]
