from django.db import models
from django.conf import settings
from inventory.models import Contact

class Account(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, default=1)
    ACCOUNT_TYPES = [
        ('ASSET', 'Asset'),
        ('LIABILITY', 'Liability'),
        ('EQUITY', 'Equity'),
        ('REVENUE', 'Revenue'),
        ('EXPENSE', 'Expense')
    ]
    type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=100)
    current_balance = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)

    class Meta:
        unique_together = ('user', 'code')

    def __str__(self):
        return f"{self.code} - {self.name}"

class JournalEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, default=1)
    date = models.DateField()
    description = models.CharField(max_length=255)
    reference = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"JE-{self.id} on {self.date}"

class JournalEntryLine(models.Model):
    journal_entry = models.ForeignKey(JournalEntry, related_name='lines', on_delete=models.CASCADE)
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    debit = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)
    credit = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)

    def __str__(self):
        return f"{self.account.name} - DB: {self.debit} CR: {self.credit}"

class Expense(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, default=1)
    EXPENSE_TYPES = [
        ('OPERATIONAL', 'Operational (P&L)'),
        ('ASSET', 'Asset / Capitalized'),
    ]
    title = models.CharField(max_length=200)
    type = models.CharField(max_length=20, choices=EXPENSE_TYPES, default='OPERATIONAL')
    category = models.CharField(max_length=100) # e.g., Rent, Utilities, Salaries
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    date = models.DateField()
    description = models.TextField(blank=True)
    is_recurring = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.amount}"

class Payment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, default=1)
    PAYMENT_TYPES = [('INWARD', 'Inbound (Recv. from Customer)'), ('OUTWARD', 'Outbound (Paid to Supplier)')]
    METHODS = [('CASH', 'Cash'), ('BANK', 'Bank Transfer')]
    
    date = models.DateField()
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    type = models.CharField(max_length=15, choices=PAYMENT_TYPES)
    method = models.CharField(max_length=10, choices=METHODS, default='BANK')
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_type_display()} - {self.amount} ({self.contact.name})"
