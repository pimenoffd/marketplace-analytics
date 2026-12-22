from django.contrib import admin

from .models import (
    Account,
    Allocation,
    Batch,
    Dataset,
    Expense,
    ExpenseType,
    Listing,
    Marketplace,
    Product,
    Sale,
    Warehouse,
)


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(
    [
        Dataset,
        Product,
        Warehouse,
        Marketplace,
        Account,
        Listing,
        ExpenseType,
        Batch,
        Sale,
        Allocation,
        Expense,
    ],
    ReadOnlyAdmin,
)
