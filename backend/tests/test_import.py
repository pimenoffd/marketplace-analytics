import pytest
from django.core.management import call_command

from imports.models import ImportRun
from imports.services import apply, apply_page
from ledger.models import Account, Dataset


@pytest.mark.django_db
def test_revisions_and_page_sequence():
    call_command("seed_demo")
    account = Account.objects.get(dataset__code="tz", marketplace__code="Ozon")
    run = ImportRun.objects.create(account=account)
    record = {
        "kind": "sale",
        "external_id": "sale-1",
        "version": 1,
        "sku": "B",
        "day": "2026-12-07",
        "qty": 1,
        "unit_price_kop": 120000,
    }
    assert apply(run, record).status == "applied"
    version = Dataset.objects.get(pk=account.dataset_id).version
    assert apply(run, record).status == "duplicate"
    assert Dataset.objects.get(pk=account.dataset_id).version == version
    assert apply(run, {**record, "unit_price_kop": 100000}).status == "conflict"
    assert (
        apply(run, {**record, "version": 2, "unit_price_kop": 100000}).status
        == "applied"
    )
    assert apply(run, record).status == "stale"
    with pytest.raises(ValueError):
        apply_page(run, [], "wrong", "2")


@pytest.mark.django_db
def test_pending_expense_retried_after_sale_arrives():
    from ledger.models import Expense

    call_command("seed_demo")
    account = Account.objects.get(dataset__code="tz", marketplace__code="Ozon")
    run = ImportRun.objects.create(account=account)
    fee = {
        "kind": "expense",
        "external_id": "fee-1",
        "version": 1,
        "sale_id": "sale-2",
        "expense_type": "commission",
        "amount_kop": 100,
    }
    sale = {
        "kind": "sale",
        "external_id": "sale-2",
        "version": 1,
        "sku": "B",
        "day": "2026-12-07",
        "qty": 1,
        "unit_price_kop": 120000,
    }
    run = apply_page(run, [fee], "", "1")
    assert run.status == "partial" and len(run.errors) == 1
    run = apply_page(run, [sale], "1", "2")
    assert not run.errors and run.applied == 2
    assert (
        Expense.objects.filter(amount_kop=100, sale__listing__account=account).count()
        == 1
    )


@pytest.mark.django_db
def test_changed_listing_replaces_original_allocation():
    call_command("seed_demo")
    account = Account.objects.get(dataset__code="tz", marketplace__code="WB")
    run = ImportRun.objects.create(account=account)
    record = dict(
        kind="sale", external_id="moved", day="2026-12-07", qty=1, unit_price_kop=180000
    )
    for version, sku, expected in [(1, "A", 100000), (2, "B", 60000), (3, "A", 100000)]:
        revision = apply(run, dict(record, version=version, sku=sku))
        assert revision.status == "applied"
        assert revision.operation.sale.allocation_set.get().unit_cost_kop == expected
