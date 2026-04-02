from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

# Rebranding Admin Console
admin.site.site_header = "Account Manager Administration"
admin.site.site_title = "Account Manager Portal"
admin.site.index_title = "Welcome to Account Manager Control Panel"

class CustomUserAdmin(UserAdmin):
    model = User
    fieldsets = UserAdmin.fieldsets + (
        ('Subscription', {'fields': ('subscription_end',)}),
    )
    list_display = ['username', 'email', 'is_staff', 'is_superuser', 'is_active', 'subscription_end']
    
    class Media:
        css = {
            'all': ('css/admin_custom.css',)
        }
    
admin.site.register(User, CustomUserAdmin)
