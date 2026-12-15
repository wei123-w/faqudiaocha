# -*- coding: utf-8 -*-
"""林业助手云端问答客户端。"""

import json
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.core.ai_providers import get_provider


class AIAssistantError(RuntimeError):
    pass


class AIAssistantClient:
    def __init__(self, base_url, model, api_key, timeout=45, provider="custom"):
        self.base_url = str(base_url or "").strip().rstrip("/")
        self.model = str(model or "").strip()
        self.api_key = str(api_key or "").strip()
        self.provider = provider or "custom"
        self.protocol = get_provider(self.provider)["protocol"]
        self.timeout = max(5, min(int(timeout), 180))
        if not self.base_url.startswith(("https://", "http://")):
            raise AIAssistantError("请先填写有效的 AI 服务地址。")
        if not self.model:
            raise AIAssistantError("请先填写 AI 模型名称。")
        if not self.api_key and self.protocol != "ollama":
            raise AIAssistantError("请先配置 AI 服务密钥。")

    def ask(self, messages):
        endpoint, payload, headers = self._chat_request(messages)
        request = Request(endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="POST", headers=headers)
        result = self._read_json(request)
        answer = self._extract_answer(result)
        if not answer:
            raise AIAssistantError("AI 服务返回了空回答，请稍后重试。")
        return answer

    def list_models(self):
        """获取当前密钥可访问的模型；返回 [(模型编号, 展示名称)]。"""
        kind = get_provider(self.provider)["models"]
        if kind == "manual":
            raise AIAssistantError("该服务商的模型目录需在控制台查看，请手动填写模型编号。")
        if kind == "ollama":
            request = Request(self.base_url + "/api/tags", headers={"Accept": "application/json"})
        elif kind == "anthropic":
            request = Request(self.base_url + "/v1/models?limit=1000", headers={
                "x-api-key": self.api_key, "anthropic-version": "2023-06-01", "Accept": "application/json",
            })
        elif kind == "gemini":
            request = Request(self.base_url + "/models", headers={"x-goog-api-key": self.api_key, "Accept": "application/json"})
        else:
            endpoint = self.base_url if self.base_url.endswith("/models") else self.base_url + "/models"
            headers = {"Accept": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            request = Request(endpoint, headers=headers)
        result = self._read_json(request)
        raw_models = result.get("models", []) if kind in ("gemini", "ollama") else result.get("data", [])
        models = []
        for item in raw_models:
            if not isinstance(item, dict):
                continue
            model_id = item.get("name") if kind == "gemini" else item.get("model") if kind == "ollama" else item.get("id")
            if kind == "gemini" and model_id:
                model_id = str(model_id).removeprefix("models/")
                methods = item.get("supportedGenerationMethods", [])
                if methods and "generateContent" not in methods:
                    continue
            if model_id:
                models.append((str(model_id), str(item.get("displayName") or item.get("name") or item.get("id") or model_id)))
        known_models = get_provider(self.provider).get("featured_models", [])
        existing_ids = {model_id.casefold() for model_id, _ in models}
        models.extend((model_id, label) for model_id, label in known_models if model_id.casefold() not in existing_ids)
        if not models:
            raise AIAssistantError("服务返回的模型目录为空；可以直接手动填写模型编号。")
        return models

    def _chat_request(self, messages):
        added_system = "\n\n".join(str(message.get("content", "")) for message in messages if message.get("role") == "system")
        system_prompt = self._system_prompt() + ("\n\n" + added_system if added_system else "")
        turns = [message for message in messages if message.get("role") != "system"]
        full_messages = [{"role": "system", "content": system_prompt}, *turns]
        if self.protocol == "anthropic":
            anthropic_turns = [{"role": m["role"], "content": m["content"]} for m in turns]
            return self.base_url + "/v1/messages", {"model": self.model, "system": system_prompt, "messages": anthropic_turns, "max_tokens": 900, "temperature": 0.2}, {
                "x-api-key": self.api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json", "Accept": "application/json",
            }
        if self.protocol == "gemini":
            gemini_turns = []
            for message in turns:
                gemini_turns.append({"role": "model" if message["role"] == "assistant" else "user", "parts": [{"text": message["content"]}]})
            endpoint = f"{self.base_url}/models/{quote(self.model, safe='.-_')}:generateContent"
            return endpoint, {"systemInstruction": {"parts": [{"text": system_prompt}]}, "contents": gemini_turns, "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900}}, {
                "x-goog-api-key": self.api_key, "Content-Type": "application/json", "Accept": "application/json",
            }
        if self.protocol == "ollama":
            endpoint = self.base_url + "/api/chat"
            return endpoint, {"model": self.model, "messages": full_messages, "stream": False, "options": {"temperature": 0.2}}, {
                "Content-Type": "application/json", "Accept": "application/json",
            }
        endpoint = self.base_url if self.base_url.endswith("/chat/completions") else self.base_url + "/chat/completions"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://localhost/forest-survey"
            headers["X-Title"] = "伐区调查管理系统"
        return endpoint, {"model": self.model, "messages": full_messages, "temperature": 0.2, "max_tokens": 900}, headers

    @staticmethod
    def _extract_answer(result):
        if "choices" in result:
            choices = result.get("choices") or []
            content = (choices[0].get("message") or {}).get("content", "") if choices else ""
            if isinstance(content, list):
                content = "\n".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
            return str(content).strip()
        if "content" in result and isinstance(result["content"], list):
            return "\n".join(str(part.get("text", "")) for part in result["content"] if isinstance(part, dict) and part.get("type") == "text").strip()
        if isinstance(result.get("message"), dict):
            return str(result["message"].get("content", "")).strip()
        candidates = result.get("candidates") or []
        if candidates:
            content = candidates[0].get("content", {})
            return "\n".join(str(part.get("text", "")) for part in content.get("parts", []) if isinstance(part, dict)).strip()
        return ""

    def _read_json(self, request):
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = ""
            try:
                body = json.loads(exc.read().decode("utf-8"))
                detail = body.get("error", {}).get("message", "")
            except Exception:
                pass
            if exc.code == 401:
                raise AIAssistantError("服务拒绝了密钥，请检查密钥是否正确。") from exc
            if exc.code == 429:
                raise AIAssistantError("服务请求过于频繁或额度不足，请稍后重试。") from exc
            raise AIAssistantError(f"AI 服务返回错误（{exc.code}）：{detail or '请检查服务地址和模型设置。'}") from exc
        except (TimeoutError, URLError) as exc:
            raise AIAssistantError("连接 AI 服务失败，请检查网络和服务地址。") from exc
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise AIAssistantError("AI 服务响应格式无法识别。") from exc
    @staticmethod
    def _system_prompt():
        return (
            "你是伐区调查管理系统中的林业调查助手。请使用简体中文，回答简洁、可操作。"
            "系统中已经计算出的数值必须以用户提供的结果为准，不得自行伪造或覆盖。"
            "如果问题涉及规范或不确定事实，请明确指出需要核实，不要编造标准条文。"
            "你只能提供说明与建议，不能声称已修改用户系统数据。回答本系统的流程、字段或计算规则时，优先使用随请求提供的系统知识库资料；资料没有覆盖的内容要明确说未在系统资料中找到，不得编造系统规则、公式参数或报表能力。"
        )
