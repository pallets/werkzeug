from __future__ import annotations

import collections.abc as cabc
import typing as t

from .._internal import _missing
from .mixins import _ImmutableDictMixin
from .mixins import _ImmutableListMixin
from .mixins import _ImmutableMultiDictMixin
from .multi import MultiDict

K = t.TypeVar("K")
V = t.TypeVar("V")
T = t.TypeVar("T")


class _ImmutableList(_ImmutableListMixin, list[V]):  # type: ignore[misc]
    """An immutable :class:`list`.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``collections.abc.Sequence``
        instead.

    .. versionadded:: 0.5

    :private:
    """

    def __repr__(self) -> str:
        return f"{type(self).__name__}({list.__repr__(self)})"


class _TypeConversionDict(dict[K, V]):
    """Works like a regular dict but the :meth:`get` method can perform
    type conversions.  :class:`.MultiDict` and :class:`.CombinedMultiDict`
    are subclasses of this class and provide the same feature.

    .. versionadded:: 0.5
    """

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
        """Return the default value if the requested data doesn't exist.
        If `type` is provided and is a callable it should convert the value,
        return it or raise a :exc:`ValueError` if that is not possible.  In
        this case the function will return the default as if the value was not
        found:

        >>> d = TypeConversionDict(foo='42', bar='blub')
        >>> d.get('foo', type=int)
        42
        >>> d.get('bar', -1, type=int)
        -1

        :param key: The key to be looked up.
        :param default: The default value to be returned if the key can't
                        be looked up.  If not further specified `None` is
                        returned.
        :param type: A callable that is used to cast the value in the
                     :class:`.MultiDict`.  If a :exc:`ValueError` or a
                     :exc:`TypeError` is raised by this callable the default
                     value is returned.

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


class _ImmutableTypeConversionDict(  # type: ignore[misc]
    _ImmutableDictMixin[K, V], _TypeConversionDict[K, V]
):
    """Works like a :class:`TypeConversionDict` but does not support
    modifications.

    .. versionadded:: 0.5
    """

    def copy(self) -> _TypeConversionDict[K, V]:
        """Return a shallow mutable copy of this object.  Keep in mind that
        the standard library's :func:`copy` function is a no-op for this class
        like for any other python immutable type (eg: :class:`tuple`).
        """
        return _TypeConversionDict(self)

    def __copy__(self) -> t.Self:
        return self


class _ImmutableDict(_ImmutableDictMixin[K, V], dict[K, V]):  # type: ignore[misc]
    """An immutable :class:`dict`.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``collections.abc.Mapping``
        instead.

    .. versionadded:: 0.5
    """

    def __repr__(self) -> str:
        return f"{type(self).__name__}({dict.__repr__(self)})"

    def copy(self) -> dict[K, V]:
        """Return a shallow mutable copy of this object.  Keep in mind that
        the standard library's :func:`copy` function is a no-op for this class
        like for any other python immutable type (eg: :class:`tuple`).
        """
        return dict(self)

    def __copy__(self) -> t.Self:
        return self


class _ImmutableMultiDict(_ImmutableMultiDictMixin[K, V], MultiDict[K, V]):  # type: ignore[misc]
    """An immutable :class:`.MultiDict`.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``MultiMapping`` instead.

    .. versionadded:: 0.5
    """

    def copy(self) -> MultiDict[K, V]:  # type: ignore[override]
        """Return a shallow mutable copy of this object.  Keep in mind that
        the standard library's :func:`copy` function is a no-op for this class
        like for any other python immutable type (eg: :class:`tuple`).
        """
        return MultiDict(self)

    def __copy__(self) -> t.Self:
        return self


class CallbackDict(dict[K, V]):
    """A dict that calls a function every time it is mutated.

    :param initial: Initial data.
    :param on_update: A function to call every time this dict is mutated. The
        dict is passed as the first argument.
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


if not t.TYPE_CHECKING:

    def __getattr__(name: str) -> t.Any:
        import warnings

        if name == "HeaderSet":
            from .set import HeaderSet

            warnings.warn(
                "'structures.HeaderSet' has moved to 'set.HeaderSet'. The old"
                " location is deprecated and will be removed in Werkzeug 4.0.",
                DeprecationWarning,
                stacklevel=2,
            )
            return HeaderSet

        if name in {"iter_multi_items", "MultiDict", "CombinedMultiDict"}:
            from . import multi

            warnings.warn(
                f"'structures.{name}' has moved to 'multi.{name}'. The old"
                " location is deprecated and will be removed in Werkzeug 4.0.",
                DeprecationWarning,
                stacklevel=2,
            )
            return getattr(multi, name)

        alts = {
            "ImmutableList": "collections.abc.Sequence",
            "ImmutableDict": "collections.abc.Mapping",
            "ImmutableTypeConversionDict": "MultiMapping",
            "TypeConversionDict": "MultiDict",
            "ImmutableMultiDict": "MultiMapping",
        }

        if name in alts:
            warnings.warn(
                f"The '{name}' class is deprecated and will be removed in"
                f" Werkzeug 4.0. Use '{alts[name]}' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return globals()[f"_{name}"]

        raise AttributeError(name)
