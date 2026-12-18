"""Synchronous delivery keeps subscribers inside the caller's transaction."""

from collections.abc import Callable

from app.domain.entities import NegotiationOutcomeEvent
from app.domain.enums import EventType
from app.domain.interfaces import IDomainEventBus

EventHandler = Callable[[NegotiationOutcomeEvent], None]


class DomainEventBus(IDomainEventBus):
    def __init__(self) -> None:
        self._handlers: dict[EventType, tuple[EventHandler, ...]] = {}

    def subscribe(self, event_type: EventType, handler: EventHandler) -> None:
        handlers = self._handlers.get(event_type, ())
        if handler not in handlers:
            self._handlers = {**self._handlers, event_type: (*handlers, handler)}

    def publish(self, event: NegotiationOutcomeEvent) -> None:
        for handler in self._handlers.get(event.event_type, ()):
            handler(event)
