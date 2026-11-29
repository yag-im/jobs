from pydantic import HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

from jobs.log import LogFormat


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_")

    yagsvc_url: HttpUrl
    enable_cluster_sync_job: bool = False
    enable_cluster_scale_job: bool = False
    enable_sessions_trim_job: bool = False
    log_format: LogFormat = "json"


settings = Settings()  # pyright: ignore[reportCallIssue]
