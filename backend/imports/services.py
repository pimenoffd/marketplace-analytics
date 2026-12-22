import hashlib
import json
from datetime import date

from django.db import transaction
from django.db.models import Q

from ledger.models import (
    Batch,
    Dataset,
    Expense,
    ExpenseType,
    Listing,
    Product,
    Sale,
    Warehouse,
)
from ledger.services import recalculate

from .models import ExternalOperation, Revision


@transaction.atomic
def apply(run, record):
    """Apply one operation and record any failure."""
    payload = dict(record)
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode()
    ).hexdigest()
    Dataset.objects.select_for_update().get(pk=run.account.dataset_id)
    operation, _ = ExternalOperation.objects.get_or_create(
        account=run.account, kind=record["kind"], external_id=record["external_id"]
    )
    try:
        with transaction.atomic():
            ds = Dataset.objects.select_for_update().get(pk=run.account.dataset_id)
            operation = ExternalOperation.objects.select_for_update().get(
                pk=operation.pk
            )
            current = operation.current_revision
            if current and record["version"] <= current.version:
                status = (
                    "duplicate"
                    if record["version"] == current.version and digest == current.digest
                    else (
                        "stale" if record["version"] < current.version else "conflict"
                    )
                )
                return Revision.objects.create(
                    operation=operation,
                    run=run,
                    version=record["version"],
                    payload=payload,
                    digest=digest,
                    status=status,
                )
            kind = record["kind"]
            if kind in ("sale", "batch"):
                day = date.fromisoformat(record["day"])
                if kind == "sale":
                    listing = (
                        Listing.objects.filter(
                            account=run.account,
                            external_sku=record["sku"],
                            valid_from__lte=day,
                        )
                        .filter(Q(valid_to__isnull=True) | Q(valid_to__gt=day))
                        .get()
                    )
                    product = listing.product
                else:
                    product = Product.objects.get(dataset=ds, sku=record["sku"])
                previous = (
                    operation.sale.listing.product
                    if operation.sale_id
                    else (operation.batch.product if operation.batch_id else product)
                )
                locked = list(
                    Product.objects.select_for_update()
                    .filter(pk__in=[product.pk, previous.pk])
                    .order_by("pk")
                )
                warehouse = Warehouse.objects.get(dataset=ds, code="main")
                if kind == "sale":
                    obj = operation.sale or Sale()
                    obj.listing, obj.warehouse, obj.day, obj.qty, obj.unit_price_kop = (
                        listing,
                        warehouse,
                        day,
                        record["qty"],
                        record["unit_price_kop"],
                    )
                else:
                    obj = operation.batch or Batch()
                    obj.product, obj.warehouse, obj.day, obj.qty, obj.unit_cost_kop = (
                        product,
                        warehouse,
                        day,
                        record["qty"],
                        record["unit_cost_kop"],
                    )
                if (
                    type(obj.qty) is not int
                    or obj.qty <= 0
                    or (obj.unit_price_kop if kind == "sale" else obj.unit_cost_kop) < 0
                ):
                    raise ValueError("Некорректное количество или цена")
                obj.save()
                setattr(operation, kind, obj)
                for item in locked:
                    recalculate(item, warehouse)
            elif kind == "expense":
                sale_op = ExternalOperation.objects.get(
                    account=run.account,
                    kind="sale",
                    external_id=record["sale_id"],
                    sale__isnull=False,
                )
                obj = operation.expense or Expense(sale=sale_op.sale)
                obj.sale = sale_op.sale
                obj.expense_type = ExpenseType.objects.get(code=record["expense_type"])
                obj.amount_kop = record["amount_kop"]
                if obj.amount_kop < 0:
                    raise ValueError("Отрицательный расход")
                obj.save()
                operation.expense = obj
            else:
                raise ValueError("Неизвестный тип операции")
            revision = Revision.objects.create(
                operation=operation,
                run=run,
                version=record["version"],
                payload=payload,
                digest=digest,
                status="applied",
            )
            operation.current_revision = revision
            operation.save()
            ds.version += 1
            ds.save(update_fields=["version"])
            return revision
    except (
        ValueError,
        Listing.DoesNotExist,
        Product.DoesNotExist,
        ExternalOperation.DoesNotExist,
        ExpenseType.DoesNotExist,
    ) as exc:
        return Revision.objects.create(
            operation=operation,
            run=run,
            version=record["version"],
            payload=payload,
            digest=digest,
            status="rejected",
            reason=str(exc),
        )


@transaction.atomic
def apply_page(run, records, cursor, next_cursor):
    Dataset.objects.select_for_update().get(pk=run.account.dataset_id)
    run = type(run).objects.select_for_update().get(pk=run.pk)
    if run.cursor != cursor:
        raise ValueError("Нарушена последовательность страниц")
    pending = [entry["record"] for entry in run.errors if "record" in entry]
    errors = []
    for record in [*records, *pending]:
        revision = apply(run, record)
        if revision.status == "applied":
            run.applied += 1
        elif revision.status in ("rejected", "conflict"):
            errors.append(
                {
                    "id": record["external_id"],
                    "reason": revision.reason or revision.status,
                    "record": record,
                }
            )
    run.errors = errors
    run.cursor = next_cursor
    run.status = "partial" if errors else "running"
    run.save(update_fields=["cursor", "status", "errors", "applied"])
    return run
