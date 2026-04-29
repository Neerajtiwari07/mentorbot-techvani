
from django.contrib import admin
from django.urls import path, include
# Custom logout redirect for admin
admin.site.site_header = "TechVani"
admin.site.site_title = " Admin TechVani"
admin.site.index_title = "TechVani"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('',include('myapp.urls'))
]
