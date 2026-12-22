import httpx
import pytest
from django.core.management import call_command

from assistant.provider import explain


@pytest.mark.django_db
def test_demo(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    call_command("seed_demo")
    from ledger.models import Dataset

    query = dict(
        dataset=Dataset.objects.get(code="tz").pk,
        start="2026-12-01",
        end="2026-12-07",
        marketplace="WB",
    )
    response = client.post(
        "/api/assistant/ask",
        {**query, "question": "Какая прибыль?"},
        content_type="application/json",
    ).json()
    assert response["mode"] == "demo" and "200 ₽" in response["answer"]
    assert len(response["sources"]) == 1
    assert client.get("/api/assistant/brief", query).json()["mode"] == "demo"


@pytest.mark.parametrize(
    "tool,args,expected",
    [
        ("delete", "{}", False),
        ("finance", '{"dataset":2}', False),
        ("finance", "{}", True),
    ],
)
def test_tool_scope(monkeypatch, tool, args, expected):
    responses = [
        {
            "tool_calls": [
                {
                    "id": "one",
                    "type": "function",
                    "function": {"name": tool, "arguments": args},
                }
            ]
        },
        {"content": "Расходы снизились."},
    ]

    def post(url, **kwargs):
        assert ("tools" in kwargs["json"]) == (len(responses) == 2)
        return httpx.Response(
            200,
            json={"choices": [{"message": responses.pop(0)}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", post)
    if expected:
        assert (
            explain("test", "model", "прибыль", {"finance": {"profit": 200}})
            == "Расходы снизились."
        )
    else:
        with pytest.raises(ValueError):
            explain("test", "model", "прибыль", {"finance": {"profit": 200}})
        assert len(responses) == 1


@pytest.mark.django_db
def test_brief_cache_and_timeout(client, monkeypatch):
    from django.core.cache import cache

    from ledger.models import Dataset

    cache.clear()
    call_command("seed_demo")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fixture")
    monkeypatch.setenv("OPENROUTER_MODEL", "mock")
    calls = []

    def provider(*args):
        calls.append(args[3]["finance"]["current"]["profit"])
        if len(calls) > 1:
            raise httpx.ReadTimeout("timeout")
        return "Проверьте расходы."

    monkeypatch.setattr("assistant.api.explain", provider)
    ds = Dataset.objects.get(code="tz")
    query = {"dataset": ds.pk, "start": "2026-12-01", "end": "2026-12-07"}
    for _ in range(2):
        assert client.get("/api/assistant/brief", query).json()["mode"] == "live"
    ds.version += 1
    ds.save()
    assert client.get("/api/assistant/brief", query).json()["mode"] == "fallback"
    assert (
        client.get("/api/assistant/brief", {**query, "marketplace": "WB"}).json()[
            "mode"
        ]
        == "fallback"
    )
    assert calls == [161000, 161000, 20000]


@pytest.mark.django_db
def test_no_misleading_sources(client, monkeypatch):
    from ledger.models import Dataset

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    call_command("seed_demo")
    for question in ("Что с остатками?", "Какая погода?", "Почему упала прибыль?"):
        result = client.post(
            "/api/assistant/ask",
            {
                "dataset": Dataset.objects.get(code="tz").pk,
                "start": "2026-12-01",
                "end": "2026-12-07",
                "question": question,
            },
            content_type="application/json",
        ).json()
        assert result["sources"] == []
        if "остат" not in question:
            assert "деморежиме" in result["answer"]


def test_reject_raw_tool_markup(monkeypatch):
    responses = [
        {
            "tool_calls": [
                {
                    "id": "one",
                    "type": "function",
                    "function": {"name": "finance", "arguments": "{}"},
                }
            ]
        },
        {"content": "<｜DSML｜ calls>"},
    ]

    def post(url, **kwargs):
        return httpx.Response(
            200,
            json={"choices": [{"message": responses.pop(0)}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ValueError):
        explain("test", "model", "Прибыль?", {"finance": {"profit": 100}})


def test_truncated_reply_is_not_shown(monkeypatch):
    def post(url, **kwargs):
        choice = {"message": {"content": "По передан"}, "finish_reason": "length"}
        return httpx.Response(
            200, json={"choices": [choice]}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ValueError, match="Incomplete"):
        explain(
            "test", "deepseek/deepseek-v4.1-flash-1214", "Прибыль?", {"finance": {}}
        )


@pytest.mark.django_db
def test_question_month_overrides_selected_period(client, monkeypatch):
    from ledger.models import Dataset

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    call_command("seed_demo")
    query = {"dataset": Dataset.objects.get(code="tz").pk,
             "start": "2026-12-01", "end": "2026-12-07"}
    answers = []
    for question in ("Какая прибыль за декабрь?", "Какая прибыль за ноябрь 2025?"):
        answers.append(client.post("/api/assistant/ask", {**query, "question": question},
                                   content_type="application/json").json()["answer"])
    assert "01.12.2026–31.12.2026" in answers[0]
    assert "01.11.2025–30.11.2025" in answers[1]
    assert "1 610 ₽" in answers[0]
    assert "Прибыль 0 ₽" in answers[1]
    assert all("копе" not in answer for answer in answers)
