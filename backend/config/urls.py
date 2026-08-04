from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    # Must match whatever this is proxied as in Caddyfile
    path('admin/', admin.site.urls),
    path('api/', include("api.urls")),
]
