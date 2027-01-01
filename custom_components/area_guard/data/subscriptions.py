
"""Shared state subscriptions for AreaGuard."""

import inspect
import logging
from collections.abc import Awaitable, Callable, Iterable

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

_LOGGER = logging.getLogger(__name__)

StateChangeCallback = Callable[
    [Event],
    Awaitable[None] | None,
]

UnsubscribeCallback = Callable[[], None]


class StateSubscriptionManager:
    """Manage shared Home Assistant state change subscriptions."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the subscription manager."""
        self.hass = hass

        self._subscribers: dict[
            str,
            dict[object, StateChangeCallback],
        ] = {}

        self._unsub_state_listener: UnsubscribeCallback | None = None
        self._tracked_entity_ids: frozenset[str] = frozenset()

        self._is_setup = False

    async def async_setup(self) -> None:
        """Initialize the subscription manager."""

        if self._is_setup:
            return

        self._is_setup = True

    async def async_unload(self) -> None:
        """Remove all state subscriptions and release resources."""

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

        self._tracked_entity_ids = frozenset()
        self._subscribers.clear()
        self._is_setup = False

    @callback
    def subscribe(
        self,
        entity_ids: Iterable[str],
        listener: StateChangeCallback,
    ) -> UnsubscribeCallback:
        """Subscribe to state changes for multiple entities.

        Multiple subscribers can observe the same entity.
        Home Assistant only receives one shared subscription for
        each unique entity ID.
        """

        if not self._is_setup:
            raise RuntimeError(
                "State subscription manager has not been set up"
            )

        normalized_entity_ids = frozenset(entity_ids)

        if not normalized_entity_ids:
            return lambda: None

        subscription_id = object()

        for entity_id in normalized_entity_ids:
            self._subscribers.setdefault(
                entity_id,
                {},
            )[subscription_id] = listener

        self._refresh_state_listener()

        @callback
        def unsubscribe() -> None:
            """Remove this subscription."""

            for entity_id in normalized_entity_ids:
                subscribers = self._subscribers.get(entity_id)

                if subscribers is None:
                    continue

                subscribers.pop(subscription_id, None)

                if not subscribers:
                    self._subscribers.pop(entity_id, None)

            self._refresh_state_listener()

        return unsubscribe

    @callback
    def _refresh_state_listener(self) -> None:
        """Update the shared Home Assistant state listener."""

        desired_entity_ids = frozenset(self._subscribers)

        if desired_entity_ids == self._tracked_entity_ids:
            return

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

        self._tracked_entity_ids = frozenset()

        if not desired_entity_ids:
            return

        self._unsub_state_listener = async_track_state_change_event(
            self.hass,
            sorted(desired_entity_ids),
            self._async_state_changed,
        )

        self._tracked_entity_ids = desired_entity_ids

    async def _async_state_changed(self, event: Event) -> None:
        """Forward a state change to all interested subscribers."""

        entity_id = event.data.get("entity_id")

        if not isinstance(entity_id, str):
            return

        subscribers = tuple(
            self._subscribers.get(entity_id, {}).values()
        )

        for listener in subscribers:
            try:
                result = listener(event)

                if inspect.isawaitable(result):
                    await result

            except Exception:
                _LOGGER.exception(
                    "AreaGuard state subscriber failed for %s",
                    entity_id,
                )
