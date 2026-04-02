from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from .models import Product, Transaction, Contact
from .forms import ProductForm, TransactionForm, TransactionLineFormSet, ContactForm
from accounting.models import Account, JournalEntry, JournalEntryLine
from django.db.models import Sum

@login_required
@permission_required('inventory.view_product', raise_exception=True)
def product_list(request):
    products = Product.objects.filter(user=request.user).order_by('name')
    return render(request, 'inventory/product_list.html', {'products': products})

@login_required
@permission_required('inventory.add_product', raise_exception=True)
def create_product(request):
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save(commit=False)
            product.user = request.user
            product.save()
            return redirect('product_list')
    else:
        form = ProductForm()
    return render(request, 'inventory/product_form.html', {'form': form})

@login_required
@permission_required('inventory.view_transaction', raise_exception=True)
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user).order_by('-date', '-id')
    return render(request, 'inventory/transaction_list.html', {'transactions': transactions})

@login_required
@permission_required('inventory.add_transaction', raise_exception=True)
def sale_create(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        formset = TransactionLineFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            transaction = form.save(commit=False)
            transaction.type = 'SALE'
            transaction.user = request.user
            transaction.save()
            lines = formset.save(commit=False)
            for line in lines:
                line.transaction = transaction
                line.save()
                product = line.product
                product.current_stock -= line.quantity
                product.save()
            formset.save_m2m()
            
            # Accounting Integration
            try:
                ar_acc, _ = Account.objects.get_or_create(user=request.user, name="Accounts Receivable", type='ASSET', defaults={'code': '1100'})
                sales_acc, _ = Account.objects.get_or_create(user=request.user, name="Sales Revenue", type='REVENUE', defaults={'code': '4100'})
                je = JournalEntry.objects.create(user=request.user, date=transaction.date, description=f"Sale #{transaction.id} - {transaction.contact.name}")
                JournalEntryLine.objects.create(journal_entry=je, account=ar_acc, debit=transaction.total_amount)
                JournalEntryLine.objects.create(journal_entry=je, account=sales_acc, credit=transaction.total_amount)
            except Exception: pass
                
            return redirect('transaction_list')
    else:
        form = TransactionForm(initial={'type': 'SALE'})
        form.fields['type'].widget = forms.HiddenInput()
        form.fields['contact'].queryset = Contact.objects.filter(user=request.user, type='CUSTOMER')
        formset = TransactionLineFormSet()
    return render(request, 'inventory/transaction_form.html', {'form': form, 'formset': formset, 'title': 'New Sale (Invoice)'})

@login_required
@permission_required('inventory.add_transaction', raise_exception=True)
def purchase_create(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        formset = TransactionLineFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            transaction = form.save(commit=False)
            transaction.type = 'PURCHASE'
            transaction.user = request.user
            transaction.save()
            lines = formset.save(commit=False)
            for line in lines:
                line.transaction = transaction
                line.save()
                product = line.product
                product.current_stock += line.quantity
                product.save()
            formset.save_m2m()

            # Accounting Integration
            try:
                inv_acc, _ = Account.objects.get_or_create(user=request.user, name="Inventory Asset", type='ASSET', defaults={'code': '1200'})
                ap_acc, _ = Account.objects.get_or_create(user=request.user, name="Accounts Payable", type='LIABILITY', defaults={'code': '2100'})
                je = JournalEntry.objects.create(user=request.user, date=transaction.date, description=f"Purchase #{transaction.id} - {transaction.contact.name}")
                JournalEntryLine.objects.create(journal_entry=je, account=inv_acc, debit=transaction.total_amount)
                JournalEntryLine.objects.create(journal_entry=je, account=ap_acc, credit=transaction.total_amount)
            except Exception: pass

            return redirect('transaction_list')
    else:
        form = TransactionForm(initial={'type': 'PURCHASE'})
        form.fields['type'].widget = forms.HiddenInput()
        form.fields['contact'].queryset = Contact.objects.filter(user=request.user, type='VENDOR')
        formset = TransactionLineFormSet()
    return render(request, 'inventory/transaction_form.html', {'form': form, 'formset': formset, 'title': 'New Purchase'})

@login_required
@permission_required('inventory.add_transaction', raise_exception=True)
def create_transaction(request):
    # This remains as a generic catch-all if needed
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        formset = TransactionLineFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            transaction.save()
            lines = formset.save(commit=False)
            for line in lines:
                line.transaction = transaction
                line.save()
                
                # Simple stock adjustment
                product = line.product
                if transaction.type == 'PURCHASE':
                    product.current_stock += line.quantity
                elif transaction.type == 'SALE':
                    product.current_stock -= line.quantity
                product.save()
                
            formset.save_m2m()
            return redirect('transaction_list')
    else:
        form = TransactionForm()
        formset = TransactionLineFormSet()
    return render(request, 'inventory/transaction_form.html', {'form': form, 'formset': formset})

# Contact Management Views
@login_required
@permission_required('inventory.view_contact', raise_exception=True)
def contact_list(request):
    query = request.GET.get('q', '')
    contact_type = request.GET.get('type', '')
    contacts = Contact.objects.filter(user=request.user).order_by('name')
    
    if query:
        contacts = contacts.filter(name__icontains=query)
    
    if contact_type:
        contacts = contacts.filter(type=contact_type)
        
    return render(request, 'inventory/contact_list.html', {'contacts': contacts, 'query': query})

@login_required
@permission_required('inventory.add_contact', raise_exception=True)
def create_contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            contact = form.save(commit=False)
            contact.user = request.user
            contact.save()
            return redirect('contact_list')
    else:
        form = ContactForm()
    return render(request, 'inventory/contact_form.html', {'form': form})

@login_required
@permission_required('inventory.view_contact', raise_exception=True)
def contact_detail(request, pk):
    contact = get_object_or_404(Contact, pk=pk, user=request.user)
    transactions = Transaction.objects.filter(contact=contact, user=request.user).order_by('-date', '-id')
    total_transaction_amount = transactions.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    return render(request, 'inventory/contact_detail.html', {
        'contact': contact,
        'transactions': transactions,
        'total_amount': total_transaction_amount
    })
@login_required
@permission_required('inventory.view_transaction', raise_exception=True)
def transaction_detail(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    title = "Invoice" if transaction.type == 'SALE' else "Bill"
    return render(request, 'inventory/transaction_detail.html', {
        'transaction': transaction,
        'title': title
    })
