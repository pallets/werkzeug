from __future__ import annotations

import typing as t

from .accept import Accept as Accept
from .accept import LanguageAccept as LanguageAccept
from .accept import MIMEAccept as MIMEAccept
from .auth import Authorization as Authorization
from .auth import WWWAuthenticate as WWWAuthenticate
from .cache_control import RequestCacheControl as RequestCacheControl
from .cache_control import ResponseCacheControl as ResponseCacheControl
from .callback import CallbackDict as CallbackDict
from .csp import ContentSecurityPolicy as ContentSecurityPolicy
from .etag import ETag as ETag
from .etag import ETagSet as ETagSet
from .file_storage import FileMultiDict as FileMultiDict
from .file_storage import FileStorage as FileStorage
from .headers import EnvironHeaders as EnvironHeaders
from .headers import Headers as Headers
from .mixins import ImmutableHeadersMixin as ImmutableHeadersMixin
from .multi import CombinedMultiDict as CombinedMultiDict
from .multi import iter_multi_items as iter_multi_items
from .multi import MultiDict as MultiDict
from .multi import MultiMapping as MultiMapping
from .multi import MutableMultiMapping as MutableMultiMapping
from .range import ContentRange as ContentRange
from .range import IfRange as IfRange
from .range import Range as Range
from .set import HeaderSet as HeaderSet

if not t.TYPE_CHECKING:

    def __getattr__(name: str) -> t.Any:
        import warnings

        if name == "ETags":
            warnings.warn(
                "'ETags' has been renamed to 'ETagSet'. The old name is deprecated and"
                " will be removed in Werkzeug 4.0.",
                DeprecationWarning,
                stacklevel=2,
            )
            return ETagSet

        if name == "CharsetAccept":
            from .accept import _CharsetAccept

            warnings.warn(
                "The 'CharsetAccept' class is deprecated and will be removed in"
                " Werkzeug 4.0. The 'Accept-Charset' header is not sent by"
                " browsers, and UTF-8 is assumed.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _CharsetAccept

        alts = {
            "ImmutableListMixin": ("mixins", "collections.abc.Sequence"),
            "ImmutableList": ("structures", "collections.abc.Sequence"),
            "ImmutableDictMixin": ("mixins", "collections.abc.Mapping"),
            "ImmutableDict": ("structures", "collections.abc.Mapping"),
            "UpdateDictMixin": ("mixins", "CallbackDict"),
            "ImmutableTypeConversionDict": ("structures", "MultiMapping"),
            "TypeConversionDict": ("structures", "MultiDict"),
            "ImmutableMultiDictMixin": ("mixins", "MultiMapping"),
            "ImmutableMultiDict": ("structures", "MultiMapping"),
        }

        if name in alts:
            import importlib

            mod_name, alt = alts[name]
            warnings.warn(
                f"The '{name}' class is deprecated and will be removed in"
                f" Werkzeug 4.0. Use '{alt}' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            mod = importlib.import_module(f"{__name__}.{mod_name}")
            return getattr(mod, f"_{name}")

        raise AttributeError(name)
