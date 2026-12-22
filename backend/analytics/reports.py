from calendar import monthrange
from datetime import timedelta

from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from ledger.models import Batch, Dataset, Product, Sale


def previous_period(start, end):
    if (
        start.day == 1
        and end.year == start.year
        and end.month == start.month
        and end.day == monthrange(end.year, end.month)[1]
    ):
        previous_end = start - timedelta(days=1)
        return previous_end.replace(day=1), previous_end
    previous_end = start - timedelta(days=1)
    return previous_end - (end - start), previous_end


def empty_metrics():
    return {
        "revenue": 0,
        "cogs": 0,
        "expenses": 0,
        "profit": 0,
        "qty": 0,
        "margin_pct": None,
        "commission": 0,
        "logistics": 0,
        "advertising": 0,
    }


def finish(metrics):
    metrics["margin_pct"] = (
        100 * metrics["profit"] / metrics["revenue"] if metrics["revenue"] else None
    )
    return metrics


def add(target, source):
    for key in (
        "revenue",
        "cogs",
        "expenses",
        "profit",
        "qty",
        "commission",
        "logistics",
        "advertising",
    ):
        target[key] += source[key]
    return finish(target)


def report(
    dataset: int, start, end, product: int | None = None, marketplace: str | None = None
):
    nested = connection.in_atomic_block
    with transaction.atomic():
        if not nested and connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return _report(dataset, start, end, product, marketplace)


def _report(dataset, start, end, product, marketplace):
    if start > end:
        raise HttpError(400, "Начало периода позже его окончания")
    if start.year < 1900 or end.year > 2200:
        raise HttpError(400, "Укажите даты в диапазоне 1900–2200")
    ds = get_object_or_404(Dataset, pk=dataset)
    products = list(
        Product.objects.filter(dataset_id=dataset).values("id", "name", "sku")
    )
    prev_start, prev_end = previous_period(start, end)
    sales_qs = (
        Sale.objects.filter(
            listing__account__dataset_id=dataset,
            day__gte=min(prev_start, start, end - timedelta(days=27)),
            day__lte=end,
        )
        .select_related("listing__product", "listing__account__marketplace")
        .prefetch_related("allocation_set__batch", "expense_set__expense_type")
        .order_by("day", "id")
    )
    if product is not None:
        sales_qs = sales_qs.filter(listing__product_id=product)
    sales = []
    history = []
    velocity = {}
    for sale in sales_qs:
        if sale.day >= end - timedelta(days=27):
            pid = sale.listing.product_id
            velocity[pid] = velocity.get(pid, 0) + sale.qty
        market = sale.listing.account.marketplace.code
        if marketplace and market.lower() != marketplace.lower():
            continue
        m = empty_metrics()
        m["qty"] = sale.qty
        m["revenue"] = sale.qty * sale.unit_price_kop
        allocations = [
            {
                "batch_id": a.batch_id,
                "day": a.batch.day.isoformat(),
                "qty": a.qty,
                "unit_cost_kop": a.unit_cost_kop,
            }
            for a in sale.allocation_set.all()
        ]
        m["cogs"] = sum(a["qty"] * a["unit_cost_kop"] for a in allocations)
        for expense in sale.expense_set.all():
            m["expenses"] += expense.amount_kop
            key = expense.expense_type.code.lower()
            if key in ("commission", "logistics", "advertising"):
                m[key] += expense.amount_kop
        m["profit"] = m["revenue"] - m["cogs"] - m["expenses"]
        finish(m)
        row = dict(
            id=sale.id,
            unit_price_kop=sale.unit_price_kop,
            day=sale.day.isoformat(),
            product=sale.listing.product_id,
            name=sale.listing.product.name,
            marketplace=market,
            allocations=allocations,
            **m,
        )
        history.append((sale.day, row))
        if start <= sale.day <= end:
            sales.append(row)
    totals, previous = empty_metrics(), empty_metrics()
    daily, by_product, by_marketplace = {}, {}, {}
    for day, row in history:
        if prev_start <= day <= prev_end:
            add(previous, row)
        if start <= day <= end:
            add(totals, row)
            add(
                daily.setdefault(row["day"], dict(day=row["day"], **empty_metrics())),
                row,
            )
            add(
                by_product.setdefault(
                    row["product"],
                    dict(product=row["product"], name=row["name"], **empty_metrics()),
                ),
                row,
            )
            add(
                by_marketplace.setdefault(
                    row["marketplace"],
                    dict(marketplace=row["marketplace"], **empty_metrics()),
                ),
                row,
            )
    batch_qs = (
        Batch.objects.filter(product__dataset_id=dataset, day__lte=end)
        .select_related("product")
        .prefetch_related("allocation_set__sale")
        .order_by("day", "id")
    )
    if product is not None:
        batch_qs = batch_qs.filter(product_id=product)
    batches, inventory = [], {}
    for batch in batch_qs:
        remaining = batch.qty - sum(
            a.qty for a in batch.allocation_set.all() if a.sale.day <= end
        )
        batches.append(
            {
                "id": batch.id,
                "day": batch.day.isoformat(),
                "product": batch.product_id,
                "name": batch.product.name,
                "qty": batch.qty,
                "unit_cost_kop": batch.unit_cost_kop,
                "remaining_qty": remaining,
            }
        )
        item = inventory.setdefault(
            batch.product_id,
            {
                "product": batch.product_id,
                "name": batch.product.name,
                "qty": 0,
                "value": 0,
                "days_left": None,
            },
        )
        item["qty"] += remaining
        item["value"] += remaining * batch.unit_cost_kop
    from .insights import make_insights

    insights = make_insights(
        totals,
        previous,
        list(by_product.values()),
        list(inventory.values()),
        history,
        end,
        batch_qs,
        velocity,
        start,
    )
    return {
        "version": ds.version,
        "products": products,
        "totals": totals,
        "previous": previous,
        "stock_value": sum(i["value"] for i in inventory.values()),
        "stock_qty": sum(i["qty"] for i in inventory.values()),
        "daily": list(daily.values()),
        "by_product": list(by_product.values()),
        "by_marketplace": list(by_marketplace.values()),
        "sales": sales,
        "batches": batches,
        "inventory": list(inventory.values()),
        "insights": insights,
    }
