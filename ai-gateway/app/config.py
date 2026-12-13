import os


class Settings:
    # 网关自身
    gateway_token: str = os.getenv("GATEWAY_TOKEN", "dev-token")
    host: str = os.getenv("GATEWAY_HOST", "127.0.0.1")
    port: int = int(os.getenv("GATEWAY_PORT", "8001"))

    # 后端 provider 顺序（故障转移按顺序尝试）
    # 可选: ollama / openai / anthropic
    providers: list = [p.strip() for p in os.getenv(
        "AI_PROVIDERS", "ollama,openai").split(",") if p.strip()]

    # Ollama
    ollama_base: str = os.getenv("OLLAMA_BASE", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:14b-instruct-q4_K_M")

    # 任意 OpenAI 兼容上游
    openai_base: str = os.getenv("OPENAI_BASE", "")
    openai_key: str = os.getenv("OPENAI_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Anthropic
    anthropic_base: str = os.getenv("ANTHROPIC_BASE", "https://api.anthropic.com")
    anthropic_key: str = os.getenv("ANTHROPIC_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

    # 超时（秒）
    timeout: float = float(os.getenv("AI_TIMEOUT", "180"))

    # 日志目录
    log_dir: str = os.getenv("AI_LOG_DIR", "logs")


settings = Settings()
