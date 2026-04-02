from django.core.management.base import BaseCommand
from accounting.models import Account, JournalEntry, JournalEntryLine
from inventory.models import Product, Contact, Category
from django.utils import timezone
from datetime import timedelta
import random

class Command(BaseCommand):
    help = 'Seeds the Lucrum ERP system with standard accounts and sample data'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding data...")

        # 1. Clear Existing Data (Optional - usually keep for safety in dev)
        # Account.objects.all().delete()
        # Product.objects.all().delete()

        # 2. Create Chart of Accounts
        accounts_to_create = [
            # ASSETS
            {'code': '1001', 'name': 'Cash and Bank', 'type': 'ASSET', 'balance': 50000.00},
            {'code': '1002', 'name': 'Accounts Receivable', 'type': 'ASSET', 'balance': 12000.00},
            {'code': '1003', 'name': 'Inventory Assets', 'type': 'ASSET', 'balance': 35000.00},
            {'code': '1004', 'name': 'Prepaid Rent', 'type': 'ASSET', 'balance': 2400.00},
            
            # LIABILITIES
            {'code': '2001', 'name': 'Accounts Payable', 'type': 'LIABILITY', 'balance': 8500.00},
            {'code': '2002', 'name': 'Short Term Loan', 'type': 'LIABILITY', 'balance': 15000.00},
            
            # EQUITY
            {'code': '3001', 'name': 'Owner Capital', 'type': 'EQUITY', 'balance': 70000.00},
            {'code': '3002', 'name': 'Retained Earnings', 'type': 'EQUITY', 'balance': 5900.00},
            
            # REVENUE
            {'code': '4001', 'name': 'Product Sales', 'type': 'REVENUE', 'balance': 0.00},
            {'code': '4002', 'name': 'Service Revenue', 'type': 'REVENUE', 'balance': 0.00},
            
            # EXPENSES
            {'code': '5001', 'name': 'Cost of Goods Sold', 'type': 'EXPENSE', 'balance': 0.00},
            {'code': '5002', 'name': 'Office Supplies', 'type': 'EXPENSE', 'balance': 0.00},
            {'code': '5003', 'name': 'Utilities & Rent', 'type': 'EXPENSE', 'balance': 0.00},
            {'code': '5004', 'name': 'Marketing & Ads', 'type': 'EXPENSE', 'balance': 0.00},
        ]

        created_accounts = {}
        for acc_data in accounts_to_create:
            acc, created = Account.objects.get_or_create(
                code=acc_data['code'],
                defaults={'name': acc_data['name'], 'type': acc_data['type'], 'current_balance': acc_data['balance']}
            )
            created_accounts[acc.code] = acc
            if created:
                self.stdout.write(f"Created account: {acc.name}")

        # 3. Create Inventory Categories & Products
        categories = ['Textiles', 'Chemicals', 'Raw Materials', 'Finished Goods']
        cat_objs = []
        for name in categories:
            cat, _ = Category.objects.get_or_create(name=name)
            cat_objs.append(cat)

        products_data = [
            {'sku': 'TX-001', 'name': 'Cotton Fabric (Roll)', 'cost': 45.00, 'sell': 80.00, 'stock': 120},
            {'sku': 'CH-005', 'name': 'Industrial Dye (Blue)', 'cost': 12.50, 'sell': 25.00, 'stock': 450},
            {'sku': 'RM-099', 'name': 'Polyester Thread', 'cost': 5.00, 'sell': 12.00, 'stock': 1000},
            {'sku': 'FG-500', 'name': 'Designer Suit Case', 'cost': 200.00, 'sell': 450.00, 'stock': 15},
        ]

        for p_data in products_data:
            Product.objects.get_or_create(
                sku=p_data['sku'],
                defaults={
                    'name': p_data['name'],
                    'category': random.choice(cat_objs),
                    'cost_price': p_data['cost'],
                    'selling_price': p_data['sell'],
                    'current_stock': p_data['stock']
                }
            )

        # 4. Create Sample Contacts
        contacts = [
            {'name': 'Global Textiles Inc.', 'type': 'VENDOR', 'email': 'sales@globaltextiles.com'},
            {'name': 'Alex Johnson', 'type': 'CUSTOMER', 'email': 'alex.j@gmail.com'},
            {'name': 'Manufacturing Hub Ltd.', 'type': 'VENDOR', 'email': 'orders@mfg-hub.io'},
            {'name': 'Sarah Parker', 'type': 'CUSTOMER', 'email': 'sarah.p@outlook.com'},
        ]

        for c_data in contacts:
            Contact.objects.get_or_create(
                name=c_data['name'],
                defaults={'type': c_data['type'], 'email': c_data['email']}
            )

        # 5. Create Historical Journal Entries (for charts)
        today = timezone.now().date()
        for i in range(12, -1, -1):
            date = today - timedelta(days=i*15)
            # Create a sale entry
            je = JournalEntry.objects.create(
                date=date,
                description=f"Automated Sync: Period Review {i}",
                reference=f"AUTOREV-{i}"
            )
            rev_amt = random.randint(3000, 8000)
            exp_amt = random.randint(1500, 4000)
            
            # Sale: Debit Cash, Credit Revenue
            JournalEntryLine.objects.create(journal_entry=je, account=created_accounts['1001'], debit=rev_amt, credit=0)
            JournalEntryLine.objects.create(journal_entry=je, account=created_accounts['4001'], debit=0, credit=rev_amt)
            
            # Expense: Debit Expense, Credit Cash
            JournalEntryLine.objects.create(journal_entry=je, account=created_accounts['5003'], debit=exp_amt, credit=0)
            JournalEntryLine.objects.create(journal_entry=je, account=created_accounts['1001'], debit=0, credit=exp_amt)

        self.stdout.write(self.style.SUCCESS("Successfully seeded Lucrum ERP data!"))
