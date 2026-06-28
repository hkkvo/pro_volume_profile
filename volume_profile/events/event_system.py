"""
Event system for the Volume Profile Engine.

Observer pattern implementation for notifying callbacks
when significant volume profile events occur.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Dict, List


class EventType(Enum):
    """Volume profile event types."""

    POC_SHIFT = "poc_shift"
    VA_BREACH = "va_breach"
    VA_RETURN = "va_return"
    NAKED_POC_TEST = "naked_poc_test"
    NAKED_POC_BREAK = "naked_poc_break"
    IB_EXTENSION = "ib_extension"
    NEW_HIGH = "new_high"
    NEW_LOW = "new_low"
    SESSION_START = "session_start"
    SESSION_END = "session_end"


class EventSystem:
    """Observer pattern event system for volume profile events.

    Register callbacks for specific event types.
    Callbacks are invoked synchronously but should be non-blocking.

    Usage:
        events = EventSystem()
        events.register(EventType.POC_SHIFT, my_handler)
        events.emit(EventType.POC_SHIFT, old_poc=1.10, new_poc=1.11)
    """

    def __init__(self, enabled: bool = True) -> None:
        self._enabled = enabled
        self._listeners: Dict[EventType, List[Callable]] = {
            et: [] for et in EventType
        }

    def register(self, event_type: EventType, callback: Callable) -> None:
        """Register a callback for an event type.

        Args:
            event_type: The event to listen for.
            callback: Function to call when the event fires.
                      Receives keyword arguments specific to the event.
        """
        self._listeners[event_type].append(callback)

    def unregister(self, event_type: EventType, callback: Callable) -> None:
        """Remove a callback registration."""
        try:
            self._listeners[event_type].remove(callback)
        except ValueError:
            pass

    def emit(self, event_type: EventType, **kwargs: Any) -> None:
        """Fire an event, invoking all registered callbacks.

        Args:
            event_type: The event to fire.
            **kwargs: Event-specific data passed to callbacks.
        """
        if not self._enabled:
            return

        for callback in self._listeners[event_type]:
            try:
                callback(**kwargs)
            except Exception:
                pass  # Callbacks must not crash the engine

    def clear(self) -> None:
        """Remove all registered callbacks."""
        for et in EventType:
            self._listeners[et].clear()
