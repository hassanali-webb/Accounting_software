from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from .models import User, AuditLog

DEFAULT_PERMISSIONS = [
    # Accounting
    ('accounting', 'account', 'view_account'),
    ('accounting', 'account', 'add_account'),
    ('accounting', 'journalentry', 'view_journalentry'),
    ('accounting', 'journalentry', 'add_journalentry'),
    # Inventory
    ('inventory', 'product', 'view_product'),
    ('inventory', 'product', 'add_product'),
    ('inventory', 'transaction', 'view_transaction'),
    ('inventory', 'transaction', 'add_transaction'),
]

@receiver(post_save, sender=User)
def assign_default_permissions(sender, instance, created, **kwargs):
    """Auto-assign standard ERP permissions to new non-superuser accounts."""
    if created and not instance.is_superuser:
        for app_label, model_name, codename in DEFAULT_PERMISSIONS:
            try:
                perm = Permission.objects.get(
                    codename=codename,
                    content_type__app_label=app_label,
                    content_type__model=model_name,
                )
                instance.user_permissions.add(perm)
            except Permission.DoesNotExist:
                pass

def get_client_ip(request):
    if not request:
        return None
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    AuditLog.objects.create(
        user=user,
        action="LOGIN",
        description=f"User {user.username} logged in successfully.",
        ip_address=get_client_ip(request)
    )

@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    if user:
        AuditLog.objects.create(
            user=user,
            action="LOGOUT",
            description=f"User {user.username} logged out.",
            ip_address=get_client_ip(request)
        )

@receiver(user_login_failed)
def log_user_login_failed(sender, credentials, request, **kwargs):
    AuditLog.objects.create(
        user=None,
        action="LOGIN_FAILED",
        description=f"Failed login attempt for username: {credentials.get('username')}",
        ip_address=get_client_ip(request)
    )
