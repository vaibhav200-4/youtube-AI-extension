"""Thread-safe, bounded in-memory caches."""
from collections import OrderedDict
from threading import RLock
from typing import Generic, TypeVar

Key = TypeVar("Key")
Value = TypeVar("Value")

class LruCache(Generic[Key, Value]):
    """Small thread-safe LRU cache for expensive, process-local objects.

    Args:
        max_size: Maximum number of cached objects.
    """
    def __init__(self, max_size: int) -> None:
        self._items: OrderedDict[Key, Value] = OrderedDict()
        self._max_size = max_size
        self._lock = RLock()

    def get(self, key: Key) -> Value | None:
        """Return and mark a cached item as recently used.

        Args:
            key: Cache lookup key.

        Returns:
            The cached value, or ``None`` when absent.
        """
        with self._lock:
            value = self._items.get(key)
            if value is not None:
                self._items.move_to_end(key)
            return value

    def put(self, key: Key, value: Value) -> None:
        """Store an item and evict the least-recently-used item if needed."""
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._max_size:
                self._items.popitem(last=False)
