from django.db import transaction
from django.db.models import Q

from .fifo import allocate
from .models import (
    Allocation,
    Batch,
    Dataset,
    Expense,
    ExpenseType,
    Listing,
    Product,
    Sale,
    Warehouse,
)


def recalculate(product, warehouse):
    batches = list(Batch.objects.filter(product=product, warehouse=warehouse))
    sales = list(Sale.objects.filter(listing__product=product, warehouse=warehouse))
    rows = allocate(batches, sales)
    Allocation.objects.filter(sale__in=sales).delete()
    Allocation.objects.bulk_create(
        [
            Allocation(sale_id=s, batch_id=b, qty=q, unit_cost_kop=c)
            for s, b, q, c in rows
        ]
    )


def _context(dataset, product):
    ds = Dataset.objects.select_for_update().get(pk=dataset)
    p = Product.objects.select_for_update().get(pk=product, dataset=ds)
    warehouse = Warehouse.objects.get(dataset=ds, code="main")
    return ds, p, warehouse


@transaction.atomic
def add_batch(dataset, product, day, qty, unit_cost_kop):
    if type(qty) is not int or qty <= 0 or unit_cost_kop < 0:
        raise ValueError("Некорректное количество или цена")
    ds, p, warehouse = _context(dataset, product)
    batch = Batch.objects.create(
        product=p, warehouse=warehouse, day=day, qty=qty, unit_cost_kop=unit_cost_kop
    )
    recalculate(p, warehouse)
    ds.version += 1
    ds.save(update_fields=["version"])
    return batch, ds.version


@transaction.atomic
def add_sale(
    dataset,
    product,
    day,
    qty,
    marketplace,
    unit_price_kop,
    commission_kop=0,
    logistics_kop=0,
    advertising_kop=0,
    preview=False,
):
    if (
        type(qty) is not int
        or qty <= 0
        or min(unit_price_kop, commission_kop, logistics_kop, advertising_kop) < 0
    ):
        raise ValueError("Некорректное количество или цена")
    ds, p, warehouse = _context(dataset, product)
    listing = (
        Listing.objects.filter(
            product=p,
            account__dataset=ds,
            account__marketplace__code=marketplace,
            valid_from__lte=day,
        )
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gt=day))
        .get()
    )
    sale = Sale.objects.create(
        listing=listing,
        warehouse=warehouse,
        day=day,
        qty=qty,
        unit_price_kop=unit_price_kop,
    )
    for code, amount in [
        ("commission", commission_kop),
        ("logistics", logistics_kop),
        ("advertising", advertising_kop),
    ]:
        Expense.objects.create(
            sale=sale,
            expense_type=ExpenseType.objects.get(code=code),
            amount_kop=amount,
        )
    recalculate(p, warehouse)
    cogs = sum(a.qty * a.unit_cost_kop for a in Allocation.objects.filter(sale=sale))
    stock = sum(
        Batch.objects.filter(product=p, warehouse=warehouse).values_list(
            "qty", flat=True
        )
    ) - sum(
        Sale.objects.filter(listing__product=p, warehouse=warehouse).values_list(
            "qty", flat=True
        )
    )
    result = {
        "id": sale.id,
        "version": ds.version + (0 if preview else 1),
        "cogs": cogs,
        "profit": qty * unit_price_kop
        - cogs
        - commission_kop
        - logistics_kop
        - advertising_kop,
        "stock_qty": stock,
    }
    if preview:
        transaction.set_rollback(True)
    else:
        ds.version += 1
        ds.save(update_fields=["version"])
    return result
