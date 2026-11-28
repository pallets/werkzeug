from __future__ import annotations

import abc
import collections.abc as cabc
import typing as t

K = t.TypeVar("K")
V = t.TypeVar("V")
T = t.TypeVar("T")


class MultiMapping(cabc.Mapping[K, V]):
    @t.overload
    def get(self, key: K, /) -> V | None: ...
    @t.overload
    def get(self, key: K, default: V, /) -> V: ...
    @t.overload
    def get(self, key: K, default: T, /) -> V | T: ...
    @t.overload
    def get(self, key: K, /, *, type: t.Callable[[V], T]) -> T | None: ...
    @t.overload
    def get(self, key: K, default: T, /, *, type: t.Callable[[V], T]) -> T: ...
    @abc.abstractmethod
    def get(
        self,
        key: K,
        default: V | T | None = None,
        /,
        *,
        type: t.Callable[[V], T] | None = None,
    ) -> V | T | None: ...

    @t.overload
    def getlist(self, key: K, /, *, type: None = None) -> list[V]: ...
    @t.overload
    def getlist(self, key: K, /, *, type: t.Callable[[V], T]) -> list[T]: ...
    @abc.abstractmethod
    def getlist(
        self, key: K, /, *, type: t.Callable[[V], T] | None = None
    ) -> list[V] | list[T]: ...

    @abc.abstractmethod
    def listvalues(self) -> cabc.Iterable[list[V]]: ...

    @abc.abstractmethod
    def items(self, *, multi: bool = False) -> cabc.Iterable[tuple[K, V]]: ...  # type: ignore[override]

    @abc.abstractmethod
    def lists(self) -> cabc.Iterable[tuple[K, list[V]]]: ...

    @t.overload
    def to_dict(self, *, flat: t.Literal[True] = True) -> dict[K, V]: ...
    @t.overload
    def to_dict(self, *, flat: t.Literal[False]) -> dict[K, list[V]]: ...
    @abc.abstractmethod
    def to_dict(self, *, flat: bool = True) -> dict[K, V] | dict[K, list[V]]: ...

    @abc.abstractmethod
    def copy(self) -> t.Self: ...

    @abc.abstractmethod
    def __or__(
        self, other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]], /
    ) -> t.Self: ...


class MutableMultiMapping(cabc.MutableMapping[K, V], MultiMapping[K, V]):
    @abc.abstractmethod
    def add(self, key: K, value: V, /) -> None: ...

    @abc.abstractmethod
    def setlist(self, key: K, values: cabc.Iterable[V], /) -> None: ...

    @abc.abstractmethod
    def setlistdefault(
        self, key: K, default: cabc.Iterable[V] | None = None, /
    ) -> list[V]: ...

    @t.overload  # type: ignore[override]
    def update(
        self, other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]], /
    ) -> None: ...
    @t.overload
    def update(
        self: MutableMultiMapping[str, V],
        other: cabc.Mapping[str, V | list[V] | tuple[V, ...] | set[V]],
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    @t.overload
    def update(self, other: cabc.Iterable[tuple[K, V]], /) -> None: ...
    @t.overload
    def update(
        self: MutableMultiMapping[str, V],
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    @t.overload
    def update(
        self: MutableMultiMapping[str, V],
        other: cabc.Iterable[tuple[str, V]],
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    @abc.abstractmethod  # type: ignore[misc]
    def update(
        self,
        other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
        | cabc.Iterable[tuple[K, V]] = (),
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...

    @abc.abstractmethod
    def poplist(self, key: K, /) -> list[V]: ...

    @abc.abstractmethod
    def popitemlist(self) -> tuple[K, list[V]]: ...

    @abc.abstractmethod
    def __ior__(
        self,
        other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
        | cabc.Iterable[tuple[K, V]],
        /,
    ) -> t.Self: ...
