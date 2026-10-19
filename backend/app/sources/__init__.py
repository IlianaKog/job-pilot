import logging

from ..config import settings
from .adzuna import Adzuna
from .arbeitnow import Arbeitnow
from .base import JobIn, JobSource, SearchQuery
from .greenhouse import Greenhouse
from .lever import Lever
from .remoteok import RemoteOK
from .remotive import Remotive

log = logging.getLogger(__name__)

__all__ = ["JobIn", "JobSource", "SearchQuery", "build_sources"]


def build_sources() -> list[JobSource]:
    sources: list[JobSource] = [
        Remotive(),
        RemoteOK(),
        Arbeitnow(),
        Greenhouse(settings.greenhouse_list),
        Lever(settings.lever_list),
    ]
    if settings.adzuna_app_id and settings.adzuna_app_key:
        sources.append(Adzuna(settings.adzuna_app_id, settings.adzuna_app_key, settings.adzuna_country))
    else:
        log.warning("Adzuna skipped: set ADZUNA_APP_ID and ADZUNA_APP_KEY")
    return sources
