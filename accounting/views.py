from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from .models import Account, JournalEntry, JournalEntryLine, Expense, Payment
from inventory.models import Product, Transaction
from .forms import JournalEntryForm, JournalEntryLineFormSet, AccountForm, ExpenseForm, PaymentForm
from django.http import HttpResponse
from django.db.models import Sum
from django.utils import timezone
import csv
import json
from datetime import timedelta

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def dashboard(request):
    if request.user.is_superuser:
        return redirect('admin_dashboard')
    
    # Ensure default accounts exist for new users
    try:
        from accounts.views import ensure_default_accounts
        ensure_default_accounts(request.user)
    except ImportError:
        pass
        
    user_accounts = Account.objects.filter(user=request.user)
    total_assets = user_accounts.filter(type='ASSET').aggregate(Sum('current_balance'))['current_balance__sum'] or 0
    total_liabilities = user_accounts.filter(type='LIABILITY').aggregate(Sum('current_balance'))['current_balance__sum'] or 0
    total_stock = Product.objects.filter(user=request.user).aggregate(Sum('current_stock'))['current_stock__sum'] or 0
    net_position = float(total_assets) - float(total_liabilities)
    
    # Data for Charts
    today = timezone.now().date()
    months = []
    revenue_data = []
    expense_data = []
    
    for i in range(5, -1, -1):
        first_day_of_month = (today.replace(day=1) - timedelta(days=i*30)).replace(day=1)
        next_month = (first_day_of_month + timedelta(days=32)).replace(day=1)
        
        months.append(first_day_of_month.strftime('%b'))
        
        # Calculate revenue for this month via journal entries
        rev_lines = JournalEntryLine.objects.filter(
            journal_entry__user=request.user,
            account__type='REVENUE',
            journal_entry__date__gte=first_day_of_month,
            journal_entry__date__lt=next_month
        ).aggregate(credit=Sum('credit'), debit=Sum('debit'))
        
        rev_amount = (rev_lines['credit'] or 0) - (rev_lines['debit'] or 0)
        revenue_data.append(float(rev_amount))
        
        # Calculate expenses for this month via journal entries
        exp_lines = JournalEntryLine.objects.filter(
            journal_entry__user=request.user,
            account__type='EXPENSE',
            journal_entry__date__gte=first_day_of_month,
            journal_entry__date__lt=next_month
        ).aggregate(debit=Sum('debit'), credit=Sum('credit'))
        
        exp_amount = (exp_lines['debit'] or 0) - (exp_lines['credit'] or 0)
        expense_data.append(float(exp_amount))

    # Calculate P&L for Dashboard
    total_rev = user_accounts.filter(type='REVENUE').aggregate(Sum('current_balance'))['current_balance__sum'] or 0
    operational_expenses = Expense.objects.filter(user=request.user, type='OPERATIONAL').aggregate(Sum('amount'))['amount__sum'] or 0
    total_net_income = float(total_rev) - float(operational_expenses)
    
    # Sales vs Purchases Graph Data
    sales_data = []
    purchases_data = []
    for i in range(5, -1, -1):
        first_day = (today.replace(day=1) - timedelta(days=i*30)).replace(day=1)
        next_m = (first_day + timedelta(days=32)).replace(day=1)
        
        s_val = Transaction.objects.filter(user=request.user, type='SALE', date__gte=first_day, date__lt=next_m).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        p_val = Transaction.objects.filter(user=request.user, type='PURCHASE', date__gte=first_day, date__lt=next_m).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        sales_data.append(float(s_val))
        purchases_data.append(float(p_val))

    # Expense Category Breakdown
    category_summary = Expense.objects.filter(user=request.user).values('category').annotate(total=Sum('amount')).order_by('-total')[:5]
    expense_category_labels = [c['category'] for c in category_summary]
    expense_category_data = [float(c['total']) for c in category_summary]

    context = {
        'total_assets': total_assets,
        'total_liabilities': total_liabilities,
        'total_stock': total_stock,
        'net_position': net_position,
        'net_income': total_net_income,
        'chart_months': json.dumps(months),
        'chart_revenue': json.dumps(revenue_data),
        'chart_expenses': json.dumps(expense_data),
        'chart_sales': json.dumps(sales_data),
        'chart_purchases': json.dumps(purchases_data),
        'expense_category_labels': json.dumps(expense_category_labels),
        'expense_category_data': json.dumps(expense_category_data),
        'asset_distribution_labels': json.dumps(['Assets', 'Liabilities', 'Equity']),
        'asset_distribution_data': json.dumps([float(total_assets), float(total_liabilities), float(net_position)]),
    }
    return render(request, 'dashboard.html', context)

@login_required
@permission_required('accounting.add_journalentry', raise_exception=True)
def create_journal_entry(request):
    if request.method == 'POST':
        form = JournalEntryForm(request.POST)
        formset = JournalEntryLineFormSet(request.POST)

        if form.is_valid() and formset.is_valid():
            total_debits = sum([f.cleaned_data.get('debit', 0) for f in formset if not f.cleaned_data.get('DELETE', False)])
            total_credits = sum([f.cleaned_data.get('credit', 0) for f in formset if not f.cleaned_data.get('DELETE', False)])

            if total_debits == total_credits and total_debits > 0:
                journal_entry = form.save()
                lines = formset.save(commit=False)
                for line in lines:
                    line.journal_entry = journal_entry
                    line.save()
                    
                    account = line.account
                    if account.type in ['ASSET', 'EXPENSE']:
                        account.current_balance += line.debit - line.credit
                    else:
                        account.current_balance += line.credit - line.debit
                    account.save()
                    
                formset.save_m2m()
                return redirect('dashboard')
            else:
                form.add_error(None, f"Total debits (${total_debits}) must equal total credits (${total_credits}).")
    else:
        form = JournalEntryForm()
        formset = JournalEntryLineFormSet()
        # Filter accounts in formset
        for subform in formset:
            subform.fields['account'].queryset = Account.objects.filter(user=request.user)

    return render(request, 'accounting/journal_entry_form.html', {
        'form': form,
        'formset': formset
    })

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def trial_balance(request):
    accounts = Account.objects.filter(user=request.user).order_by('code')
    total_debits = sum(a.current_balance for a in accounts if a.type in ['ASSET', 'EXPENSE'])
    total_credits = sum(a.current_balance for a in accounts if a.type in ['LIABILITY', 'EQUITY', 'REVENUE'])
    
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="trial_balance.csv"'
        writer = csv.writer(response)
        writer.writerow(['Account Code', 'Account Name', 'Debit', 'Credit'])
        for a in accounts:
            debit = a.current_balance if a.type in ['ASSET', 'EXPENSE'] else 0
            credit = a.current_balance if a.type in ['LIABILITY', 'EQUITY', 'REVENUE'] else 0
            writer.writerow([a.code, a.name, debit, credit])
        writer.writerow(['TOTAL', '', total_debits, total_credits])
        return response

    return render(request, 'accounting/reports.html', {
        'title': 'Trial Balance',
        'export_url': '?export=csv',
        'accounts': accounts,
        'total_debits': total_debits,
        'total_credits': total_credits,
        'report_type': 'trial_balance'
    })

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def income_statement(request):
    revenues = Account.objects.filter(user=request.user, type='REVENUE')
    expense_accounts = Account.objects.filter(user=request.user, type='EXPENSE')
    
    total_rev = float(sum(a.current_balance for a in revenues))
    total_exp = float(sum(a.current_balance for a in expense_accounts))
    
    net_income = total_rev - total_exp
    
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="income_statement.csv"'
        writer = csv.writer(response)
        writer.writerow(['Category', 'Account', 'Amount'])
        writer.writerow(['REVENUES', '', ''])
        for a in revenues:
            writer.writerow(['', a.name, a.current_balance])
        writer.writerow(['Total Revenue', '', total_rev])
        writer.writerow(['EXPENSES', '', ''])
        for a in expense_accounts:
            writer.writerow(['', a.name, a.current_balance])
        writer.writerow(['Operational Expenses (Misc)', '', operational_expenses_sum])
        writer.writerow(['Total Expenses', '', total_exp])
        writer.writerow(['NET INCOME', '', net_income])
        return response

    return render(request, 'accounting/reports.html', {
        'title': 'Income Statement',
        'export_url': '?export=csv',
        'revenues': revenues,
        'expenses': expense_accounts,
        'total_rev': total_rev,
        'total_exp': total_exp,
        'net_income': net_income,
        'report_type': 'income_statement'
    })

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def balance_sheet(request):
    assets = Account.objects.filter(user=request.user, type='ASSET')
    liabilities = Account.objects.filter(user=request.user, type='LIABILITY')
    equity = Account.objects.filter(user=request.user, type='EQUITY')
    
    total_assets = sum(a.current_balance for a in assets)
    total_liabilities = sum(a.current_balance for a in liabilities)
    total_equity = sum(a.current_balance for a in equity)
    
    total_rev = sum(a.current_balance for a in Account.objects.filter(user=request.user, type='REVENUE'))
    total_exp = sum(a.current_balance for a in Account.objects.filter(user=request.user, type='EXPENSE'))
    net_income = total_rev - total_exp
    
    total_liabilities_and_equity = total_liabilities + total_equity + net_income

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="balance_sheet.csv"'
        writer = csv.writer(response)
        writer.writerow(['Category', 'Account', 'Amount'])
        writer.writerow(['ASSETS', '', ''])
        for a in assets:
            writer.writerow(['', a.name, a.current_balance])
        writer.writerow(['Total Assets', '', total_assets])
        
        writer.writerow(['LIABILITIES', '', ''])
        for a in liabilities:
            writer.writerow(['', a.name, a.current_balance])
        writer.writerow(['Total Liabilities', '', total_liabilities])
        
        writer.writerow(['EQUITY', '', ''])
        for a in equity:
            writer.writerow(['', a.name, a.current_balance])
        writer.writerow(['Retained Earnings (Net Income)', '', net_income])
        writer.writerow(['Total Equity & Liabilities', '', total_liabilities_and_equity])
        return response

    return render(request, 'accounting/reports.html', {
        'title': 'Balance Sheet',
        'export_url': '?export=csv',
        'assets': assets,
        'liabilities': liabilities,
        'equity': equity,
        'net_income': net_income,
        'total_assets': total_assets,
        'total_liabilities': total_liabilities,
        'total_equity': total_equity,
        'total_liabilities_and_equity': total_liabilities_and_equity,
        'report_type': 'balance_sheet'
    })

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def general_ledger(request):
    account_id = request.GET.get('account')
    accounts = Account.objects.filter(user=request.user).order_by('code')
    lines = []
    selected_account = None
    if account_id:
        selected_account = get_object_or_404(Account, pk=account_id)
        lines = JournalEntryLine.objects.filter(account=selected_account).order_by('journal_entry__date', 'journal_entry__created_at')
    
    return render(request, 'accounting/general_ledger.html', {
        'accounts': accounts,
        'selected_account': selected_account,
        'lines': lines
    })

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def equity_statement(request):
    equity_accounts = Account.objects.filter(user=request.user, type='EQUITY')
    total_equity_initial = float(sum(a.current_balance for a in equity_accounts))
    
    # Net Income calculation identical to Income Statement
    total_rev = float(sum(a.current_balance for a in Account.objects.filter(user=request.user, type='REVENUE')))
    operational_expenses = float(Expense.objects.filter(user=request.user, type='OPERATIONAL').aggregate(Sum('amount'))['amount__sum'] or 0)
    acc_expenses = float(sum(a.current_balance for a in Account.objects.filter(user=request.user, type='EXPENSE')))
    net_income = total_rev - (operational_expenses + acc_expenses)
    
    total_equity_final = total_equity_initial + net_income
    
    return render(request, 'accounting/reports.html', {
        'title': "Statement of Owner's Equity",
        'equity_accounts': equity_accounts,
        'total_equity_initial': total_equity_initial,
        'net_income': net_income,
        'total_equity_final': total_equity_final,
        'report_type': 'equity_statement'
    })

@login_required
@permission_required('accounting.add_account', raise_exception=True)
def create_account(request):
    if request.method == 'POST':
        form = AccountForm(request.POST)
        if form.is_valid():
            account = form.save(commit=False)
            account.user = request.user
            account.save()
            return redirect('account_list')
    else:
        form = AccountForm()
    return render(request, 'accounting/account_form.html', {'form': form})

@login_required
@permission_required('accounting.view_account', raise_exception=True)
def account_list(request):
    accounts = Account.objects.filter(user=request.user).order_by('code')
    return render(request, 'accounting/account_list.html', {'accounts': accounts})

@login_required
@permission_required('accounting.view_journalentry', raise_exception=True)
def journal_entry_list(request):
    entries = JournalEntry.objects.filter(user=request.user).order_by('-date', '-created_at')
    return render(request, 'accounting/journal_entry_list.html', {'entries': entries})

# Expense Views
@login_required
@permission_required('accounting.view_expense', raise_exception=True)
def expense_list(request):
    expenses = Expense.objects.filter(user=request.user).order_by('-date', '-created_at')
    
    # Calculate monthly total
    today = timezone.now()
    this_month_expenses = expenses.filter(date__month=today.month, date__year=today.year)
    total_expenses_month = sum(e.amount for e in this_month_expenses)
    
    return render(request, 'accounting/expense_list.html', {
        'expenses': expenses,
        'total_expenses_month': total_expenses_month
    })

@login_required
@permission_required('accounting.add_expense', raise_exception=True)
def create_expense(request):
    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                expense = form.save(commit=False)
                expense.user = request.user
                expense.save()
                
                # --- Accounting Integration ---
                # 1. Determine the Debit Account based on type
                if expense.type == 'OPERATIONAL':
                    # Operational: Dr Expense (P&L)
                    acc_type = 'EXPENSE'
                    acc_name = f"Expense: {expense.category}"
                    acc_code = "5000" # Base code for expenses
                else:
                    # Asset: Dr Fixed Asset (Balance Sheet)
                    acc_type = 'ASSET'
                    acc_name = f"Asset: {expense.category}"
                    acc_code = "1500" # Base code for non-current assets
                
                target_acc, _ = Account.objects.get_or_create(
                    user=request.user,
                    name=acc_name,
                    type=acc_type,
                    defaults={'code': acc_code}
                )
                
                # 2. Credit account: Cash/Bank
                cash_acc, _ = Account.objects.get_or_create(
                    user=request.user,
                    name="Cash/Bank",
                    type='ASSET',
                    defaults={'code': '1000'}
                )
                
                # Create Journal Entry
                je = JournalEntry.objects.create(
                    user=request.user,
                    date=expense.date,
                    description=f"Expense Payment: {expense.title}",
                    reference=f"EXP-{expense.id}"
                )
                
                # Debit the Expense/Asset Account
                JournalEntryLine.objects.create(
                    journal_entry=je,
                    account=target_acc,
                    debit=expense.amount,
                    credit=0
                )
                
                # Credit Cash/Bank
                JournalEntryLine.objects.create(
                    journal_entry=je,
                    account=cash_acc,
                    debit=0,
                    credit=expense.amount
                )
                
                # Update account balances
                target_acc.current_balance += expense.amount
                target_acc.save()
                cash_acc.current_balance -= expense.amount
                cash_acc.save()

            messages.success(request, f"Expense '{expense.title}' recorded successfully.")
            return redirect('expense_list')
    else:
        form = ExpenseForm()
    return render(request, 'accounting/expense_form.html', {'form': form})

@login_required
@permission_required('accounting.view_payment', raise_exception=True)
def payment_list(request):
    payments = Payment.objects.filter(user=request.user).order_by('-date', '-created_at')
    return render(request, 'accounting/payment_list.html', {'payments': payments})

@login_required
@permission_required('accounting.add_payment', raise_exception=True)
def record_payment(request):
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.user = request.user
            payment.save()
            
            # --- Accounting Integration ---
            try:
                cash_acc, _ = Account.objects.get_or_create(
                    user=request.user,
                    name="Cash/Bank", type='ASSET',
                    defaults={'code': '1000', 'description': 'Primary cash account'}
                )
                
                if payment.type == 'INWARD':
                    # Inward: Dr Cash (Asset), Cr Accounts Receivable (Asset)
                    ar_acc, _ = Account.objects.get_or_create(
                        user=request.user,
                        name="Accounts Receivable", type='ASSET',
                        defaults={'code': '1100', 'description': 'Amount owed by customers'}
                    )
                    je = JournalEntry.objects.create(
                        user=request.user,
                        date=payment.date,
                        description=f"Payment Received from {payment.contact.name}"
                    )
                    JournalEntryLine.objects.create(journal_entry=je, account=cash_acc, debit=payment.amount)
                    JournalEntryLine.objects.create(journal_entry=je, account=ar_acc, credit=payment.amount)
                    
                else:
                    # Outward: Dr Accounts Payable (Liability), Cr Cash (Asset)
                    ap_acc, _ = Account.objects.get_or_create(
                        user=request.user,
                        name="Accounts Payable", type='LIABILITY',
                        defaults={'code': '2100', 'description': 'Amount owed to suppliers'}
                    )
                    je = JournalEntry.objects.create(
                        user=request.user,
                        date=payment.date,
                        description=f"Payment to {payment.contact.name}"
                    )
                    JournalEntryLine.objects.create(journal_entry=je, account=ap_acc, debit=payment.amount)
                    JournalEntryLine.objects.create(journal_entry=je, account=cash_acc, credit=payment.amount)
            except Exception:
                pass

            return redirect('payment_list')
    else:
        form = PaymentForm()
        form.fields['contact'].queryset = Contact.objects.filter(user=request.user)
    return render(request, 'accounting/payment_form.html', {'form': form})

from django.contrib.auth.decorators import user_passes_test

@login_required
@user_passes_test(lambda u: u.is_superuser)
def backup_database(request):
    
    import os
    from django.conf import settings
    db_path = settings.DATABASES['default']['NAME']
    
    if os.path.exists(db_path):
        with open(db_path, 'rb') as f:
            response = HttpResponse(f.read(), content_type='application/x-sqlite3')
            response['Content-Disposition'] = f'attachment; filename="backup_{timezone.now().strftime("%Y%m%d_%H%M%S")}.sqlite3"'
            return response
    return HttpResponse("Database file not found.", status=404)
