from django.utils import timezone
from django.contrib.auth import logout
from django.contrib import messages
from django.shortcuts import redirect

class RefreshPermissionsMiddleware:
    """
    Clears the Django permission cache on every request so that
    permission changes made in the Admin panel take effect immediately
    without requiring the user to log out and log back in.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            if hasattr(request.user, '_perm_cache'):
                del request.user._perm_cache
            if hasattr(request.user, '_user_perm_cache'):
                del request.user._user_perm_cache
            if hasattr(request.user, '_group_perm_cache'):
                del request.user._group_perm_cache

        response = self.get_response(request)
        return response

class SubscriptionExpiryMiddleware:
    """
    Ensures that users with an expired subscription are logged out.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not request.user.is_superuser:
            if request.user.subscription_end and request.user.subscription_end < timezone.now():
                logout(request)
                messages.error(request, "Your subscription has expired. Please contact the administrator.")
                return redirect('login')
        
        response = self.get_response(request)
        return response
