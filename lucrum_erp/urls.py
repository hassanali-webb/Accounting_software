from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from accounts.views import (
    CustomLoginView, admin_dashboard, admin_user_list, admin_user_create,
    admin_user_edit, admin_user_delete, admin_manage_permissions, admin_audit_logs,
    data_management, export_user_data, import_user_data, reset_user_data,
    branding_settings
)
from accounting.views import (
    dashboard, create_journal_entry, trial_balance, income_statement, balance_sheet,
    account_list, journal_entry_list, create_account, general_ledger, equity_statement,
    expense_list, create_expense, payment_list, record_payment, backup_database
)
from inventory.views import (
    product_list, transaction_list, create_product, create_transaction,
    contact_list, create_contact, contact_detail, sale_create, purchase_create,
    transaction_detail
)
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    
    path('', dashboard, name='dashboard'),
    
    # Financial Reports
    path('reports/trial-balance/', trial_balance, name='trial_balance'),
    path('reports/income-statement/', income_statement, name='income_statement'),
    path('reports/balance-sheet/', balance_sheet, name='balance_sheet'),
    path('reports/general-ledger/', general_ledger, name='general_ledger'),
    path('reports/equity/', equity_statement, name='equity_statement'),
    
    # Accounting Views
    path('journal-entry/new/', create_journal_entry, name='create_journal_entry'),
    path('journal-entry/', journal_entry_list, name='journal_entry_list'),
    path('account/new/', create_account, name='create_account'),
    path('account/', account_list, name='account_list'),
    path('expenses/', expense_list, name='expense_list'),
    path('expenses/new/', create_expense, name='create_expense'),
    path('payments/', payment_list, name='payment_list'),
    path('payments/new/', record_payment, name='record_payment'),
    
    # Inventory Views
    path('product/new/', create_product, name='create_product'),
    path('product/', product_list, name='product_list'),
    path('sales/new/', sale_create, name='sale_create'),
    path('purchases/new/', purchase_create, name='purchase_create'),
    path('transaction/new/', create_transaction, name='create_transaction'),
    path('transaction/', transaction_list, name='transaction_list'),
    path('transaction/<int:pk>/', transaction_detail, name='transaction_detail'),
    path('contacts/', contact_list, name='contact_list'),
    path('contacts/new/', create_contact, name='create_contact'),
    path('contacts/<int:pk>/', contact_detail, name='contact_detail'),
    
    # Admin Panel (Custom)
    path('admin-panel/', admin_dashboard, name='admin_dashboard'),
    path('admin-panel/users/', admin_user_list, name='admin_user_list'),
    path('admin-panel/users/new/', admin_user_create, name='admin_user_create'),
    path('admin-panel/users/<int:pk>/edit/', admin_user_edit, name='admin_user_edit'),
    path('admin-panel/users/<int:pk>/delete/', admin_user_delete, name='admin_user_delete'),
    path('admin-panel/users/<int:pk>/permissions/', admin_manage_permissions, name='admin_manage_permissions'),
    path('admin-panel/logs/', admin_audit_logs, name='admin_audit_logs'),
    path('admin-panel/backup/', backup_database, name='backup_database'),
    
    # User Data Management
    path('data-management/', data_management, name='data_management'),
    path('data-management/export/', export_user_data, name='export_user_data'),
    path('data-management/import/', import_user_data, name='import_user_data'),
    path('data-management/reset/', reset_user_data, name='reset_user_data'),
    path('accounts/branding/', branding_settings, name='branding_settings'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
