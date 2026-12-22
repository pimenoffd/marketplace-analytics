from datetime import date

from django.core.exceptions import ObjectDoesNotExist
from ninja import Router, Schema
from pydantic import StrictInt

from . import services

router = Router()


class BatchInput(Schema):
    dataset: int
    product: int
    day: date
    qty: StrictInt
    unit_cost_kop: int


class SaleInput(Schema):
    dataset: int
    product: int
    day: date
    qty: StrictInt
    marketplace: str
    unit_price_kop: int
    commission_kop: int = 0
    logistics_kop: int = 0
    advertising_kop: int = 0


def attempt(fn):
    try:
        return fn()
    except (ValueError, ObjectDoesNotExist) as exc:
        return 409, {"detail": str(exc)}


@router.post("/batches", response={200: dict, 409: dict})
def batch(request, body: BatchInput):
    def run():
        item, version = services.add_batch(**body.model_dump())
        return {"id": item.id, "version": version}

    return attempt(run)


@router.post("/sales", response={200: dict, 409: dict})
def sale(request, body: SaleInput):
    return attempt(lambda: services.add_sale(**body.model_dump()))


@router.post("/sales/preview", response={200: dict, 409: dict})
def preview(request, body: SaleInput):
    return attempt(lambda: services.add_sale(**body.model_dump(), preview=True))


@router.post("/datasets/{dataset_id}/reset", response={200: dict, 409: dict})
def reset(request, dataset_id: int):
    from .management.commands.seed_demo import reset_dataset

    return attempt(lambda: {"version": reset_dataset(dataset_id)})
