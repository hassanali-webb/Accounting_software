from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    """
    Custom User model for Lucrum ERP. 
    Extends Django's AbstractUser to include subscription and role details.
    """
    subscription_end = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="If set, local time when the user's subscription expires."
    )
    logo = models.ImageField(upload_to='logos/', null=True, blank=True)
    business_details = models.TextField(blank=True, help_text="Business details like address, phone etc. to shown on invoices.")

    def __str__(self):
        return self.username

class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} - {self.action} at {self.timestamp}"
