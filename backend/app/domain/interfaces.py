from abc import ABC, abstractmethod
from datetime import datetime

from .entities import ItemEntity, NegotiationOutcomeEvent, NegotiationRecord, UserEntity
from .enums import ItemStatus, ItemType


class IUserRepository(ABC):
    @abstractmethod
    def get_by_id(self, user_id: int) -> UserEntity | None: ...

    @abstractmethod
    def get_by_account(self, account: str) -> UserEntity | None: ...

    @abstractmethod
    def create(self, user: UserEntity) -> UserEntity: ...


class IItemRepository(ABC):
    @abstractmethod
    def get_by_id(self, item_id: int) -> ItemEntity | None: ...

    @abstractmethod
    def list_open_items(self, item_type: ItemType) -> list[ItemEntity]: ...

    @abstractmethod
    def recent(self, item_type: ItemType) -> list[ItemEntity]: ...

    @abstractmethod
    def set_status(self, lost_id: int, found_id: int, status: ItemStatus) -> None: ...


class INegotiationRepository(ABC):
    @abstractmethod
    def get_by_id(self, session_id: int) -> NegotiationRecord | None: ...

    @abstractmethod
    def list_for(self, user_id: int | None) -> list[NegotiationRecord]: ...

    @abstractmethod
    def save(self, record: NegotiationRecord) -> NegotiationRecord: ...

    @abstractmethod
    def prior_rejected_claims(self, seeker_id: int) -> int: ...

    @abstractmethod
    def metrics(self) -> tuple[int, dict[str, int]]: ...

    @abstractmethod
    def expired(self, before: datetime) -> list[NegotiationRecord]: ...

    @abstractmethod
    def audit(self, actor_id: int | None, negotiation_id: int, action: str) -> None: ...


class IDomainEventBus(ABC):
    @abstractmethod
    def publish(self, event: NegotiationOutcomeEvent) -> None: ...


class ILLMClient(ABC):
    @abstractmethod
    def extract_structured_features(self, public_text: str) -> dict: ...

    @abstractmethod
    def judge_semantic_similarity(self, expected: str, answer: str) -> float: ...


class ILLMCacheRepository(ABC):
    @abstractmethod
    def get(self, key: str) -> dict | None: ...

    @abstractmethod
    def put(self, key: str, model: str, result: dict) -> None: ...

    @abstractmethod
    def metrics(self) -> tuple[int, int]: ...
