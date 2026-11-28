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
    """Iterates over the items of a mapping yielding keys and values
    without dropping any from more complex structures.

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
    """A :class:`MultiDict` is a dictionary subclass customized to deal with
    multiple values for the same key which is for example used by the parsing
    functions in the wrappers.  This is necessary because some HTML form
    elements pass multiple values for the same key.

    :class:`MultiDict` implements all standard dictionary methods.
    Internally, it saves all values for a key as a list, but the standard dict
    access methods will only return the first value for a key. If you want to
    gain access to the other values, too, you have to use the `list` methods as
    explained below.

    Basic Usage:

    >>> d = MultiDict([('a', 'b'), ('a', 'c')])
    >>> d
    MultiDict([('a', 'b'), ('a', 'c')])
    >>> d['a']
    'b'
    >>> d.getlist('a')
    ['b', 'c']
    >>> 'a' in d
    True

    It behaves like a normal dict thus all dict functions will only return the
    first value when multiple values for one key are found.

    From Werkzeug 0.3 onwards, the `KeyError` raised by this class is also a
    subclass of the :exc:`~exceptions.BadRequest` HTTP exception and will
    render a page for a ``400 BAD REQUEST`` if caught in a catch-all for HTTP
    exceptions.

    A :class:`MultiDict` can be constructed from an iterable of
    ``(key, value)`` tuples, a dict, a :class:`MultiDict` or from Werkzeug 0.2
    onwards some keyword parameters.

    :param mapping: the initial value for the :class:`MultiDict`.  Either a
                    regular dict, an iterable of ``(key, value)`` tuples
                    or `None`.

    .. versionchanged:: 3.2
        Moved from ``structures`` to ``multi`` module.

    .. versionchanged:: 3.1
        Implement ``|`` and ``|=`` operators.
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
        """Return the first data value for this key;
        raises KeyError if not found.

        :param key: The key to be looked up.
        :raise KeyError: if the key does not exist.
        """

        if key in self:
            lst = super().__getitem__(key)
            if len(lst) > 0:  # type: ignore[arg-type]
                return lst[0]  # type: ignore[index,no-any-return]
        raise BadRequestKeyError(key)

    def __setitem__(self, key: K, value: V) -> None:
        """Like :meth:`add` but removes an existing key first.

        :param key: the key for the value.
        :param value: the value to set.
        """
        super().__setitem__(key, [value])  # type: ignore[assignment]

    def add(self, key: K, value: V) -> None:
        """Adds a new value for the key.

        .. versionadded:: 0.6

        :param key: the key for the value.
        :param value: the value to add.
        """
        super().setdefault(key, []).append(value)  # type: ignore[arg-type,attr-defined]

    @t.overload  # type: ignore[override]
    def get(self, key: K) -> V | None: ...
    @t.overload
    def get(self, key: K, default: V) -> V: ...
    @t.overload
    def get(self, key: K, default: T) -> V | T: ...
    @t.overload
    def get(self, key: str, type: cabc.Callable[[V], T]) -> T | None: ...
    @t.overload
    def get(self, key: str, default: T, type: cabc.Callable[[V], T]) -> T: ...
    def get(  # type: ignore[misc]
        self,
        key: K,
        default: V | T | None = None,
        type: cabc.Callable[[V], T] | None = None,
    ) -> V | T | None:
        """Get the first value for the key, or a default if it's not set.

        :param key: The key to get.
        :param default: The value to return if the key is not set.
        :param type: Convert the value using this function. If it raises a
            ``TypeError`` or ``ValueError``, return ``default``.

        .. versionchanged:: 3.0.2
           Returns the default value on :exc:`TypeError`, too.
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
    def getlist(self, key: K, type: None = None) -> list[V]: ...
    @t.overload
    def getlist(self, key: K, type: cabc.Callable[[V], T]) -> list[T]: ...
    def getlist(
        self, key: K, type: cabc.Callable[[V], T] | None = None
    ) -> list[V] | list[T]:
        """Return the list of items for a given key. If that key is not in the
        `MultiDict`, the return value will be an empty list.  Just like `get`,
        `getlist` accepts a `type` parameter.  All items will be converted
        with the callable defined there.

        :param key: The key to be looked up.
        :param type: Callable to convert each value. If a ``ValueError`` or
            ``TypeError`` is raised, the value is omitted.
        :return: a :class:`list` of all the values for the key.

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

    def setlist(self, key: K, new_list: cabc.Iterable[V]) -> None:
        """Remove the old values for a key and add new ones.  Note that the list
        you pass the values in will be shallow-copied before it is inserted in
        the dictionary.

        >>> d = MultiDict()
        >>> d.setlist('foo', ['1', '2'])
        >>> d['foo']
        '1'
        >>> d.getlist('foo')
        ['1', '2']

        :param key: The key for which the values are set.
        :param new_list: An iterable with the new values for the key.  Old values
                         are removed first.
        """
        super().__setitem__(key, list(new_list))  # type: ignore[assignment]

    @t.overload
    def setdefault(self, key: K) -> None: ...
    @t.overload
    def setdefault(self, key: K, default: V) -> V: ...
    def setdefault(self, key: K, default: V | None = None) -> V | None:
        """Returns the value for the key if it is in the dict, otherwise it
        returns `default` and sets that value for `key`.

        :param key: The key to be looked up.
        :param default: The default value to be returned if the key is not
                        in the dict.  If not further specified it's `None`.
        """
        if key not in self:
            self[key] = default  # type: ignore[assignment]

        return self[key]

    def setlistdefault(
        self, key: K, default_list: cabc.Iterable[V] | None = None
    ) -> list[V]:
        """Like `setdefault` but sets multiple values.  The list returned
        is not a copy, but the list that is actually used internally.  This
        means that you can put new values into the dict by appending items
        to the list:

        >>> d = MultiDict({"foo": 1})
        >>> d.setlistdefault("foo").extend([2, 3])
        >>> d.getlist("foo")
        [1, 2, 3]

        :param key: The key to be looked up.
        :param default_list: An iterable of default values.  It is either copied
                             (in case it was a list) or converted into a list
                             before returned.
        :return: a :class:`list`
        """
        if key not in self:
            super().__setitem__(key, list(default_list or ()))  # type: ignore[assignment]

        return super().__getitem__(key)  # type: ignore[return-value]

    def items(self, multi: bool = False) -> cabc.Iterable[tuple[K, V]]:  # type: ignore[override]
        """Return an iterator of ``(key, value)`` pairs.

        :param multi: If set to `True` the iterator returned will have a pair
                      for each value of each key.  Otherwise it will only
                      contain pairs for the first value of each key.
        """
        values: list[V]

        for key, values in super().items():  # type: ignore[assignment]
            if multi:
                for value in values:
                    yield key, value
            else:
                yield key, values[0]

    def lists(self) -> cabc.Iterable[tuple[K, list[V]]]:
        """Return a iterator of ``(key, values)`` pairs, where values is the list
        of all values associated with the key."""
        values: list[V]

        for key, values in super().items():  # type: ignore[assignment]
            yield key, list(values)

    def values(self) -> cabc.Iterable[V]:  # type: ignore[override]
        """Returns an iterator of the first value on every key's value list."""
        values: list[V]

        for values in super().values():  # type: ignore[assignment]
            yield values[0]

    def listvalues(self) -> cabc.Iterable[list[V]]:
        """Return an iterator of all values associated with a key.  Zipping
        :meth:`keys` and this is the same as calling :meth:`lists`:

        >>> d = MultiDict({"foo": [1, 2, 3]})
        >>> zip(d.keys(), d.listvalues()) == d.lists()
        True
        """
        return super().values()  # type: ignore[return-value]

    def copy(self) -> t.Self:
        """Return a shallow copy of this object."""
        return self.__class__(self)

    def deepcopy(self, memo: t.Any = None) -> t.Self:
        """Return a deep copy of this object."""
        return self.__class__(deepcopy(self.to_dict(flat=False), memo))

    @t.overload
    def to_dict(self, flat: t.Literal[True] = ...) -> dict[K, V]: ...
    @t.overload
    def to_dict(self, flat: t.Literal[False]) -> dict[K, list[V]]: ...
    def to_dict(self, flat: bool = True) -> dict[K, V] | dict[K, list[V]]:
        """Return the contents as regular dict.  If `flat` is `True` the
        returned dict will only have the first item present, if `flat` is
        `False` all values will be returned as lists.

        :param flat: If set to `False` the dict returned will have lists
                     with all the values in it.  Otherwise it will only
                     contain the first value for each key.
        :return: a :class:`dict`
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
        """update() extends rather than replaces existing key lists:

        >>> a = MultiDict({'x': 1})
        >>> b = MultiDict({'x': 2, 'y': 3})
        >>> a.update(b)
        >>> a
        MultiDict([('y', 3), ('x', 1), ('x', 2)])

        If the value list for a key in ``other_dict`` is empty, no new values
        will be added to the dict and the key will not be created:

        >>> x = {'empty_list': []}
        >>> y = MultiDict()
        >>> y.update(x)
        >>> y
        MultiDict([])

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
        """Pop the first item for a list on the dict.  Afterwards the
        key is removed from the dict, so additional values are discarded:

        >>> d = MultiDict({"foo": [1, 2, 3]})
        >>> d.pop("foo")
        1
        >>> "foo" in d
        False

        :param key: the key to pop.
        :param default: if provided the value to return if the key was
                        not in the dictionary.
        """
        lst: list[V]

        try:
            lst = super().pop(key)  # type: ignore[assignment]

            if len(lst) == 0:
                raise BadRequestKeyError(key)

            return lst[0]
        except KeyError:
            if default is not _missing:
                return default

            raise BadRequestKeyError(key) from None

    def popitem(self) -> tuple[K, V]:
        """Pop an item from the dict."""
        item: tuple[K, list[V]]

        try:
            item = super().popitem()  # type: ignore[assignment]

            if len(item[1]) == 0:
                raise BadRequestKeyError(item[0])

            return item[0], item[1][0]
        except KeyError as e:
            raise BadRequestKeyError(e.args[0]) from None

    def poplist(self, key: K) -> list[V]:
        """Pop the list for a key from the dict.  If the key is not in the dict
        an empty list is returned.

        .. versionchanged:: 0.5
           If the key does no longer exist a list is returned instead of
           raising an error.
        """
        return super().pop(key, [])  # type: ignore[return-value]

    def popitemlist(self) -> tuple[K, list[V]]:
        """Pop a ``(key, list)`` tuple from the dict."""
        try:
            return super().popitem()  # type: ignore[return-value]
        except KeyError as e:
            raise BadRequestKeyError(e.args[0]) from None

    def __copy__(self) -> t.Self:
        return self.copy()

    def __deepcopy__(self, memo: t.Any) -> t.Self:
        return self.deepcopy(memo=memo)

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
    >>> values['a']
    1
    >>> values['b']
    1
    >>> values.getlist('b')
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
    def get(  # type: ignore[misc]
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
        """This function exists so __len__ can be implemented more efficiently,
        saving one list creation from an iterator.
        """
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
        """Return a shallow mutable copy of this object.

        This returns a :class:`MultiDict` representing the data at the
        time of copying. The copy will no longer reflect changes to the
        wrapped dicts.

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
