from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction

from imports.models import ExternalOperation, ImportRun, Revision
from ledger.models import (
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
from ledger.services import add_batch, add_sale, recalculate

DEMO = [
    ("BAG", "Рюкзак городской", 2890, 1490),
    ("CUP", "Термокружка 450 мл", 1290, 550),
    ("BOX", "Органайзер для дома", 890, 410),
    ("LAMP", "Настольная лампа", 2190, 1130),
    ("MAT", "Коврик для йоги", 1490, 1070),
    ("CASE", "Чехол для ноутбука", 1790, 805),
]


def populate_history(products, warehouse):
    start = date(2026, 6, 1)
    types = {t.code: t for t in ExpenseType.objects.all()}
    for n, product in enumerate(products):
        price, cost = DEMO[n][2:]
        listings = list(Listing.objects.filter(product=product).order_by("id"))
        sales = [
            Sale(
                listing=listings[(i // 3 + n) % 2],
                warehouse=warehouse,
                day=start + timedelta(days=i),
                qty=1 + (i * 7 + n) % 5,
                unit_price_kop=(price - (i % 4) * 20) * 100,
            )
            for i in range(190)
            if (i + n) % 3 == 0
        ]
        for half, group in enumerate([sales[:32], sales[32:]]):
            Batch.objects.create(
                product=product,
                warehouse=warehouse,
                day=group[0].day,
                qty=sum(s.qty for s in group)
                + (0 if not half else (2 if n == 1 else 40 + n * 8)),
                unit_cost_kop=(cost + half * 25) * 100,
            )
        Sale.objects.bulk_create(sales)
        expenses = []
        for sale in sales:
            revenue = sale.qty * sale.unit_price_kop
            amounts = {
                "commission": revenue * (12 + sale.day.day % 4) // 100,
                "logistics": sale.qty * 9000,
                "advertising": revenue
                * (18 if n == 4 else 5 + sale.day.month % 3)
                // 100,
            }
            expenses.extend(
                Expense(sale=sale, expense_type=types[k], amount_kop=v)
                for k, v in amounts.items()
            )
        Expense.objects.bulk_create(expenses)
        recalculate(product, warehouse)


def populate(ds):
    warehouse, _ = Warehouse.objects.get_or_create(
        dataset=ds, code="main", defaults={"name": "Общий склад"}
    )
    catalog = (
        [("A", "Товар А"), ("B", "Товар Б")]
        if ds.code == "tz"
        else [(sku, name) for sku, name, _, _ in DEMO]
    )
    products = [
        Product.objects.get_or_create(dataset=ds, sku=sku, defaults={"name": name})[0]
        for sku, name in catalog
    ]
    for code in ("Ozon", "WB"):
        market, _ = Marketplace.objects.get_or_create(
            code=code, defaults={"name": code}
        )
        account, _ = Account.objects.get_or_create(
            dataset=ds, marketplace=market, external_code="demo"
        )
        for p in products:
            Listing.objects.get_or_create(
                account=account,
                external_sku=p.sku,
                valid_from=date(2026, 1, 1),
                defaults={"product": p},
            )
    for code, name in [
        ("commission", "Комиссия"),
        ("logistics", "Логистика"),
        ("advertising", "Реклама"),
    ]:
        ExpenseType.objects.get_or_create(code=code, defaults={"name": name})
    if ds.code == "tz":
        for product, day, qty, price in [
            (products[0], 1, 1, 80000),
            (products[0], 3, 3, 100000),
            (products[1], 4, 5, 60000),
        ]:
            add_batch(ds.id, product.id, date(2026, 12, day), qty, price)
        for product, day, market, qty, price, com, log, adv in [
            (products[0], 5, "Ozon", 2, 150000, 30000, 10000, 15000),
            (products[0], 6, "WB", 1, 150000, 15000, 5000, 10000),
            (products[1], 7, "Ozon", 2, 120000, 24000, 12000, 8000),
        ]:
            add_sale(
                ds.id,
                product.id,
                date(2026, 12, day),
                qty,
                market,
                price,
                com,
                log,
                adv,
            )
    else:
        populate_history(products, warehouse)


@transaction.atomic
def reset_dataset(dataset_id):
    ds = Dataset.objects.select_for_update().get(pk=dataset_id)
    old_version = ds.version
    ops = ExternalOperation.objects.filter(account__dataset=ds)
    ops.update(current_revision=None)
    Revision.objects.filter(operation__in=ops).delete()
    ops.delete()
    ImportRun.objects.filter(account__dataset=ds).delete()
    Allocation.objects.filter(sale__listing__account__dataset=ds).delete()
    Sale.objects.filter(listing__account__dataset=ds).delete()
    Batch.objects.filter(product__dataset=ds).delete()
    Listing.objects.filter(account__dataset=ds).delete()
    populate(ds)
    ds.version = old_version + 1
    ds.save(update_fields=["version"])
    return ds.version


class Command(BaseCommand):
    def handle(self, *args, **options):
        for code, name in [
            ("tz", "ТЗ · декабрь 2026"),
            ("demo", "Демо · шесть месяцев"),
        ]:
            with transaction.atomic():
                ds, created = Dataset.objects.get_or_create(
                    code=code, defaults={"name": name}
                )
                if created:
                    populate(ds)
