from __future__ import annotations

import collections.abc as cabc
import typing as t

from .mixins import _ImmutableDictMixin
from .mixins import _ImmutableListMixin
from .mixins import _ImmutableMultiDictMixin
from .multi import MultiDict as _MultiDict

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


class _ImmutableMultiDict(_ImmutableMultiDictMixin[K, V], _MultiDict[K, V]):  # type: ignore[misc]
    """An immutable :class:`.MultiDict`.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``MultiMapping`` instead.

    .. versionadded:: 0.5
    """

    def copy(self) -> _MultiDict[K, V]:  # type: ignore[override]
        """Return a shallow mutable copy of this object.  Keep in mind that
        the standard library's :func:`copy` function is a no-op for this class
        like for any other python immutable type (eg: :class:`tuple`).
        """
        return _MultiDict(self)

    def __copy__(self) -> t.Self:
        return self


if not t.TYPE_CHECKING:

    def __getattr__(name: str) -> t.Any:
        import warnings

        moved = {
            "HeaderSet": "set",
            "iter_multi_items": "multi",
            "MultiDict": "multi",
            "CombinedMultiDict": "multi",
            "CallbackDict": "callback",
        }

        if name in moved:
            import importlib

            mod_name = f"{__package__}.{moved[name]}"
            warnings.warn(
                f"'structures.{name}' has moved to '{mod_name}.{name}'."
                " The old location is deprecated and will be removed in Werkzeug 4.0.",
                DeprecationWarning,
                stacklevel=2,
            )
            mod = importlib.import_module(mod_name)
            return getattr(mod, name)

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
