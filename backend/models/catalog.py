import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["egyptian", "revenge", "romance", "comedy", "family"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


class SeriesIn(BaseModel):
    title: str = Field(min_length=1)
    title_en: str = ""
    description: str = ""
    description_en: str = ""
    poster_url: str = Field(min_length=1)
    category: Category
    is_vip: bool = False
    is_trending: bool = False
    is_featured: bool = False


class Series(SeriesIn):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=_now)
    episode_count: int = 0


class EpisodeIn(BaseModel):
    series_id: str
    number: int = Field(ge=1)
    title: str = ""
    description: str = ""
    video_url: str = Field(min_length=1)


class Episode(EpisodeIn):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    likes: int = 0
    created_at: datetime = Field(default_factory=_now)


class SeriesDetail(BaseModel):
    series: Series
    episodes: list[Episode]


class FeedItem(BaseModel):
    episode: Episode
    series: Series


class MeOut(BaseModel):
    user_id: str
    role: str
    liked_episode_ids: list[str]
    saved_series_ids: list[str]


class ToggleOut(BaseModel):
    active: bool
    count: int


class UploadOut(BaseModel):
    url: str
    content_type: str
