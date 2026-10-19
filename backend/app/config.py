from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "sqlite:///./jobpilot.db"
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "gr"
    greenhouse_boards: str = "gitlab,stripe,datadog,cloudflare"
    lever_companies: str = "spotify,palantir"
    collect_hour: int = 6
    # Any OpenAI-compatible endpoint (Gemini, Groq, xAI, Ollama, ...)
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.8-flash"
    # Optional: tried once more if the main model keeps answering 429/5xx
    llm_fallback_model: str = ""
    # Embeddings default to the same endpoint/key as the LLM; override to use e.g. Ollama.
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = "gemini-embedding-001"

    @property
    def greenhouse_list(self) -> list[str]:
        return [b.strip() for b in self.greenhouse_boards.split(",") if b.strip()]

    @property
    def lever_list(self) -> list[str]:
        return [c.strip() for c in self.lever_companies.split(",") if c.strip()]


settings = Settings()
