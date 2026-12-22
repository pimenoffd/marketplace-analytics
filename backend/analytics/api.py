from datetime import date

from ninja import Router

from .reports import report

router = Router()


@router.get("/summary")
def summary(
    request,
    dataset: int,
    start: date,
    end: date,
    product: int | None = None,
    marketplace: str | None = None,
):
    return report(dataset, start, end, product, marketplace)


@router.get("/details")
def details(
    request,
    dataset: int,
    start: date,
    end: date,
    product: int | None = None,
    marketplace: str | None = None,
):
    data = report(dataset, start, end, product, marketplace)
    return {key: data[key] for key in ("version", "sales", "batches")}


@router.get("/inventory")
def inventory(
    request,
    dataset: int,
    start: date,
    end: date,
    product: int | None = None,
    marketplace: str | None = None,
):
    data = report(dataset, start, end, product, marketplace)
    return {
        key: data[key]
        for key in ("version", "inventory", "stock_value", "stock_qty", "batches")
    }


@router.get("/insights")
def insights(
    request,
    dataset: int,
    start: date,
    end: date,
    product: int | None = None,
    marketplace: str | None = None,
):
    data = report(dataset, start, end, product, marketplace)
    return {key: data[key] for key in ("version", "insights")}
