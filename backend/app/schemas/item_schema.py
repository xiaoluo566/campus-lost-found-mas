"""Item contracts shared by the public catalogue and negotiations."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.domain.enums import ItemCategory, ItemStatus, ItemType

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Zone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Color = Annotated[str, Field(max_length=32)]
Brand = Annotated[str, Field(max_length=64)]
Value = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class HandoverPreferenceDTO(BaseModel):
    preferred_zones: list[Zone] = Field(default_factory=list)
    preferred_slots: list[NonBlank] = Field(default_factory=list)


class PrivateFeatureInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: NonBlank
    prompt_hint: NonBlank
    expected_answer: NonBlank = Field(repr=False)


class _ItemFields(BaseModel):
    item_type: ItemType
    title: Title
    category: ItemCategory
    campus_zone: Zone
    event_time: datetime
    public_summary: NonBlank
    color: Color = ""
    brand: Brand = ""
    estimated_value: Value = 0.0
    tags: list[str] = Field(default_factory=list)
    finder_preferences: HandoverPreferenceDTO | None = None


class ItemCreateRequest(_ItemFields):
    model_config = ConfigDict(extra="forbid")

    private_features: list[PrivateFeatureInput] = Field(default_factory=list, repr=False)


class ItemUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    category: ItemCategory | None = None
    color: Color | None = None
    brand: Brand | None = None
    campus_zone: Zone | None = None
    event_time: datetime | None = None
    estimated_value: Value | None = None
    public_summary: NonBlank | None = None
    tags: list[str] | None = None
    finder_preferences: HandoverPreferenceDTO | None = None
    private_features: list[PrivateFeatureInput] | None = Field(default=None, repr=False)
    status: Literal["open", "closed"] | None = None

    @field_validator("*", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object) -> object:
        # Missing fields keep their defaults and are omitted by exclude_unset.
        if value is None:
            raise ValueError("Omit unchanged fields instead of sending null")
        return value


class ItemPublicDTO(_ItemFields):
    model_config = ConfigDict(extra="ignore", from_attributes=True)

    id: int
    owner_id: int
    image_url: str | None = None
    status: ItemStatus
    private_feature_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class ItemPageDTO(BaseModel):
    items: list[ItemPublicDTO]
    total: int
    page: int
    page_size: int


class ItemDeletedDTO(BaseModel):
    deleted_item_id: int
    status: Literal["closed"]


class ImageUploadDTO(BaseModel):
    item_id: int
    image_url: str
