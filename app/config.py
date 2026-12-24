
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CodeSentinel AI"

    # Database
    database_url: str = "sqlite:///./codesentinel.db"

    # LLM configuration
    llm_enabled: bool = False
    verify_findings: bool = True
    litellm_model: str = "gemini/gemini-3.5-flash"
    litellm_fallback_model: str = ""
    gemini_api_key: str = ""
    llm_max_retries: int = 1
    llm_timeout: int = 90

    # GitHub
    github_token: str = ""
    enable_github_comments: bool = False

    # Repository limits
    max_repo_size_mb: int = 100
    max_files: int = 250
    max_file_size_kb: int = 300
    clone_timeout_seconds: int = 120
    workspace_dir: str = "./workspace"

    # API protection
    api_key: str = ""
    requests_per_minute: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
