import os
import re
from calendar import monthrange
from datetime import date

import httpx
from django.core.cache import cache
from ninja import Router, Schema
from pydantic import Field

from analytics.reports import report

from .provider import explain

router = Router()


class Question(Schema):
    dataset: int
    start: date
    end: date
    product: int | None = None
    marketplace: str | None = None
    question: str = Field(min_length=1, max_length=500)


def money(value):
    return (
        f"{value / 100:,.2f}".replace(",", " ").removesuffix(".00").replace(".", ",")
        + " ₽"
    )


def facts_text(data, question):
    totals = data["totals"]
    text = question.lower()
    if "остат" in text or "запас" in text or "склад" in text:
        return f"Общий склад на конец периода: {data['stock_qty']} шт. на {money(data['stock_value'])}."
    if "расход" in text or "комисси" in text:
        return (
            f"Расходы {money(totals['expenses'])}. Комиссии {money(totals['commission'])}, "
            f"логистика {money(totals['logistics'])}, реклама {money(totals['advertising'])}."
        )
    if "товар" in text or "площад" in text or "сравн" in text:
        field, key = (
            ("by_product", "name")
            if "товар" in text
            else ("by_marketplace", "marketplace")
        )
        groups = sorted(data[field], key=lambda x: x["profit"], reverse=True)
        if groups:
            return "Прибыль за период. " + " · ".join(
                f"{r[key]} — {money(r['profit'])}" for r in groups
            )
    return (
        f"Выручка {money(totals['revenue'])}, себестоимость {money(totals['cogs'])}, "
        f"расходы {money(totals['expenses'])}. Прибыль {money(totals['profit'])}."
    )


def respond(filters, question, brief=False):
    months = ("январ", "феврал", "март", "апрел", "мая", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр")
    matches = [i for i, name in enumerate(months, 1) if name in question.lower()]
    if not brief and len(matches) == 1:
        year_match = re.search(r"\b(19\d{2}|20\d{2}|21\d{2}|2200)\b", question)
        year = int(year_match.group()) if year_match else filters["end"].year
        month = matches[0]
        filters = {**filters, "start": date(year, month, 1), "end": date(year, month, monthrange(year, month)[1])}
    data = report(**filters)
    key, model = os.getenv("OPENROUTER_API_KEY"), os.getenv("OPENROUTER_MODEL")
    cache_key = "brief:" + ":".join(
        map(str, [*filters.values(), data["version"], model, bool(key)])
    )
    if brief and (cached := cache.get(cache_key)):
        return cached
    result = {
        "answer": facts_text(data, question),
        "mode": "demo",
        "sources": [r["id"] for r in data["sales"]],
        "reason": "Локальный расчёт без языковой модели",
    }
    if not brief and len(matches) == 1:
        result["answer"] = f"Период: {filters['start']:%d.%m.%Y}–{filters['end']:%d.%m.%Y}. " + result["answer"]
    text = question.lower()
    stock = any(word in text for word in ("остат", "запас", "склад"))
    if stock:
        result["sources"] = []
    if not brief and not (key and model):
        topics = ("прибыл", "выруч", "расход", "комисси", "площад", "товар", "сравни")
        if "почему" in text or not (stock or any(word in text for word in topics)):
            result.update(answer="В деморежиме могу показать прибыль, выручку, расходы, остатки и сравнить площадки или товары. Выберите один из этих вопросов.", sources=[])
    if brief:
        warnings = [
            i["detail"] for i in data["insights"] if i["tone"] in ("warn", "bad")
        ]
        result["answer"] += " " + " ".join(warnings[:2])
    if key and model and (brief or not matches):
        facts = {
            "finance": {"current": data["totals"], "previous": data["previous"]},
            "products": data["by_product"],
            "marketplaces": data["by_marketplace"],
            "inventory": data["inventory"],
            "sales": data["sales"][:20],
        }
        try:
            if not cache.add("llm-budget", 1, 60) and cache.incr("llm-budget") > 10:
                raise ValueError("Rate limit")
            explanation = explain(key, model, question, facts)
            result.update(
                mode="live", reason="", answer=result["answer"] + " " + explanation
            )
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
            result.update(
                mode="fallback",
                reason="Лимит запросов или ошибка провайдера. Показаны данные отчёта.",
            )
    if brief and result["mode"] != "fallback":
        cache.set(cache_key, result, 3600)
    return result


@router.post("/ask")
def ask(request, body: Question):
    return respond(body.model_dump(exclude={"question"}), body.question)


@router.get("/brief")
def brief(
    request,
    dataset: int,
    start: date,
    end: date,
    product: int | None = None,
    marketplace: str | None = None,
):
    return respond(
        dict(
            dataset=dataset,
            start=start,
            end=end,
            product=product,
            marketplace=marketplace,
        ),
        "Кратко оцени результаты за выбранный период и сравни с предыдущим.",
        True,
    )
