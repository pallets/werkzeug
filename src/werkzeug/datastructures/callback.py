from __future__ import annotations

import collections.abc as cabc
import typing as t

from .._internal import _missing

K = t.TypeVar("K")
V = t.TypeVar("V")
T = t.TypeVar("T")


class CallbackDict(dict[K, V]):
    """A dict that calls a function every time it is mutated.

    :param initial: Initial data.
    :param on_update: A function to call every time this dict is mutated. The
        dict is passed as the first argument.

    .. versionchanged:: 3.2
        Moved from ``structures`` to ``callback`` module.
    """

    def __init__(
        self: t.Self,
        initial: cabc.Mapping[K, V] | cabc.Iterable[tuple[K, V]] | None = None,
        /,
        on_update: cabc.Callable[[t.Self], None] | None = None,
    ) -> None:
        if initial is None:
            super().__init__()
        else:
            super().__init__(initial)

        self.on_update = on_update

    @property
    def _on_update(self) -> cabc.Callable[[t.Self], None] | None:
        # compatibility with header datastructures
        return self.on_update

    @_on_update.setter
    def _on_update(self, value: cabc.Callable[[t.Self], None] | None) -> None:
        self.on_update = value

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {super().__repr__()}>"

    def _trigger_on_update(self: t.Self) -> None:
        if self.on_update is not None:
            self.on_update(self)

    def setdefault(
        self,
        key: K,
        default: V = None,  # type: ignore[assignment]
        /,
    ) -> V:
        modified = key not in self
        rv = super().setdefault(key, default)

        if modified:
            self._trigger_on_update()

        return rv

    @t.overload
    def pop(self, key: K, /) -> V: ...
    @t.overload
    def pop(self, key: K, default: V, /) -> V: ...
    @t.overload
    def pop(self, key: K, default: T, /) -> T: ...
    def pop(
        self: t.Self,
        key: K,
        default: V | T = _missing,  # type: ignore[assignment]
        /,
    ) -> V | T:
        modified = key in self

        if default is _missing:
            rv: V | T = super().pop(key)
        else:
            rv = super().pop(key, default)

        if modified:
            self._trigger_on_update()

        return rv

    def __setitem__(self, key: K, value: V) -> None:
        super().__setitem__(key, value)
        self._trigger_on_update()

    def __delitem__(self, key: K) -> None:
        super().__delitem__(key)
        self._trigger_on_update()

    def clear(self) -> None:
        super().clear()
        self._trigger_on_update()

    def popitem(self) -> tuple[K, V]:
        rv = super().popitem()
        self._trigger_on_update()
        return rv

    def update(  # type: ignore[override]
        self,
        arg: cabc.Mapping[K, V] | cabc.Iterable[tuple[K, V]] | None = None,
        /,
        **kwargs: V,
    ) -> None:
        if arg is None:
            super().update(**kwargs)  # type: ignore[call-overload]
        else:
            super().update(arg, **kwargs)

        self._trigger_on_update()

    def __ior__(  # type: ignore[override, misc]
        self, other: cabc.Mapping[K, V] | cabc.Iterable[tuple[K, V]]
    ) -> t.Self:
        rv = super().__ior__(other)
        self._trigger_on_update()
        return rv
