from __future__ import annotations

import abc
import collections.abc as cabc
import typing as t
from copy import deepcopy

from .._internal import _missing
from ..exceptions import BadRequestKeyError

K = t.TypeVar("K")
V = t.TypeVar("V")
T = t.TypeVar("T")


class MultiMapping(cabc.Mapping[K, V]):
    """The read-only API of :class:`MultiDict`. Use for type checking and
    ``isinstance`` instead of using ``MultiDict`` directly.

    .. versionadded:: 3.2
    """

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
    """The read and write API of :class:`MultiDict`. Use for type checking and
    ``isinstance`` instead of using ``MultiDict`` directly.

    .. versionadded:: 3.2
    """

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
        /,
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


def iter_multi_items(
    mapping: (
        cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
        | cabc.Iterable[tuple[K, V]]
    ),
) -> cabc.Iterator[tuple[K, V]]:
    """Yield ``(key, value)`` items from a mapping or iterable, allowing
    multiple items for the same key.

    :param mapping: A ``MultiMapping``, or a ``Mapping`` where each key can have
        a single or multiple values, or an iterable of ``(key, value)`` items.

    .. versionchanged:: 3.2
        Moved from ``structures`` to ``multi`` module.
    """
    if isinstance(mapping, MultiMapping):
        yield from mapping.items(multi=True)
    elif isinstance(mapping, cabc.Mapping):
        for key, value in mapping.items():
            if isinstance(value, (list, tuple, set)):
                for v in value:
                    yield key, v
            else:
                yield key, value
    else:
        yield from mapping


class _CompatMeta(abc.ABCMeta):
    def __instancecheck__(self, instance: t.Any, /) -> bool:
        if isinstance(instance, CombinedMultiDict):
            import warnings

            warnings.warn(
                "'CombinedMultiDict' is no longer a subclass of 'MultiDict'. Use"
                " 'isinstance(d, MultiMapping)' instead of 'isinstance(d, MultiDict)'."
                " This compatibility will be removed in Werkzeug 4.0.",
                DeprecationWarning,
                stacklevel=2,
            )
            return True

        return super().__instancecheck__(instance)


class MultiDict(dict[K, V], MutableMultiMapping[K, V], metaclass=_CompatMeta):
    """A :class:`dict` that stores a list of values for each key. The ``dict``
    API will return the first value for each key. Additional ``list`` methods
    allow working with the list of values.

    This is useful for HTML form data and HTTP cookies, which can provide
    multiple values for the same key. Any ``KeyError`` is replaced with
    :exc:`.BadRequestKeyError`, which can be returned as a 400 error
    indicating the client didn't provide the expected data.

    For type checking and ``isinstance``, use :class:`MultiMapping` (read) and
    :class:`MutableMultiMapping` (read and write).

    :param mapping: The initial data. A ``MultiMapping``, or a ``Mapping`` where
        each key can have a single or multiple values, or an iterable of
        ``(key, value)`` items.

    .. versionchanged:: 3.2
        Moved from ``structures`` to ``multi`` module.

        Inherits ``MultiMapping`` and ``MutableMultiMapping``.

    .. versionchanged:: 3.1
        Implement ``|`` and ``|=`` operators.

    .. versionchanged:: 0.3
        Replaces ``KeyError`` with ``BadRequestKeyError``.

    .. versionchanged:: 0.2
        Accepts a ``dict`` of initial data.
    """

    def __init__(
        self,
        mapping: (
            cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
            | cabc.Iterable[tuple[K, V]]
            | None
        ) = None,
    ) -> None:
        if mapping is None:
            super().__init__()
        elif isinstance(mapping, MultiMapping):
            super().__init__(mapping.lists())  # type: ignore[arg-type]
        elif isinstance(mapping, cabc.Mapping):
            tmp = {}

            for key, value in mapping.items():
                if isinstance(value, (list, tuple, set)):
                    if not value:
                        continue

                    tmp[key] = [*value]
                else:
                    tmp[key] = [value]

            super().__init__(tmp)  # type: ignore[arg-type]
        else:
            tmp = {}

            for key, value in mapping:
                if key not in tmp:
                    tmp[key] = [value]
                else:
                    tmp[key].append(value)

            super().__init__(tmp)  # type: ignore[arg-type]

    def __getstate__(self) -> t.Any:
        return dict(super().items())

    def __setstate__(self, value: t.Any) -> None:
        super().clear()
        super().update(value)  # type: ignore[safe-super]

    def __iter__(self) -> cabc.Iterator[K]:
        # https://github.com/python/cpython/issues/87412
        # If __iter__ is not overridden, Python uses a fast path for dict(md),
        # taking the data directly and getting lists of values, rather than
        # calling __getitem__ and getting only the first value.
        return super().__iter__()

    def __getitem__(self, key: K) -> V:
        """Return the first value for a key.

        :param key: The key to get.
        :raise .BadRequestKeyError: If the key does not exist.
        """
        try:
            return super().__getitem__(key)[0]  # type: ignore[no-any-return,index]
        except (KeyError, IndexError):
            raise BadRequestKeyError(key) from None

    def __setitem__(self, key: K, value: V) -> None:
        """Set a value for a key, clearing existing values.

        :param key: The key to set.
        :param value: The value to set.
        """
        super().__setitem__(key, [value])  # type: ignore[assignment]

    def add(self, key: K, value: V) -> None:
        """Append a value to the list of values for a key.

        :param key: The key to append to.
        :param value: The value to append.

        .. versionadded:: 0.6
        """
        if key in self:
            super().__getitem__(key).append(value)  # type: ignore[attr-defined]
        else:
            self[key] = value

    @t.overload  # type: ignore[override]
    def get(self, key: K, /) -> V | None: ...
    @t.overload
    def get(self, key: K, default: V, /) -> V: ...
    @t.overload
    def get(self, key: K, default: T, /) -> V | T: ...
    @t.overload
    def get(self, key: K, /, *, type: cabc.Callable[[V], T]) -> T | None: ...
    @t.overload
    def get(self, key: K, default: T, /, *, type: cabc.Callable[[V], T]) -> T: ...
    def get(
        self,
        key: K,
        default: V | T | None = None,
        type: cabc.Callable[[V], T] | None = None,
    ) -> V | T | None:
        """Get the first value for a key, or a default if it's not set.

        :param key: The key to get.
        :param default: The value to return if the key is not set.
        :param type: Convert the value using this function. If it raises a
            ``ValueError`` or ``TypeError``, return ``default``.

        .. versionchanged:: 3.0.2
           Returns the default value on ``TypeError``.
        """
        try:
            rv = self[key]
        except KeyError:
            return default

        if type is None:
            return rv

        try:
            return type(rv)
        except (ValueError, TypeError):
            return default

    @t.overload
    def getlist(self, key: K, /, *, type: None = None) -> list[V]: ...
    @t.overload
    def getlist(self, key: K, /, *, type: cabc.Callable[[V], T]) -> list[T]: ...
    def getlist(
        self, key: K, type: cabc.Callable[[V], T] | None = None
    ) -> list[V] | list[T]:
        """Get the list of values for a key, empty if it's not set.

        The list is a copy, modifying it does not modify the dict.

        :param key: The key to get.
        :param type: Convert each value using this function. If it raises a
            ``ValueError`` or ``TypeError``, that value is omitted.

        .. versionchanged:: 3.1
            Catches ``TypeError`` in addition to ``ValueError``.
        """
        try:
            rv: list[V] = super().__getitem__(key)  # type: ignore[assignment]
        except KeyError:
            return []

        if type is None:
            return list(rv)

        result = []

        for item in rv:
            try:
                result.append(type(item))
            except (ValueError, TypeError):
                pass

        return result

    def setlist(self, key: K, values: cabc.Iterable[V]) -> None:
        """Set a list of values for a key, replacing existing values.

        If the list is empty, the key is removed.

        The list is copied, modifying it does not modify the dict.

        :param key: The key to set.
        :param values: The values to convert to a list and set.
        """
        values = list(values)

        if not values:
            super().pop(key, None)
        else:
            super().__setitem__(key, values)  # type: ignore[assignment]

    @t.overload
    def setdefault(self, key: K) -> None: ...
    @t.overload
    def setdefault(self, key: K, default: V) -> V: ...
    def setdefault(self, key: K, default: V | None = None) -> V | None:
        """Get the first value for a key, setting a default if it's not set.

        :param key: The key to get.
        :param default: The value to set if the key is not set.
        """
        if key not in self:
            self[key] = default  # type: ignore[assignment]

        return self[key]

    def setlistdefault(
        self, key: K, default: cabc.Iterable[V] | None = None
    ) -> list[V]:
        """Get the list of values for a key, setting a default if it's not set.

        The default is copied, modifying it does not modify the dict.

        The returned list is not a copy, it can be modified to modify the dict.
        Ensure that the list contains at least one value.

        :param key: The key to get.
        :param default: The values to set if the key is not set. Defaults to an
            empty list.
        """
        if key not in self:
            super().__setitem__(key, list(default or ()))  # type: ignore[assignment]

        return super().__getitem__(key)  # type: ignore[return-value]

    def items(self, multi: bool = False) -> cabc.Iterable[tuple[K, V]]:  # type: ignore[override]
        """Yield ``(key, value)`` items.

        :param multi: Yield an item for every value of each key, rather than
            only the first value.
        """
        values: list[V]

        for key, values in super().items():  # type: ignore[assignment]
            if multi:
                for value in values:
                    yield key, value
            else:
                yield key, values[0]

    def lists(self) -> cabc.Iterable[tuple[K, list[V]]]:
        """Yield ``(key, values)`` items, one item per key with a list of
        values.

        The lists are copies, modifying them does not modify the dict.
        """
        values: list[V]

        for key, values in super().items():  # type: ignore[assignment]
            yield key, values[:]

    def values(self) -> cabc.Iterable[V]:  # type: ignore[override]
        """Yield the first value for each key."""
        values: list[V]

        for values in super().values():  # type: ignore[assignment]
            yield values[0]

    def listvalues(self) -> cabc.Iterable[list[V]]:
        """Yield the list of values for each key.

        The lists are copies, modifying them does not modify the dict.
        """
        values: list[V]

        for values in super().values():  # type: ignore[assignment]
            yield values[:]

    def copy(self) -> t.Self:
        """Return a shallow copy of the data. Modifying the copy's keys or lists
        will not modify the original. However, the values refer to the same
        objects, which may be mutable.
        """
        return self.__copy__()

    def deepcopy(self, memo: t.Any = None) -> t.Self:
        """Return a deep copy of the data. Like :meth:`copy`, but the values are
        also copied.

        .. deprecated:: 3.2
            Will be removed in Werkzeug 4.0. Use ``copy.deepcopy`` instead.
        """
        import warnings

        warnings.warn(
            "The 'MultiDict.deepcopy' method is deprecated and will be removed in"
            " Werkzeug 4.0. Use 'copy.deepcopy' instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.__deepcopy__(memo=memo)

    @t.overload
    def to_dict(self, flat: t.Literal[True] = ...) -> dict[K, V]: ...
    @t.overload
    def to_dict(self, flat: t.Literal[False]) -> dict[K, list[V]]: ...
    def to_dict(self, flat: bool = True) -> dict[K, V] | dict[K, list[V]]:
        """Convert the data to a plain ``dict``.

        :param flat: Use the first value for each key. If ``False``, use a copy
            of the list of values for each key.
        """
        if flat:
            return dict(self.items())

        return dict(self.lists())

    @t.overload  # type: ignore[override]
    def update(
        self, other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]], /
    ) -> None: ...
    @t.overload
    def update(
        self: MultiDict[str, V],
        other: cabc.Mapping[str, V | list[V] | tuple[V, ...] | set[V]],
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    @t.overload
    def update(self, other: cabc.Iterable[tuple[K, V]], /) -> None: ...
    @t.overload
    def update(
        self: MultiDict[str, V],
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    @t.overload
    def update(
        self: MultiDict[str, V],
        other: cabc.Iterable[tuple[str, V]],
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None: ...
    def update(  # type: ignore[misc]
        self,
        mapping: (
            cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
            | cabc.Iterable[tuple[K, V]]
        ) = (),
        /,
        **kwargs: V | list[V] | tuple[V, ...] | set[V],
    ) -> None:
        """Update keys with additional values. Unlike, ``dict``, keys are not
        replaced, instead the list of values is extended.

        :param mapping: The additional data. A ``MultiMapping``, or a
            ``Mapping`` where each key can have a single or multiple values, or
            an iterable of ``(key, value)`` items.
        :param kwargs: Additional data as keyword arguments, applied after
            ``mapping``. This should only be used when the dict's keys are
            strings.

        .. versionchanged:: 3.2
            Support ``**kwargs``.
        """
        for key, value in iter_multi_items(mapping):
            self.add(key, value)

        for key, value in iter_multi_items(kwargs):  # type: ignore[assignment]
            self.add(key, value)

    def __or__(  # type: ignore[override]
        self, other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
    ) -> t.Self:
        """Create a new instance by combining this and another.

        :param other: The other data to combine. A ``MultiMapping``, or a
        ``Mapping`` where each key can have a single or multiple values.
        """
        if not isinstance(other, cabc.Mapping):
            return NotImplemented

        rv = self.copy()
        rv.update(other)
        return rv

    def __ior__(  # type: ignore[override]
        self,
        other: (
            cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]]
            | cabc.Iterable[tuple[K, V]]
        ),
    ) -> t.Self:
        """Update keys with additional values. Equivalent to :meth:`update`.

        :param other: The additional data. A ``MultiMapping``, or a ``Mapping``
            where each key can have a single or multiple values, or an iterable
            of ``(key, value)`` items.
        """
        if not isinstance(other, (cabc.Mapping, cabc.Iterable)):
            return NotImplemented

        self.update(other)
        return self

    @t.overload
    def pop(self, key: K) -> V: ...
    @t.overload
    def pop(self, key: K, default: V) -> V: ...
    @t.overload
    def pop(self, key: K, default: T) -> V | T: ...
    def pop(
        self,
        key: K,
        default: V | T = _missing,  # type: ignore[assignment]
    ) -> V | T:
        """Get the first value for a key, and remove the key.

        :param key: The key to get and remove.
        :param default: The value to return if the key is not set.
        :raise .BadRequestKeyError: If the key is not set and ``default`` is not
            given.
        """
        try:
            return super().pop(key)[0]  # type: ignore[no-any-return,index]
        except (KeyError, IndexError):
            if default is not _missing:
                return default

            raise BadRequestKeyError(key) from None

    def popitem(self) -> tuple[K, V]:
        """Get a key and its first value, and remove the key.

        :return: ``(key, value)``
        :raise .BadRequestKeyError: If the dict is empty.
        """
        try:
            key, values = super().popitem()
            return key, values[0]  # type: ignore[index]
        except (KeyError, IndexError) as e:
            raise BadRequestKeyError(e.args[0]) from None

    def poplist(self, key: K) -> list[V]:
        """Get the list of values for a key, and remove the key. The list is
        empty if the key is not set.

        :param key: The key to get and remove.

        .. versionchanged:: 0.5
            Return an empty list instead of a ``KeyError``.
        """
        return super().pop(key, [])  # type: ignore[return-value]

    def popitemlist(self) -> tuple[K, list[V]]:
        """Get a key and its list of values, and remove the key.

        :return: ``(key, values)``
        :raise .BadRequestKeyError: If the dict is empty.
        """
        try:
            return super().popitem()  # type: ignore[return-value]
        except KeyError as e:
            raise BadRequestKeyError(e.args[0]) from None

    def __copy__(self) -> t.Self:
        return self.__class__(self)

    def __deepcopy__(self, memo: t.Any) -> t.Self:
        return self.__class__(deepcopy(dict(super().items()), memo))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({list(self.items(multi=True))!r})"


class CombinedMultiDict(MultiMapping[K, V]):
    """A combined read-only view of multiple multidicts. The lists from
    each dict are concatenated.

    >>> from werkzeug.datastructures import MultiDict
    >>> from werkzeug.datastructures import CombinedMultiDict
    >>> get = MultiDict([('a', 1)])
    >>> post = MultiDict([('a', 2), ('b', 1)])
    >>> values = CombinedMultiDict([get, post])
    >>> values["a"]
    1
    >>> values["b"]
    1
    >>> values.getlist("a")
    [1, 2]

    .. versionchanged:: 3.2
        Moved from ``structures`` to ``multi`` module.

        Inherits ``MultiMapping`` instead of ``MultiDict``. Compatibility with
        ``isinstance(d, MultiDict)`` is deprecated and will be removed in
        Werkzeug 4.0.
    """

    def __reduce__(self) -> t.Any:
        return type(self), (self.dicts,)

    def __init__(self, dicts: cabc.Iterable[MultiMapping[K, V]] | None = None) -> None:
        self.dicts: list[MultiMapping[K, V]] = list(dicts or ())

    def __getitem__(self, key: K) -> V:
        for d in self.dicts:
            if key in d:
                return d[key]

        raise BadRequestKeyError(key)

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
    def get(
        self,
        key: K,
        default: V | T | None = None,
        type: cabc.Callable[[V], T] | None = None,
    ) -> V | T | None:
        for d in self.dicts:
            if key in d:
                if type is None:
                    return d[key]

                try:
                    return type(d[key])
                except (ValueError, TypeError):
                    continue

        return default

    @t.overload
    def getlist(self, key: K, /, *, type: None = None) -> list[V]: ...
    @t.overload
    def getlist(self, key: K, /, *, type: t.Callable[[V], T]) -> list[T]: ...
    def getlist(
        self, key: K, type: cabc.Callable[[V], T] | None = None
    ) -> list[V] | list[T]:
        rv: list[t.Any] = []

        for d in self.dicts:
            rv.extend(d.getlist(key, type=type))

        return rv

    def _keys_impl(self) -> set[K]:
        # This function exists so __len__ can be implemented more efficiently,
        # saving one list creation from an iterator.
        return set(k for d in self.dicts for k in d)

    def keys(self) -> cabc.Iterable[K]:  # type: ignore[override]
        return self._keys_impl()

    def __iter__(self) -> cabc.Iterator[K]:
        return iter(self._keys_impl())

    def items(self, multi: bool = False) -> cabc.Iterable[tuple[K, V]]:  # type: ignore[override]
        found = set()

        for d in self.dicts:
            for key, value in d.items(multi=multi):
                if multi:
                    yield key, value
                elif key not in found:
                    found.add(key)
                    yield key, value

    def values(self) -> cabc.Iterable[V]:  # type: ignore[override]
        for _, value in self.items():
            yield value

    def lists(self) -> cabc.Iterable[tuple[K, list[V]]]:
        rv: dict[K, list[V]] = {}

        for d in self.dicts:
            for key, values in d.lists():
                rv.setdefault(key, []).extend(values)

        return rv.items()

    def listvalues(self) -> cabc.Iterable[list[V]]:
        return (x[1] for x in self.lists())

    def copy(self) -> MultiDict[K, V]:  # type: ignore[override]
        """Create a :class:`MultiDict` from the combined data. The copy will not
        reflect further changes to the combined dicts. However, the values refer
        to the same objects, which may be mutable.

        .. versionchanged:: 0.15
            Return a mutable ``MultiDict``.
        """
        return MultiDict(self)

    def __len__(self) -> int:
        return len(self._keys_impl())

    def __contains__(self, key: K) -> bool:  # type: ignore[override]
        return any(key in d for d in self.dicts)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.dicts!r})"

    @t.overload
    def to_dict(self, *, flat: t.Literal[True] = True) -> dict[K, V]: ...
    @t.overload
    def to_dict(self, *, flat: t.Literal[False]) -> dict[K, list[V]]: ...
    def to_dict(self, flat: bool = True) -> dict[K, V] | dict[K, list[V]]:
        if flat:
            return dict(self.items())

        return dict(self.lists())

    def __or__(  # type: ignore[override]
        self, other: cabc.Mapping[K, V | list[V] | tuple[V, ...] | set[V]], /
    ) -> MultiDict[K, V]:
        if not isinstance(other, cabc.Mapping):
            return NotImplemented

        rv = self.copy()
        rv.update(other)
        return rv
