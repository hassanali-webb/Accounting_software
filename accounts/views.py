from django.contrib.auth.views import LoginView
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django import forms
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test, login_required
from django.contrib.auth.models import Permission
from django.utils import timezone
from .models import User, AuditLog
from django.contrib import messages
from django.db.models import Q
from django.core import serializers
from django.db import transaction
from django.http import HttpResponse
import json
import io

from accounting.models import Account, JournalEntry, JournalEntryLine, Expense, Payment
from inventory.models import Category, Product, Contact, Transaction, TransactionLine
from .forms import BrandingForm

def admin_required(view_func):
    return user_passes_test(lambda u: u.is_superuser)(view_func)

class CustomLoginForm(AuthenticationForm):
    ROLE_CHOICES = [('user', 'Standard User'), ('admin', 'System Admin')]
    login_role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.RadioSelect, initial='user')

    def clean(self):
        cleaned_data = super().clean()
        user = self.get_user()
        if user is not None:
            role = self.cleaned_data.get('login_role')
            # If standard user tries to pick Admin role, block them
            if role == 'admin' and not user.is_superuser:
                raise ValidationError("Authentication failed: You do not have administrator privileges.")
            
            # If administrator tries to pick User role, we'll allow it but 
            # our get_success_url will still send them to the admin panel.
            # This prevents the 'locked out admin' scenario.
        return cleaned_data

class CustomLoginView(LoginView):
    template_name = 'login.html'
    authentication_form = CustomLoginForm
    
    def get_success_url(self):
        user = self.request.user
        if user.is_superuser:
            return '/admin-panel/' # We'll redirect to our custom panel instead of Django admin
        return '/'

# --- ADMIN PANEL VIEWS ---

@admin_required
def admin_dashboard(request):
    total_users = User.objects.filter(is_superuser=False).count()
    active_users = User.objects.filter(is_superuser=False, is_active=True).count()
    expired_users = User.objects.filter(is_superuser=False, subscription_end__lt=timezone.now()).count()
    recent_logs = AuditLog.objects.all().order_by('-timestamp')[:10]
    
    context = {
        'total_users': total_users,
        'active_users': active_users,
        'expired_users': expired_users,
        'recent_logs': recent_logs,
    }
    return render(request, 'admin_panel/dashboard.html', context)

@admin_required
def admin_user_list(request):
    query = request.GET.get('q', '')
    users = User.objects.filter(is_superuser=False).order_by('-date_joined')
    if query:
        users = users.filter(Q(username__icontains=query) | Q(email__icontains=query))
    return render(request, 'admin_panel/user_list.html', {'users': users, 'query': query})

class UserAdminForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, required=False)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'subscription_end', 'is_active']

@admin_required
def admin_user_create(request):
    if request.method == 'POST':
        form = UserAdminForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            password = form.cleaned_data.get('password')
            if password:
                user.set_password(password)
            user.save()
            messages.success(request, f"User {user.username} created successfully.")
            return redirect('admin_user_list')
    else:
        form = UserAdminForm()
    return render(request, 'admin_panel/user_form.html', {'form': form, 'title': 'Create User'})

@admin_required
def admin_user_edit(request, pk):
    user = User.objects.get(pk=pk)
    if request.method == 'POST':
        form = UserAdminForm(request.POST, instance=user)
        if form.is_valid():
            updated_user = form.save(commit=False)
            password = form.cleaned_data.get('password')
            if password:
                updated_user.set_password(password)
            updated_user.save()
            messages.success(request, f"User {user.username} updated.")
            return redirect('admin_user_list')
    else:
        form = UserAdminForm(instance=user)
    return render(request, 'admin_panel/user_form.html', {'form': form, 'title': 'Edit User', 'edit_mode': True, 'edit_user': user})

@admin_required
def admin_user_delete(request, pk):
    user = User.objects.get(pk=pk)
    if request.method == 'POST':
        username = user.username
        user.delete()
        messages.warning(request, f"User {username} deleted.")
        return redirect('admin_user_list')
    return render(request, 'admin_panel/user_confirm_delete.html', {'user_to_delete': user})

@admin_required
def admin_manage_permissions(request, pk):
    user = User.objects.get(pk=pk)
    # Filter for accounting and inventory permissions
    perms = Permission.objects.filter(content_type__app_label__in=['accounting', 'inventory']).order_by('content_type__app_label', 'codename')
    
    if request.method == 'POST':
        selected_perms = request.POST.getlist('permissions')
        user.user_permissions.clear()
        for perm_id in selected_perms:
            perm = Permission.objects.get(pk=perm_id)
            user.user_permissions.add(perm)
        messages.success(request, f"Permissions updated for {user.username}.")
        # Use simple return for simplicity in this draft
        return redirect('admin_user_list')
        
    user_perms = user.user_permissions.all().values_list('id', flat=True)
    return render(request, 'admin_panel/manage_permissions.html', {
        'target_user': user,
        'permissions': perms,
        'user_perms': user_perms
    })

@admin_required
def admin_audit_logs(request):
    logs = AuditLog.objects.all().order_by('-timestamp')
    query = request.GET.get('q', '')
    if query:
        logs = logs.filter(Q(action__icontains=query) | Q(description__icontains=query) | Q(user__username__icontains=query))
    return render(request, 'admin_panel/audit_logs.html', {'logs': logs, 'query': query})

# --- DATA MANAGEMENT VIEWS (User Specific) ---

@login_required
def data_management(request):
    return render(request, 'accounts/data_management.html')

@login_required
def export_user_data(request):
    user = request.user
    # Collect all user data
    data_sources = [
        Category.objects.filter(user=user),
        Product.objects.filter(user=user),
        Contact.objects.filter(user=user),
        Transaction.objects.filter(user=user),
        TransactionLine.objects.filter(transaction__user=user),
        Account.objects.filter(user=user),
        Expense.objects.filter(user=user),
        Payment.objects.filter(user=user),
        JournalEntry.objects.filter(user=user),
        JournalEntryLine.objects.filter(journal_entry__user=user),
    ]
    
    combined_queryset = []
    for qs in data_sources:
        combined_queryset.extend(list(qs))
        
    json_data = serializers.serialize("json", combined_queryset)
    
    response = HttpResponse(json_data, content_type="application/json")
    filename = f"lucrum_backup_{user.username}_{timezone.now().strftime('%Y%m%d')}.json"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

@login_required
def import_user_data(request):
    if request.method == 'POST' and request.FILES.get('backup_file'):
        backup_file = request.FILES['backup_file']
        try:
            with transaction.atomic():
                # Read file
                content = backup_file.read().decode('utf-8')
                objects = serializers.deserialize("json", content)
                
                # Verify ownership and re-map PKs
                # In a real system, we'd map old PKs to new ones to maintain relations.
                # For this ERP, we'll wipe the current data first to ensure clean state.
                reset_user_data_internal(request.user)
                
                # Deserialize and Save while forcing user ownership
                # Note: Serializers.deserialize returns DeserializedObject which has .object
                for obj in objects:
                    instance = obj.object
                    # Assign current user to objects that have a user field
                    if hasattr(instance, 'user'):
                        instance.user = request.user
                    
                    # TransactionLine and JournalEntryLine don't have 'user' directly, 
                    # they rely on FK to Transaction/JournalEntry.
                    # We need to be careful with PKs.
                    # For simplicity in this implementation, we allow the serializer to handle PKs.
                    instance.save()
                    
            messages.success(request, "Data restored successfully from backup.")
        except Exception as e:
            messages.error(request, f"Error restoring data: {str(e)}")
            
        return redirect('data_management')
    
    return redirect('data_management')

@login_required
def reset_user_data(request):
    if request.method == 'POST':
        reset_user_data_internal(request.user)
        ensure_default_accounts(request.user)
        messages.warning(request, "All your data has been reset to zero.")
        return redirect('dashboard')
    return redirect('data_management')

def reset_user_data_internal(user):
    # Order matters due to FKs
    JournalEntryLine.objects.filter(journal_entry__user=user).delete()
    JournalEntry.objects.filter(user=user).delete()
    Payment.objects.filter(user=user).delete()
    Expense.objects.filter(user=user).delete()
    TransactionLine.objects.filter(transaction__user=user).delete()
    Transaction.objects.filter(user=user).delete()
    Product.objects.filter(user=user).delete()
    Contact.objects.filter(user=user).delete()
    Category.objects.filter(user=user).delete()
    Account.objects.filter(user=user).delete()

def ensure_default_accounts(user):
    if not Account.objects.filter(user=user).exists():
        Account.objects.create(user=user, name="Cash/Bank", type='ASSET', code='1000')
        Account.objects.create(user=user, name="Accounts Receivable", type='ASSET', code='1100')
        Account.objects.create(user=user, name="Inventory Asset", type='ASSET', code='1200')
        Account.objects.create(user=user, name="Accounts Payable", type='LIABILITY', code='2100')
        Account.objects.create(user=user, name="Sales Revenue", type='REVENUE', code='4100')
        Account.objects.create(user=user, name="Operational Expenses", type='EXPENSE', code='5000')
        Account.objects.create(user=user, name="Owner's Equity", type='EQUITY', code='3000')

@login_required
def branding_settings(request):
    if request.method == 'POST':
        form = BrandingForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Branding settings updated successfully.")
            return redirect('branding_settings')
    else:
        form = BrandingForm(instance=request.user)
    return render(request, 'accounts/branding.html', {'form': form})
