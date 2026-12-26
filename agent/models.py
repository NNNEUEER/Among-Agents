"""No world imports. The only game data leaving the process is the agent's prompt."""

import asyncio
import json
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from time import perf_counter

import httpx


@dataclass
class Answer:
    text: str = ""
    error: str = ""
    inp: int = 0
    out: int = 0
    latency: int = 0
    retry: bool = False


class Model(ABC):
    @abstractmethod
    async def complete(self, spec, key, system, prompt):
        pass


class Chat(Model):
    path = "/chat/completions"

    def request(self, s, key, system, prompt):
        body = dict(
            model=s["model"],
            max_tokens=s["output"],
            messages=[dict(role="system", content=system), dict(role="user", content=prompt)],
        )
        if s["temperature"] >= 0:
            body["temperature"] = s["temperature"]
        return ({"Authorization": "Bearer " + key} if key else {}), body

    def read(self, data):
        usage = data.get("usage") or {}
        return Answer(
            data["choices"][0]["message"]["content"],
            inp=usage.get("prompt_tokens", 0),
            out=usage.get("completion_tokens", 0),
        )

    async def complete(self, spec, key, system, prompt):
        start = perf_counter()
        try:
            headers, body = self.request(spec, key, system, prompt)
            async with (
                asyncio.timeout(spec["timeout"]),
                httpx.AsyncClient(trust_env=False, timeout=spec["timeout"]) as client,
            ):
                response = await client.post(
                    spec["url"].rstrip("/") + self.path, headers=headers, json=body
                )
                code = response.status_code
                if code != 200:
                    error = {
                        400: "参数或模型不兼容",
                        401: "密钥无效",
                        402: "余额不足",
                        403: "访问被拒绝",
                        404: "接口或模型不存在",
                        429: "请求限流",
                    }.get(code, "服务异常")
                    answer = Answer(error=f"HTTP {code} · {error}", retry=code == 429 or code >= 500)
                else:
                    answer = self.read(response.json())
                    if (
                        not isinstance(answer.text, str)
                        or not answer.text.strip()
                        or (key and key in answer.text)
                    ):
                        answer.text, answer.error = "", "模型未返回有效内容"
                    if any(type(n) is not int or n < 0 for n in (answer.inp, answer.out)):
                        raise ValueError
        except (httpx.TimeoutException, TimeoutError):
            answer = Answer(error="模型超时", retry=True)
        except httpx.HTTPError:
            answer = Answer(error="网络连接失败", retry=True)
        except Exception:
            answer = Answer(error="响应格式异常")
        answer.latency = round((perf_counter() - start) * 1000)
        return answer


class GPT(Chat):
    def request(self, *args):
        headers, body = super().request(*args)
        body["max_completion_tokens"] = body.pop("max_tokens")
        return headers, body


class DeepSeek(Chat):
    def request(self, *args):
        headers, body = super().request(*args)
        body.update(thinking={"type": "disabled"}, response_format={"type": "json_object"})
        return headers, body


class Claude(Chat):
    path = "/messages"

    def request(self, s, key, system, prompt):
        _, body = super().request(s, key, system, prompt)
        body["system"] = body["messages"].pop(0)["content"]
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}, body

    def read(self, data):
        usage = data.get("usage", {})
        return Answer(
            "".join(x["text"] for x in data["content"] if x["type"] == "text"),
            inp=usage.get("input_tokens", 0),
            out=usage.get("output_tokens", 0),
        )


class Qwen(Chat):
    def request(self, *args):
        headers, body = super().request(*args)
        body["enable_thinking"] = False
        return headers, body


ADAPTERS = {
    "GPT": GPT,
    "DeepSeek": DeepSeek,
    "Claude": Claude,
    "Qwen": Qwen,
    "Kimi": Chat,
    "GLM": Chat,
    "Grok": Chat,
    "Gemini": Chat,
    "Doubao": Chat,
    "兼容 API": Chat,
}


class Worker:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.run, name="AgentEngine", daemon=True)
        self.thread.start()

    def run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()
        jobs = asyncio.all_tasks(self.loop)
        for job in jobs:
            job.cancel()
        self.loop.run_until_complete(asyncio.gather(*jobs, return_exceptions=True))
        self.loop.run_until_complete(self.loop.shutdown_asyncgens())
        self.loop.close()

    def submit(self, s, key, system, prompt):
        fields = {k: s[k] for k in ("url", "model", "output", "timeout", "temperature")}
        call = ADAPTERS[s["provider"]]().complete(fields, key, system, prompt)
        return asyncio.run_coroutine_threadsafe(call, self.loop)

    def close(self):
        if self.thread.is_alive():
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(timeout=4)


def parse(text, tools):
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].removeprefix("json").strip()
    obj = json.loads(text)
    if not isinstance(obj, dict) or set(obj) - {"tool", "target", "reason", "suspect"}:
        raise ValueError("字段无效")
    for k, limit in (("tool", 40), ("target", 320), ("reason", 160), ("suspect", 100)):
        if type(obj.get(k, "")) is not str or len(obj.get(k, "")) > limit:
            raise ValueError("类型或长度无效")
        obj[k] = obj.get(k, "").strip()
        obj[k].encode("utf8")  # Reject unpaired surrogate escapes before display or persistence.
    k, t = obj["tool"], obj["target"]
    if k not in tools or (not t if k == "speak" else t not in tools[k]):
        raise ValueError("所选行动或目标不在本轮 tools 中，请按列表原样选择")
    return obj
