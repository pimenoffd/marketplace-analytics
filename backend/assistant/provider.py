import json
import logging
from time import monotonic

import httpx

logger = logging.getLogger("assistant")


def explain(key, model, question, facts):
    """One tool selection and one explanation. No model-selected query parameters."""
    messages = [
        {
            "role": "system",
            "content": "Выбери один инструмент для ответа на вопрос о продажах.",
        },
        {"role": "user", "content": question},
    ]
    tools = [
        {
            "type": "function",
            "function": {
                "name": name,
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
        }
        for name in facts
    ]
    started = monotonic()

    def request(messages, **extra):
        if model.startswith("deepseek/deepseek-v4"):
            extra["reasoning"] = {"enabled": False}
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": messages,
                "max_tokens": 640,
                "provider": {"require_parameters": True, "data_collection": "deny"},
                **extra,
            },
            timeout=8,
        )
        response.raise_for_status()
        data = response.json()
        usage = data.get("usage") or {}
        logger.info(
            json.dumps(
                {
                    "model": model,
                    "seconds": round(monotonic() - started, 2),
                    "tokens": usage.get("total_tokens"),
                    "cost": usage.get("cost"),
                }
            )
        )
        choice = data["choices"][0]
        if choice.get("finish_reason") in {"length", "error", "content_filter"}:
            raise ValueError("Incomplete response")
        return choice["message"]

    selection = request(
        messages, tools=tools, tool_choice="required", parallel_tool_calls=False
    )
    (call,) = selection["tool_calls"]
    fn = call["function"]
    if fn["name"] not in facts or json.loads(fn["arguments"]) != {}:
        raise ValueError("Invalid tool")
    # Some routes emit raw tool markup even with tool_choice=none.
    answer = request(
        [
            {
                "role": "system",
                "content": "Ты аналитик. Ответь по-русски в двух предложениях только по переданным данным. Денежные суммы в данных указаны в копейках: переведи их в рубли, разделив на 100. Выводи суммы только в рублях. Цифры уже показаны в отчёте. Не выдумывай причины изменений. Если данных мало, укажи это.",
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": question, fn["name"]: facts[fn["name"]]},
                    ensure_ascii=False,
                ),
            },
        ]
    )["content"]
    if (
        not isinstance(answer, str)
        or not answer.strip()
        or "копе" in answer.lower()
        or any(
            tag in answer.lower() for tag in ("dsml", "<tool_call", "<think>", "<｜")
        )
    ):
        raise ValueError("Invalid explanation")
    return answer.strip()
