from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Value


class Dataset(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    version = models.PositiveBigIntegerField(default=0)

    class Meta:
        db_table = "dataset"

    def __str__(self):
        return self.name


class Product(models.Model):
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)
    sku = models.CharField(max_length=100)
    name = models.CharField(max_length=200)

    class Meta:
        db_table = "product"
        constraints = [
            models.UniqueConstraint(
                fields=["dataset", "sku"], name="product_dataset_sku"
            )
        ]

    def __str__(self):
        return self.name


class Warehouse(models.Model):
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=200)

    class Meta:
        db_table = "warehouse"
        constraints = [
            models.UniqueConstraint(
                fields=["dataset", "code"], name="warehouse_dataset_code"
            )
        ]


class Marketplace(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)

    class Meta:
        db_table = "marketplace"


class Account(models.Model):
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)
    marketplace = models.ForeignKey(Marketplace, on_delete=models.PROTECT)
    external_code = models.CharField(max_length=100)

    class Meta:
        db_table = "account"
        constraints = [
            models.UniqueConstraint(
                fields=["dataset", "marketplace", "external_code"],
                name="account_unique",
            )
        ]


class DateRange(Func):
    function = "DATERANGE"
    output_field = DateRangeField()


class Listing(models.Model):
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    external_sku = models.CharField(max_length=100)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "listing"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valid_to__isnull=True)
                | models.Q(valid_to__gt=F("valid_from")),
                name="listing_valid_interval",
            ),
            ExclusionConstraint(
                name="listing_no_overlap",
                expressions=[
                    ("account", RangeOperators.EQUAL),
                    ("external_sku", RangeOperators.EQUAL),
                    (
                        DateRange(F("valid_from"), F("valid_to"), Value("[)")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
            ),
        ]


class Batch(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    day = models.DateField()
    qty = models.PositiveIntegerField()
    unit_cost_kop = models.PositiveBigIntegerField()

    class Meta:
        db_table = "batch"


class Sale(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    day = models.DateField()
    qty = models.PositiveIntegerField()
    unit_price_kop = models.PositiveBigIntegerField()

    class Meta:
        db_table = "sale"


class Allocation(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    qty = models.PositiveIntegerField()
    unit_cost_kop = models.PositiveBigIntegerField()

    class Meta:
        db_table = "allocation"
        constraints = [
            models.UniqueConstraint(fields=["sale", "batch"], name="allocation_unique")
        ]


class ExpenseType(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)

    class Meta:
        db_table = "expense_type"


class Expense(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE)
    expense_type = models.ForeignKey(ExpenseType, on_delete=models.PROTECT)
    amount_kop = models.PositiveBigIntegerField()

    class Meta:
        db_table = "expense"
