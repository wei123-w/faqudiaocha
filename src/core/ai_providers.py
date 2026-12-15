# -*- coding: utf-8 -*-
"""AI 服务商预设与协议说明。"""


PROVIDERS = {
    "bigmodel": {
        "label": "智谱 BigModel",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "protocol": "openai",
        "models": "openai",
        "default_model": "glm-4.7-flash",
        "featured_models": [("glm-4.7-flash", "GLM-4.7-Flash（官方模型）")],
    },
    "qianfan": {"label": "百度千帆", "base_url": "https://qianfan.baidubce.com/v2", "protocol": "openai", "models": "manual"},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "protocol": "openai", "models": "openai"},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "protocol": "openai", "models": "openai"},
    "anthropic": {"label": "Anthropic Claude", "base_url": "https://api.anthropic.com", "protocol": "anthropic", "models": "anthropic"},
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta", "protocol": "gemini", "models": "gemini"},
    "xai": {"label": "xAI Grok", "base_url": "https://api.x.ai/v1", "protocol": "openai", "models": "openai"},
    "agnes": {"label": "agnes-ai", "base_url": "", "protocol": "openai", "models": "openai"},
    "bai": {"label": "b.ai", "base_url": "", "protocol": "openai", "models": "openai"},
    "ollama": {"label": "本地模型（Ollama）", "base_url": "http://localhost:11434", "protocol": "ollama", "models": "ollama"},
    "custom": {"label": "自定义 OpenAI 兼容接口", "base_url": "", "protocol": "openai", "models": "openai"},
}


def get_provider(provider_id):
    return PROVIDERS.get(provider_id, PROVIDERS["custom"])
