from __future__ import annotations

import collections.abc as cabc
import datetime as dt
import email.utils
import hashlib
import re
import typing as t
import warnings
import wsgiref.types as wt
from base64 import b64encode
from enum import Enum
from time import mktime
from time import struct_time
from urllib.parse import quote
from urllib.parse import unquote

from ._internal import _dt_as_utc
from ._internal import _plain_int

_token_chars = frozenset(
    "!#$%&'*+-.0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ^_`abcdefghijklmnopqrstuvwxyz|~"
)
_HTTP_STATUS_CODES = {
    100: "Continue",
    101: "Switching Protocols",
    102: "Processing",
    103: "Early Hints",  # see RFC 8297
    200: "OK",
    201: "Created",
    202: "Accepted",
    203: "Non Authoritative Information",
    204: "No Content",
    205: "Reset Content",
    206: "Partial Content",
    207: "Multi Status",
    208: "Already Reported",  # see RFC 5842
    226: "IM Used",  # see RFC 3229
    300: "Multiple Choices",
    301: "Moved Permanently",
    302: "Found",
    303: "See Other",
    304: "Not Modified",
    305: "Use Proxy",
    306: "Switch Proxy",  # unused
    307: "Temporary Redirect",
    308: "Permanent Redirect",
    400: "Bad Request",
    401: "Unauthorized",
    402: "Payment Required",  # unused
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    406: "Not Acceptable",
    407: "Proxy Authentication Required",
    408: "Request Timeout",
    409: "Conflict",
    410: "Gone",
    411: "Length Required",
    412: "Precondition Failed",
    413: "Request Entity Too Large",
    414: "Request URI Too Long",
    415: "Unsupported Media Type",
    416: "Requested Range Not Satisfiable",
    417: "Expectation Failed",
    418: "I'm a teapot",  # see RFC 2324
    421: "Misdirected Request",  # see RFC 7540
    422: "Unprocessable Entity",
    423: "Locked",
    424: "Failed Dependency",
    425: "Too Early",  # see RFC 8470
    426: "Upgrade Required",
    428: "Precondition Required",  # see RFC 6585
    429: "Too Many Requests",
    431: "Request Header Fields Too Large",
    449: "Retry With",  # proprietary MS extension
    451: "Unavailable For Legal Reasons",
    500: "Internal Server Error",
    501: "Not Implemented",
    502: "Bad Gateway",
    503: "Service Unavailable",
    504: "Gateway Timeout",
    505: "HTTP Version Not Supported",
    506: "Variant Also Negotiates",  # see RFC 2295
    507: "Insufficient Storage",
    508: "Loop Detected",  # see RFC 5842
    510: "Not Extended",
    511: "Network Authentication Failed",
}


class COEP(Enum):
    """``Cross-Origin-Embedder-Policy`` header values. Used by
    :attr:`.Response.cross_origin_embedder_policy`.

    .. versionchanged:: 3.2
        Added the ``credentialless`` member.

    .. versionadded:: 2.0
    """

    UNSAFE_NONE = "unsafe-none"
    REQUIRE_CORP = "require-corp"
    CREDENTIALLESS = "credentialless"


class COOP(Enum):
    """``Cross-Origin-Opener-Policy`` header values. Used by
    :attr:`.Response.cross_origin_opener_policy`.

    .. versionchanged:: 3.2
        Added the ``noopener-allow-popups`` member.

    .. versionadded:: 2.0
    """

    UNSAFE_NONE = "unsafe-none"
    SAME_ORIGIN_ALLOW_POPUPS = "same-origin-allow-popups"
    SAME_ORIGIN = "same-origin"
    NOOPENER_ALLOW_POPUPS = "noopener-allow-popups"


class CORP(Enum):
    """``Cross-Origin-Resource-Policy`` header values. Used by
    :attr:`.Response.cross_origin_resource_policy`.

    .. versionadded:: 3.2
    """

    SAME_SITE = "same-site"
    SAME_ORIGIN = "same-origin"
    CROSS_ORIGIN = "cross-origin"


class SecFetchSite(Enum):
    """``Sec-Fetch-Site`` header values. Used by :attr:`.Request.sec_fetch_site`.

    .. versionadded:: 3.2
    """

    CROSS_SITE = "cross-site"
    SAME_ORIGIN = "same-origin"
    SAME_SITE = "same-site"
    NONE = "none"


class SecFetchMode(Enum):
    """``Sec-Fetch-Mode`` header values. Used by :attr:`.Request.sec_fetch_mode`.

    .. versionadded:: 3.2
    """

    CORS = "cors"
    NAVIGATE = "navigate"
    NO_CORS = "no-cors"
    SAME_ORIGIN = "same-origin"
    WEBSOCKET = "websocket"


class SecFetchDest(Enum):
    """``Sec-Fetch-Dest`` header values. Used by :attr:`.Request.sec_fetch_dest`.

    .. versionadded:: 3.2
    """

    AUDIO = "audio"
    AUDIOWORKLET = "audioworklet"
    DOCUMENT = "document"
    EMBED = "embed"
    EMPTY = "empty"
    FENCEDFRAME = "fencedframe"
    FONT = "font"
    FRAME = "frame"
    IFRAME = "iframe"
    IMAGE = "image"
    JSON = "json"
    MANIFEST = "manifest"
    OBJECT = "object"
    PAINTWORKLET = "paintworklet"
    REPORT = "report"
    SCRIPT = "script"
    SERVICEWORKER = "serviceworker"
    SHAREDWORKER = "sharedworker"
    STYLE = "style"
    TRACK = "track"
    VIDEO = "video"
    WEBIDENTITY = "webidentity"
    WORKER = "worker"
    XSLT = "xslt"


def quote_header_value(value: t.Any, allow_token: bool = True) -> str:
    """Add double quotes around a header value. If the header contains only ASCII token
    characters, it will be returned unchanged. If the header contains ``"`` or ``\\``
    characters, they will be escaped with an additional ``\\`` character.

    This is the reverse of :func:`unquote_header_value`.

    :param value: The value to quote. Will be converted to a string.
    :param allow_token: Disable to quote the value even if it only has token characters.

    .. versionchanged:: 3.0
        Passing bytes is not supported.

    .. versionchanged:: 3.0
        The ``extra_chars`` parameter is removed.

    .. versionchanged:: 2.3
        The value is quoted if it is the empty string.

    .. versionadded:: 0.5
    """
    value_str = str(value)

    if not value_str:
        return '""'

    if allow_token:
        token_chars = _token_chars

        if token_chars.issuperset(value_str):
            return value_str

    value_str = value_str.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{value_str}"'


_unslash_re = re.compile(r"\\(.)", re.A)


def unquote_header_value(value: str) -> str:
    """Remove double quotes and backslash escapes from a header value.

    This is the reverse of :func:`quote_header_value`.

    :param value: The header value to unquote.

    .. versionchanged:: 3.2
        Removes escape preceding any character.

    .. versionchanged:: 3.0
        The ``is_filename`` parameter is removed.
    """
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        return _unslash_re.sub(r"\g<1>", value[1:-1])

    return value


def dump_options_header(header: str | None, options: t.Mapping[str, t.Any]) -> str:
    """Produce a header value and ``key=value`` parameters separated by semicolons
    ``;``. For example, the ``Content-Type`` header.

    .. code-block:: python

        dump_options_header("text/html", {"charset": "UTF-8"})
        'text/html; charset=UTF-8'

    This is the reverse of :func:`parse_options_header`.

    If a value contains non-token characters, it will be quoted.

    If a value is ``None``, the parameter is skipped.

    In some keys for some headers, a UTF-8 value can be encoded using a special
    ``key*=UTF-8''value`` form, where ``value`` is percent encoded. This function will
    not produce that format automatically, but if a given key ends with an asterisk
    ``*``, the value is assumed to have that form and will not be quoted further.

    :param header: The primary header value.
    :param options: Parameters to encode as ``key=value`` pairs.

    .. versionchanged:: 2.3
        Keys with ``None`` values are skipped rather than treated as a bare key.

    .. versionchanged:: 2.2.3
        If a key ends with ``*``, its value will not be quoted.
    """
    segments = []

    if header is not None:
        segments.append(header)

    for key, value in options.items():
        if value is None:
            continue

        if key.endswith("*"):
            segments.append(f"{key}={value}")
        else:
            segments.append(f"{key}={quote_header_value(value)}")

    return "; ".join(segments)


def dump_header(iterable: cabc.Mapping[str, t.Any] | cabc.Iterable[t.Any]) -> str:
    """Produce a header value from a list of items or ``key=value`` pairs, separated by
    commas ``,``.

    This is the reverse of :func:`parse_list_header`, :func:`parse_dict_header`, and
    :func:`parse_set_header`.

    If a value contains non-token characters, it will be quoted.

    If a value is ``None``, the key is output alone.

    In some keys for some headers, a UTF-8 value can be encoded using a special
    ``key*=UTF-8''value`` form, where ``value`` is percent encoded. This function will
    not produce that format automatically, but if a given key ends with an asterisk
    ``*``, the value is assumed to have that form and will not be quoted further.

    .. code-block:: python

        dump_header(["foo", "bar baz"])
        'foo, "bar baz"'

        dump_header({"foo": "bar baz"})
        'foo="bar baz"'

    :param iterable: The items to create a header from.

    .. versionchanged:: 3.0
        The ``allow_token`` parameter is removed.

    .. versionchanged:: 2.2.3
        If a key ends with ``*``, its value will not be quoted.
    """
    if isinstance(iterable, cabc.Mapping):
        items = []

        for key, value in iterable.items():
            if value is None:
                items.append(key)
            elif key.endswith("*"):
                items.append(f"{key}={value}")
            else:
                items.append(f"{key}={quote_header_value(value)}")
    else:
        items = [quote_header_value(x) for x in iterable]

    return ", ".join(items)


def _dump_csp_header(header: ds.ContentSecurityPolicy) -> str:
    """Dump a Content Security Policy header.

    These are structured into policies such as "default-src 'self';
    script-src 'self'".

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the
        ``ContentSecurityPolicy.to_header`` method instead.

    .. versionadded:: 1.0.0
       Support for Content Security Policy headers was added.

    """
    return header.to_header()


def parse_list_header(value: str) -> list[str]:
    """Parse a header value that consists of a list of comma separated items according
    to `RFC 9110 <https://httpwg.org/specs/rfc9110.html#abnf.extension>`__.

    Surrounding quotes are removed from items, but internal quotes are left for
    future parsing. Empty values are discarded.

    .. code-block:: python

        parse_list_header('token, "quoted value"')
        ['token', 'quoted value']

    This is the reverse of :func:`dump_header`.

    :param value: The header value to parse.

    .. versionchanged:: 3.2
        Quotes and escapes are kept if only part of an item is quoted. Empty
        values are omitted. An empty list is returned if the value contains an
        unclosed quoted string.
    """
    items = []
    item = ""
    escape = False
    quote = False

    for char in value:
        if escape:
            escape = False
            item += char
            continue

        if quote:
            if char == "\\":
                escape = True
            elif char == '"':
                quote = False

            item += char
            continue

        if char == ",":
            items.append(item)
            item = ""
            continue

        if char == '"':
            quote = True

        item += char

    if quote:
        # invalid, unclosed quoted string
        return []

    items.append(item)
    return [
        unquote_header_value(item)
        for item in (item.strip(" \t") for item in items)
        if item
    ]


def parse_dict_header(value: str) -> dict[str, str | None]:
    """Parse a list header using :func:`parse_list_header`, then parse each item as a
    ``key=value`` pair.

    .. code-block:: python

        parse_dict_header('a=b, c="d, e", f')
        {"a": "b", "c": "d, e", "f": None}

    This is the reverse of :func:`dump_header`.

    If a key does not have a value, it is ``None``. Duplicate keys are ignored,
    although the first ``key*`` encoded item takes precedence.

    This handles charsets for values as described in
    `RFC 2231 <https://www.rfc-editor.org/rfc/rfc2231#section-3>`__. Only ASCII, UTF-8,
    and ISO-8859-1 charsets are accepted, otherwise the value remains encoded.
    Invalid bytes remain encoded.

    :param value: The header value to parse.

    .. versionchanged:: 3.2
        An empty dict is returned if the value contains an unclosed quoted
        string.

        Keys are case-insensitive and stored lowercase.

        Duplicate keys are ignored.

        Invalid bytes remain percent encoded.

    .. versionchanged:: 3.0
        Passing bytes is not supported.

    .. versionchanged:: 3.0
        The ``cls`` argument is removed.

    .. versionchanged:: 2.3
        Added support for ``key*=charset''value`` encoded items.

    .. versionchanged:: 0.9
       The ``cls`` argument was added.
    """
    result: dict[str, str | None] = {}
    seen_encoded: set[str] = set()

    for item in parse_list_header(value):
        key, has_value, value = item.partition("=")
        key = key.strip(" \t").lower()
        has_encoding = key.endswith("*")

        if has_encoding:
            key = key[:-1]

        if not key:
            # =value is not valid
            continue

        # Ignore duplicate key, but prefer encoded.
        if key in result and (not has_encoding or key in seen_encoded):
            continue

        if has_encoding:
            seen_encoded.add(key)

        if not has_value:
            result[key] = None
            continue

        value = value.strip(" \t")

        if has_encoding:
            # key*=charset''value becomes key=value, where value is percent encoded
            # adapted from parse_options_header, without the continuation handling
            encoding: str | None = None

            if (m_charset := _encoded_value_re.match(value)) is not None:
                # If there is a charset marker in the value, split it off.
                encoding, value = m_charset.groups()
                encoding = encoding.lower()

            # A safe list of encodings. Modern clients should only send ASCII or UTF-8.
            # This list will not be extended further. An invalid encoding will leave the
            # value quoted.
            if encoding in {"ascii", "us-ascii", "utf-8", "iso-8859-1"}:
                value = unquote(value, encoding=encoding, errors="werkzeug.url_quote")

        result[key] = unquote_header_value(value)

    return result


# https://httpwg.org/specs/rfc9110.html#parameter
_parameter_key_re = re.compile(r"([\w!#$%&'*+\-.^`|~]+)=", flags=re.ASCII)
# https://www.rfc-editor.org/rfc/rfc2231#section-3
_parameter_mark_re = re.compile(r"(?:\*(\d+))?(\*)?$", flags=re.ASCII)
_parameter_token_value_re = re.compile(r"[\w!#$%&'*+\-.^`|~]+", flags=re.ASCII)
# https://www.rfc-editor.org/rfc/rfc2231#section-4
_encoded_value_re = re.compile(
    r"""
    ([\w!#$%&*+\-.^`|~]*)'  # charset part, could be empty
    [\w!#$%&*+\-.^`|~]*'  # don't care about language part, usually empty
    ([\w!#$%&'*+\-.^`|~]+)$  # one or more token chars with percent encoding
    """,
    re.ASCII | re.VERBOSE,
)
_parameter_delimiter_re = re.compile(r";[ \t]*")


def parse_options_header(value: str | None) -> tuple[str, dict[str, str]]:
    """Parse a header that consists of a value with ``key=value`` parameters separated
    by semicolons ``;``. For example, the ``Content-Type`` header.

    .. code-block:: python

        parse_options_header("text/html; charset=UTF-8")
        ('text/html', {'charset': 'UTF-8'})

        parse_options_header("")
        ("", {})

    This is the reverse of :func:`dump_options_header`.

    This parses valid parameter parts as described in
    `RFC 9110 <https://httpwg.org/specs/rfc9110.html#parameter>`__. Invalid parts are
    skipped. Duplicate keys are ignored, although the first ``key*`` encoded
    item takes precedence.

    This handles continuations and charsets as described in
    `RFC 2231 <https://www.rfc-editor.org/rfc/rfc2231#section-3>`__, although not as
    strictly as the RFC. Only ASCII, UTF-8, and ISO-8859-1 charsets are accepted,
    otherwise the value remains encoded. Invalid bytes remain encoded.

    Clients may not be consistent in how they handle a quote character within a quoted
    value. The `HTML Standard <https://html.spec.whatwg.org/#multipart-form-data>`__
    replaces it with ``%22`` in multipart form data.
    `RFC 9110 <https://httpwg.org/specs/rfc9110.html#quoted.strings>`__ uses backslash
    escapes in HTTP headers. Both are decoded to the ``"`` character.

    Clients may not be consistent in how they handle non-ASCII characters. HTML
    documents must declare ``<meta charset=UTF-8>``, otherwise browsers may replace with
    HTML character references, which can be decoded using :func:`html.unescape`.

    :param value: The header value to parse.
    :return: ``(value, options)``, where ``options`` is a dict

    .. versionchanged:: 3.2
        Duplicate keys are ignored.

        Invalid bytes remain percent encoded.

    .. versionchanged:: 2.3
        Invalid parts, such as keys with no value, quoted keys, and incorrectly quoted
        values, are discarded instead of treating as ``None``.

    .. versionchanged:: 2.3
        Only ASCII, UTF-8, and ISO-8859-1 are accepted for charset values.

    .. versionchanged:: 2.3
        Escaped quotes in quoted values, like ``%22`` and ``\\"``, are handled.

    .. versionchanged:: 2.2
        Option names are always converted to lowercase.

    .. versionchanged:: 2.2
        The ``multiple`` parameter was removed.

    .. versionchanged:: 0.15
        :rfc:`2231` parameter continuations are handled.

    .. versionadded:: 0.5
    """
    if value is None:
        return "", {}

    value, _, rest = value.partition(";")
    value = value.strip(" \t")
    rest = rest.strip(" \t")

    if not value or not rest:
        # empty (invalid) value, or value without options
        return value, {}

    # Collect all valid key=value parts without processing the value.
    parts: list[tuple[str, str]] = []
    scan_pos = 0
    length = len(rest)

    while scan_pos < length:
        if (m_key := _parameter_key_re.match(rest, scan_pos)) is not None:
            pk = m_key.group(1).lower()
            scan_pos = m_key.end()

            # Value may be a token.
            if (m_value := _parameter_token_value_re.match(rest, scan_pos)) is not None:
                parts.append((pk, m_value.group()))

            # Value may be a quoted string, find the closing quote.
            elif rest.startswith('"', scan_pos):
                quote_pos = scan_pos + 1

                while quote_pos < length:
                    if rest.startswith(("\\\\", '\\"'), quote_pos):
                        # Consume escaped slashes and quotes.
                        quote_pos += 2
                    elif rest.startswith('"', quote_pos):
                        # Stop at an unescaped quote.
                        quote_pos += 1
                        parts.append((pk, rest[scan_pos:quote_pos]))
                        scan_pos = quote_pos
                        break
                    else:
                        # Consume any other character.
                        quote_pos += 1
                else:
                    # Scanned all without finding closing quote.
                    break

        # Continue to the next delimited part, skipping spaces.
        if m_delim := _parameter_delimiter_re.search(rest, scan_pos):
            scan_pos = m_delim.end()
        else:
            break

    options: dict[str, str] = {}
    continuations: dict[str, list[str]] = {}
    continuation_encodings: dict[str, str] = {}
    seen_encoded: set[str] = set()
    seen_continued: set[str] = set()

    # For each collected part, process optional charset and continuation,
    # unquote quoted values.
    for pk, pv in parts:
        encoding: str | None = None
        has_continuation = first_continue = has_encoding = False

        # Check for and remove markers at end of key.
        if (
            m_mark := _parameter_mark_re.search(pk)
        ) is not None and m_mark.end() - m_mark.start() > 0:
            has_continuation = m_mark.group(1) is not None
            has_encoding = m_mark.group(2) is not None
            pk = pk[: m_mark.start()]

        if has_continuation:
            first_continue = pk not in seen_continued
            seen_continued.add(pk)

        # Ignore duplicate keys, but prefer encoded. A continuation necessarily
        # has duplicate keys. An encoded continuation is only preferred if it's
        # the first item.
        if pk in options or (not has_continuation and pk in continuations):
            if (
                has_encoding
                and pk not in seen_encoded
                and (not has_continuation or first_continue)
            ):
                if options.pop(pk, None) is None:
                    continuations.pop(pk, None)
                    continuation_encodings.pop(pk, None)
            else:
                continue

        if has_encoding:
            # key*=charset''value becomes key=value, where value is percent encoded
            seen_encoded.add(pk)

            if (m_encoding := _encoded_value_re.match(pv)) is not None:
                # If there is a valid charset marker in the value, split it off.
                encoding, pv = m_encoding.groups()
                # This might be the empty string, handled next.
                encoding = encoding.lower()

            # Use the prior continuation encoding if not set on this part.
            if not encoding and has_continuation:
                encoding = continuation_encodings.get(pk)

            # A safe list of encodings. Modern clients should only send ASCII or UTF-8.
            # This list will not be extended further. An invalid encoding will leave the
            # value quoted.
            if encoding in {"ascii", "us-ascii", "utf-8", "iso-8859-1"}:
                pv = unquote(pv, encoding=encoding, errors="werkzeug.url_quote")
        else:
            # Remove quotes, replace header slash escapes, replace multipart
            # percent-encoded quotes.
            pv = unquote_header_value(pv).replace("%22", '"')

        # key*0=a; key*1=b becomes key=ab
        if has_continuation:
            # For simplicity, this uses the scan order rather than enforcing
            # sequential numbering.
            if pk in continuations:
                continuations[pk].append(pv)
            else:
                continuations[pk] = [pv]

            # Further parts don't require their own charset marker.
            if encoding:
                continuation_encodings[pk] = encoding
        else:
            options[pk] = pv

    options.update({pk: "".join(pv) for pk, pv in continuations.items()})
    return value, options


_TAnyAccept = t.TypeVar("_TAnyAccept", bound="ds.Accept")


@t.overload
def _parse_accept_header(value: str | None) -> ds.Accept: ...


@t.overload
def _parse_accept_header(value: str | None, cls: type[_TAnyAccept]) -> _TAnyAccept: ...


def _parse_accept_header(
    value: str | None, cls: type[_TAnyAccept] | None = None
) -> _TAnyAccept:
    """Parse an ``Accept`` header according to
    `RFC 9110 <https://httpwg.org/specs/rfc9110.html#field.accept>`__.

    Returns an :class:`.Accept` instance, which can sort and inspect items based on
    their quality parameter. When parsing ``Accept-Charset``, ``Accept-Encoding``, or
    ``Accept-Language``, pass the appropriate :class:`.Accept` subclass.

    :param value: The header value to parse.
    :param cls: The :class:`.Accept` class to wrap the result in.
    :return: An instance of ``cls``.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``Accept.from_header`` method
        instead.

    .. versionchanged:: 2.3
        Parse according to RFC 9110. Items with invalid ``q`` values are skipped.
    """
    if cls is None:
        cls = t.cast(type[_TAnyAccept], ds.Accept)

    return cls.from_header(value)


_TAnyCC = t.TypeVar("_TAnyCC", bound="ds.cache_control._CacheControl")


@t.overload
def _parse_cache_control_header(
    value: str | None,
    on_update: t.Callable[[ds.cache_control._CacheControl], None] | None = None,
) -> ds.RequestCacheControl: ...


@t.overload
def _parse_cache_control_header(
    value: str | None,
    on_update: t.Callable[[ds.cache_control._CacheControl], None] | None = None,
    cls: type[_TAnyCC] = ...,
) -> _TAnyCC: ...


def _parse_cache_control_header(
    value: str | None,
    on_update: t.Callable[[ds.cache_control._CacheControl], None] | None = None,
    cls: type[_TAnyCC] | None = None,
) -> _TAnyCC:
    """Parse a cache control header.  The RFC differs between response and
    request cache control, this method does not.  It's your responsibility
    to not use the wrong control statements.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``CacheControl.from_header``
        method instead.

    .. versionadded:: 0.5
       The `cls` was added.  If not specified an immutable
       :class:`~werkzeug.datastructures.RequestCacheControl` is returned.

    :param value: a cache control header to be parsed.
    :param on_update: an optional callable that is called every time a value
                      on the :class:`~werkzeug.datastructures.CacheControl`
                      object is changed.
    :param cls: the class for the returned object.  By default
                :class:`~werkzeug.datastructures.RequestCacheControl` is used.
    :return: a `cls` object.
    """
    if cls is None:
        cls = t.cast(type[_TAnyCC], ds.RequestCacheControl)

    obj = cls.from_header(value)

    if hasattr(obj, "_on_update"):
        obj._on_update = on_update

    return obj


_TAnyCSP = t.TypeVar("_TAnyCSP", bound="ds.ContentSecurityPolicy")


@t.overload
def _parse_csp_header(
    value: str | None,
    on_update: t.Callable[[ds.ContentSecurityPolicy], None] | None = None,
) -> ds.ContentSecurityPolicy: ...


@t.overload
def _parse_csp_header(
    value: str | None,
    on_update: t.Callable[[ds.ContentSecurityPolicy], None] | None = None,
    cls: type[_TAnyCSP] = ...,
) -> _TAnyCSP: ...


def _parse_csp_header(
    value: str | None,
    on_update: t.Callable[[ds.ContentSecurityPolicy], None] | None = None,
    cls: type[_TAnyCSP] | None = None,
) -> _TAnyCSP:
    """Parse a Content Security Policy header.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the
        ``ContentSecurityPolicy.from_header`` method instead.

    .. versionadded:: 1.0
       Support for Content Security Policy headers was added.

    :param value: a csp header to be parsed.
    :param on_update: an optional callable that is called every time a value
                      on the object is changed.
    :param cls: the class for the returned object.  By default
                :class:`~werkzeug.datastructures.ContentSecurityPolicy` is used.
    :return: a `cls` object.
    """
    if cls is None:
        cls = t.cast(type[_TAnyCSP], ds.ContentSecurityPolicy)

    obj = cls.from_header(value)
    obj.on_update = on_update
    return obj


def _parse_set_header(
    value: str | None,
    on_update: t.Callable[[ds.HeaderSet], None] | None = None,
) -> ds.HeaderSet:
    """Parse a set-like header and return a
    :class:`~werkzeug.datastructures.HeaderSet` object:

    >>> hs = parse_set_header('token, "quoted value"')

    The return value is an object that treats the items case-insensitively
    and keeps the order of the items:

    >>> 'TOKEN' in hs
    True
    >>> hs.index('quoted value')
    1
    >>> hs
    HeaderSet(['token', 'quoted value'])

    To create a header from the :class:`HeaderSet` again, use the
    :func:`dump_header` function.

    :param value: a set header to be parsed.
    :param on_update: an optional callable that is called every time a
                      value on the :class:`~werkzeug.datastructures.HeaderSet`
                      object is changed.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``HeaderSet.from_header``
        method instead.
    """
    obj = ds.HeaderSet.from_header(value)
    obj._on_update = on_update
    return obj


def _parse_if_range_header(value: str | None) -> ds.IfRange:
    """Parses an if-range header which can be an ETag or a date.  Returns
    a :class:`~werkzeug.datastructures.IfRange` object.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``IfRange.from_header``
        method instead.

    .. versionchanged:: 2.0
        If the value represents a datetime, it is timezone-aware.

    .. versionadded:: 0.7
    """
    return ds.IfRange.from_header(value)


def _parse_range_header(
    value: str | None, make_inclusive: bool = True
) -> ds.Range | None:
    """Parses a range header into a :class:`~werkzeug.datastructures.Range`
    object.  If the header is missing or malformed `None` is returned.
    `ranges` is a list of ``(start, stop)`` tuples where the ranges are
    non-inclusive.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``Range.from_header``
        method instead.

    .. versionadded:: 0.7
    """
    return ds.Range.from_header(value)


def _parse_content_range_header(
    value: str | None,
    on_update: t.Callable[[ds.ContentRange], None] | None = None,
) -> ds.ContentRange | None:
    """Parses a range header into a
    :class:`~werkzeug.datastructures.ContentRange` object or `None` if
    parsing is not possible.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the ``ContentRange.from_header``
        method instead.

    .. versionadded:: 0.7

    :param value: a content range header to be parsed.
    :param on_update: an optional callable that is called every time a value
                      on the :class:`~werkzeug.datastructures.ContentRange`
                      object is changed.
    """
    if not (obj := ds.ContentRange.from_header(value)):
        return None

    obj._on_update = on_update
    return obj


def _quote_etag(etag: str, weak: bool = False) -> str:
    """Quote an ETag value.

    :param etag: The ETag to quote.
    :param weak: Add a weak marker to the quoted value.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``ETag.to_header`` instead.
    """
    return ds.ETag(etag, weak).to_header()


def _unquote_etag(etag: str | None) -> tuple[str, bool] | tuple[None, None]:
    """Parse a valid single ETag. A valid ETag must be quoted and may have an
    optional weak ``W/`` prefix.

    .. code-block:: pycon

        >>> unquote_etag('"strong"')
        ('strong', False)
        >>> unquote_etag('W/"weak"')
        ('weak', True)
        >>> unquote_etag('no_quotes')
        (None, None)

    Use :meth:`.ETags.from_header` to parse a list of ETag values.

    :param etag: A valid ETag to unquote.
    :return: A tuple ``(value, weak)``, or ``(None, None)`` if the
        value is empty or invalid.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``ETag.from_header`` instead.

    .. versionchanged:: 3.2
        Does not accept invalid unquoted values.
    """
    if (result := ds.ETag.from_header(etag)) is None:
        return None, None

    return result.value, result.weak


def _parse_etags(value: str | None) -> ds.ETagSet:
    """Parse an ETag header.

    :param value: the tag header to parse
    :return: an :class:`~werkzeug.datastructures.ETags` object.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use the 'ETagSet.from_header' method instead.

    .. versionchanged:: 3.2
        Does not accept invalid unquoted values.
    """
    return ds.ETagSet.from_header(value)


def _generate_etag(data: bytes) -> str:
    """Generate a strong ETag value by hashing the given data.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``Response.add_etag`` instead.

    .. versionchanged:: 3.2
        Use SHA3-256. SHA-1 is not allowed in FIPS-enabled systems. Use base64
        instead of hex digest. This increases the length from 40 to 43
        characters.

    .. versionchanged:: 2.0
        Use SHA-1. MD5 is not allowed in FIPS-enabled systems. This increases
        the length from 32 to 40 characters.
    """
    digest = hashlib.sha3_256(data, usedforsecurity=False).digest()
    return b64encode(digest).decode().rstrip("=")


def parse_date(value: str | None) -> dt.datetime | None:
    """Parse an :rfc:`2822` date into a timezone-aware
    :class:`datetime.datetime` object, or ``None`` if parsing fails.

    This is a wrapper for :func:`email.utils.parsedate_to_datetime`. It
    returns ``None`` if parsing fails instead of raising an exception,
    and always returns a timezone-aware datetime object. If the string
    doesn't have timezone information, it is assumed to be UTC.

    :param value: A string with a supported date format.

    .. versionchanged:: 2.0
        Return a timezone-aware datetime object. Use
        ``email.utils.parsedate_to_datetime``.
    """
    if value is None:
        return None

    try:
        parsed = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.UTC)

    return parsed


def http_date(
    timestamp: dt.datetime | dt.date | int | float | struct_time | None = None,
) -> str:
    """Format a datetime object or timestamp into an :rfc:`2822` date
    string.

    This is a wrapper for :func:`email.utils.format_datetime`. It
    assumes naive datetime objects are in UTC instead of raising an
    exception.

    :param timestamp: The datetime or timestamp to format. Defaults to
        the current time.

    .. versionchanged:: 2.0
        Use ``email.utils.format_datetime``. Accept ``date`` objects.
    """
    if isinstance(timestamp, dt.date):
        if not isinstance(timestamp, dt.datetime):
            # Assume plain date is midnight UTC.
            timestamp = dt.datetime.combine(timestamp, dt.time(), tzinfo=dt.UTC)
        else:
            # Ensure datetime is timezone-aware.
            timestamp = _dt_as_utc(timestamp)

        return email.utils.format_datetime(timestamp, usegmt=True)

    if isinstance(timestamp, struct_time):
        timestamp = mktime(timestamp)

    return email.utils.formatdate(timestamp, usegmt=True)


def _load_age(value: str | None) -> dt.timedelta | None:
    if value is None:
        return None

    try:
        seconds = _plain_int(value)
    except ValueError:
        return None

    if seconds < 0:
        return None

    try:
        return dt.timedelta(seconds=seconds)
    except OverflowError:
        return None


def _dump_age(value: dt.timedelta | int) -> str:
    if isinstance(value, dt.timedelta):
        value = int(value.total_seconds())

    if value < 0:
        raise ValueError("cannot be negative")

    return str(value)


def _load_retry_after(value: str | None) -> dt.datetime | None:
    if value is None:
        return None

    try:
        seconds = _plain_int(value)
    except ValueError:
        return parse_date(value)

    if seconds < 0:
        return None

    try:
        delta = dt.timedelta(seconds)
    except OverflowError:
        return None

    return dt.datetime.now(dt.UTC) + delta


def _dump_retry_after(value: dt.datetime | int) -> str:
    if isinstance(value, dt.datetime):
        return http_date(value)

    if value < 0:
        raise ValueError("cannot be negative")

    return str(value)


def _is_resource_modified(
    environ: wt.WSGIEnvironment,
    etag: str | None = None,
    data: bytes | None = None,
    last_modified: dt.datetime | str | None = None,
    ignore_if_range: bool = True,
) -> bool:
    """Convenience method for conditional requests.

    :param environ: the WSGI environment of the request to be checked.
    :param etag: the ETag for the response for comparison.
    :param data: or alternatively the data of the response to automatically
                 generate an ETag value using :func:`generate_etag`.
    :param last_modified: an optional date of the last modification.
    :param ignore_if_range: If `False`, `If-Range` header will be taken into
                            account.
    :return: `True` if the resource was modified, otherwise `False`.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. ``Response.apply_conditions`` and
        ``apply_range`` perform their own checks.

    .. versionchanged:: 1.0
        The check is run for methods other than ``GET`` and ``HEAD``.
    """
    from .sansio import http

    return http._is_resource_modified(
        http_range=environ.get("HTTP_RANGE"),
        http_if_range=environ.get("HTTP_IF_RANGE"),
        http_if_modified_since=environ.get("HTTP_IF_MODIFIED_SINCE"),
        http_if_none_match=environ.get("HTTP_IF_NONE_MATCH"),
        http_if_match=environ.get("HTTP_IF_MATCH"),
        etag=etag,
        data=data,
        last_modified=last_modified,
        ignore_if_range=ignore_if_range,
    )


def _remove_entity_headers(
    headers: ds.Headers | list[tuple[str, str]],
    allowed: t.Iterable[str] = ("content-location",),
) -> None:
    """Remove all entity headers from a list or :class:`Headers` object.  This
    operation works in-place.

    :param headers: a list or :class:`Headers` object.
    :param allowed: a list of headers that should still be allowed even though
                    they are entity headers.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``Response`` instead.

    .. versionchanged:: 3.2
        The list of headers is updated to RFC 9110.

    .. versionchanged:: 0.5
        The ``allowed`` parameter was added.

    """
    allowed = {x.lower() for x in allowed}
    headers[:] = [
        (key, value)
        for key, value in headers
        if not _is_entity_header(key) or key.lower() in allowed
    ]


def _remove_hop_by_hop_headers(
    headers: ds.Headers | list[tuple[str, str]], connection: ds.HeaderSet | None = None
) -> None:
    """Remove all HTTP/1.1 "Hop-by-Hop" headers from a list or
    :class:`Headers` object.  This operation works in-place.

    :param headers: a list or :class:`Headers` object.
    :param connection: The parsed ``Connection`` header.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``is_hop_by_hop_header`` to filter
        while building a new ``Headers`` object.

    .. versionchanged:: 3.2
        Accepts a parsed ``Connection`` header to check against. The list of
        headers to always remove is updated to RFC 9110.

    .. versionadded:: 0.5
    """
    headers[:] = [
        (key, value)
        for key, value in headers
        if not is_hop_by_hop_header(key, connection)
    ]


def _is_entity_header(header: str) -> bool:
    """Check if a header is an entity header.

    This is defined in https://httpwg.org/specs/rfc9110.html#status.304 and
    https://httpwg.org/specs/rfc9110.html#representation.metadata.

    :param header: The header key to check.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. Use ``Response`` instead.

    .. versionchanged:: 3.2
        The list of headers is updated to RFC 9110.

    .. versionadded:: 0.5
    """
    return header.lower() in {
        "content-type",
        "content-encoding",
        "content-language",
        "content-length",
    }


_hop_by_hop_headers = frozenset(
    (
        "connection",
        "proxy-connection",
        "keep-alive",
        "te",
        "transfer-encoding",
        "upgrade",
    )
)


def is_hop_by_hop_header(key: str, connection: ds.HeaderSet | None = None) -> bool:
    """Check if a header should be removed by a proxy.

    This is defined in https://httpwg.org/specs/rfc9110.html#field.connection.
    All headers to remove should be listed in the ``Connection`` header. In case
    it's not given, there is a set of headers that is always removed.

    :param key: The header key to check.
    :param connection: The parsed ``Connection`` header.

    .. versionchanged:: 3.2
        Accepts a parsed ``Connection`` header to check against. The list of
        headers to always remove is updated to RFC 9110.

    .. versionadded:: 0.5
    """
    key = key.lower()
    return key in _hop_by_hop_headers or (connection is not None and key in connection)


_cookie_re = re.compile(
    r"""
    [ \t]*+  # ignore leading space
    ([^ \t=";]++)  # key
    (?:[ \t]*+=[ \t]*+  # optional =value, ignoring invalid space
        (
            "(?:[^\\"]|\\.)*+"  # quoted value with backslash escapes
        |
            [^ \t";]*+  # token value
        )
    )?
    [ \t]*+  # ignore trailing space
    (?:;|\Z)  # only if followed by semicolon or end
    """,
    flags=re.ASCII | re.VERBOSE,
)
_cookie_unslash_re = re.compile(rb"\\([0-3][0-7]{2}|.)")


def _cookie_unslash_replace(m: t.Match[bytes]) -> bytes:
    v = m.group(1)

    if len(v) == 1:
        return v

    return int(v, 8).to_bytes(1, "big")


def parse_cookie(value: str | None, **kwargs: t.Any) -> ds.MultiDict[str, str]:
    """Parse a ``Cookie`` header to an :class:`.MultiDict`.

    Use :attr:`.Request.cookies` instead of calling this directly.

    Browsers will double-encode Unicode keys and values as UTF-8 then Latin-1.
    :func:`dump_cookie` does that for keys, while using ``\\123`` octal escapes
    for values. This function handles both schemes.

    :param value: The header value to parse.

    .. versionchanged:: 3.2
        The ``cls`` parameter is deprecated and will be removed in Werkzeug 4.0.
        It will always be ``MultiDict``.

        Passing a WSGI environment is deprecated and will be removed in Werkzeug
        4.0. Pass a string instead.

    .. versionchanged:: 3.0
        Passing bytes, and the ``charset`` and ``errors`` parameters, were removed.

    .. versionchanged:: 1.0
        Returns a ``MultiDict`` instead of a ``TypeConversionDict``.

    .. versionchanged:: 0.5
        Returns a ``TypeConversionDict`` instead of a regular dict. The ``cls``
        parameter was added.
    """
    if isinstance(value, dict):
        import warnings

        warnings.warn(
            "Passing a WSGI environment is deprecated and will be removed in"
            " Werkzeug 4.0. Pass a string instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        cookie = value.get("HTTP_COOKIE")
    else:
        cookie = value

    if cookie:
        # Browsers will double-encode Unicode as UTF-8 then Latin-1.
        cookie = cookie.encode("latin1").decode()

    if "cls" in kwargs:
        import warnings

        warnings.warn(
            "The 'cls' parameter is deprecated and will be removed in Werkzeug"
            " 4.0. It will always be 'MultiDict'.",
            DeprecationWarning,
            stacklevel=2,
        )
        cls: type[ds.MultiDict[str, str]] = kwargs["cls"]
    else:
        cls = ds.MultiDict

    if not cookie:
        return cls()

    out = []
    pos = 0

    while True:
        if (m := _cookie_re.match(cookie, pos)) is None:
            # Skip invalid chars until the next semicolon.
            if (pos := cookie.find(";", pos) + 1) == 0:
                break

            continue

        ck, cv = m.groups()
        pos = m.end()

        if cv is None:
            cv = ""

        if cv.startswith('"') and cv.endswith('"'):
            # Work with bytes here, since a UTF-8 character could be multiple bytes.
            cv = _cookie_unslash_re.sub(
                _cookie_unslash_replace, cv[1:-1].encode()
            ).decode(errors="replace")

        out.append((ck, cv))

    return cls(out)


_cookie_no_quote_re = re.compile(r"[\w!#$%&'()*+\-./:<=>?@\[\]^`{|}~]*", re.A)
_cookie_slash_re = re.compile(rb"[\x00-\x19\",;\\\x7f-\xff]", re.A)
_cookie_slash_map = {b'"': b'\\"', b"\\": b"\\\\"}
_cookie_slash_map.update(
    (v.to_bytes(1, "big"), b"\\%03o" % v)
    for v in [*range(0x20), *b",;", *range(0x7F, 256)]
)


def dump_cookie(
    key: str,
    value: str = "",
    max_age: dt.timedelta | int | None = None,
    expires: str | dt.datetime | int | float | None = None,
    path: str | None = "/",
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    sync_expires: bool = True,
    max_size: int = 4093,
    samesite: str | None = None,
    partitioned: bool = False,
) -> str:
    """Encode a ``Set-Cookie`` header value.

    Use :meth:`.Response.set_cookie` and :meth:`.Response.delete_cookie` rather
    than calling this directly.

    :param key: The cookie key. This is assumed to be trusted and valid, it
        must not come from untrusted user input. Should only contain ASCII.
        Non-ASCII is double-encoded as UTF-8 then Latin-1 to match browsers.
    :param value: The cookie value. Should only contain ASCII. Non-ASCII is
        escaped as ``\\123`` octal sequences.
    :param max_age: The client will discard the cookie after this duration. An
        ``int`` number of seconds or a ``timedelta``. ``None`` means that it
        will last until the browser is closed.
    :param expires: The client will discard the cookie after this date.
        ``max_age`` takes precedence if both are set. A ``datetime`` or ``int``
        timestamp. ``None`` means that it will last until the browser is closed.
    :param path: The client will store and send the cookie only for URLs under
        this path.
    :param domain: The client will store and send the cookie only for this
        domain and subdomains. Otherwise, it will only be available on the exact
        domain that set it, no subdomains. Not setting this is more secure.
    :param secure: The cookie will only be available via HTTPS.
    :param httponly: The cookie will not be available to JavaScript.
    :param sync_expires: If ``expires`` is ``None``, set it from ``max_age``.
    :param max_size: Warn if the final header value exceeds this size. The
        default, 4093, should be safely `supported by most browsers
        <cookie_>`_. Set to 0 to disable this check.
    :param samesite: Controls whether the browser sends the cookie for
        cross-site requests.
    :param partitioned: The cookie will only be available to the site the
        browser was visiting, regardless of the host that set it. This
        also sets ``secure`` to ``True``

    .. _`cookie`: http://browsercookielimits.squawky.net/

    .. versionchanged:: 3.1
        The ``partitioned`` parameter was added.

    .. versionchanged:: 3.0
        Passing bytes, and the ``charset`` parameter, were removed.

    .. versionchanged:: 2.3.3
        The ``path`` parameter is ``/`` by default.

    .. versionchanged:: 2.3.1
        The value allows more characters without quoting.

    .. versionchanged:: 2.3
        ``localhost`` and other names without a dot are allowed for the domain. A
        leading dot is ignored.

        The ``path`` parameter is ``None`` by default.

    .. versionchanged:: 1.0.0
        The string ``'None'`` is accepted for ``samesite``.
    """
    if path is not None:
        # safe = https://url.spec.whatwg.org/#url-path-segment-string
        # as well as percent for things that are already quoted
        # excluding semicolon since it's part of the header syntax
        path = quote(path, safe="%!$&'()*+,/:=@")

    if domain:
        domain = domain.partition(":")[0].lstrip(".").encode("idna").decode("ascii")

    if isinstance(max_age, dt.timedelta):
        max_age = int(max_age.total_seconds())

    if expires is not None:
        if not isinstance(expires, str):
            expires = http_date(expires)
    elif max_age is not None and sync_expires:
        expires = http_date(dt.datetime.now(tz=dt.UTC).timestamp() + max_age)

    if samesite is not None:
        samesite = samesite.title()

        if samesite not in {"Strict", "Lax", "None"}:
            raise ValueError("SameSite must be 'Strict', 'Lax', or 'None'.")

    if partitioned:
        secure = True

    # Quote value if it contains characters not allowed by RFC 6265. Slash-escape with
    # three octal digits, which matches http.cookies, although the RFC suggests base64.
    if not _cookie_no_quote_re.fullmatch(value):
        # Work with bytes here, since a UTF-8 character could be multiple bytes.
        value = _cookie_slash_re.sub(
            lambda m: _cookie_slash_map[m.group()], value.encode()
        ).decode("ascii")
        value = f'"{value}"'

    # Browsers will double-encode Unicode as UTF-8 then Latin-1. We do the same
    # for the key, the value was already escaped.
    buf = [f"{key.encode().decode('latin1')}={value}"]

    for k, v in (
        ("Domain", domain),
        ("Expires", expires),
        ("Max-Age", max_age),
        ("Secure", secure),
        ("HttpOnly", httponly),
        ("Path", path),
        ("SameSite", samesite),
        ("Partitioned", partitioned),
    ):
        if v is None or v is False:
            continue

        if v is True:
            buf.append(k)
            continue

        buf.append(f"{k}={v}")

    rv = "; ".join(buf)

    # Warn if the final value of the cookie is larger than the limit. If the cookie is
    # too large, then it may be silently ignored by the browser, which can be quite hard
    # to debug.
    cookie_size = len(rv)

    if max_size and cookie_size > max_size:
        value_size = len(value)
        warnings.warn(
            f"The '{key}' cookie is too large: the value was {value_size} bytes but the"
            f" header required {cookie_size - value_size} extra bytes. The final size"
            f" was {cookie_size} bytes but the limit is {max_size} bytes. Browsers may"
            " silently ignore cookies larger than this.",
            stacklevel=2,
        )

    return rv


def _is_byte_range_valid(
    start: int | None, stop: int | None, length: int | None
) -> bool:
    """Checks if a given byte content range is valid for the given length.

    .. deprecated:: 3.2
        Will be removed in Werkzeug 4.0. ``Range.from_header``,
        ``Range.make_content_range``, and ``ContentRange.from_header`` validate
        their values.

    .. versionadded:: 0.7
    """
    if (start is None) != (stop is None):
        return False
    elif start is None:
        return length is None or length >= 0
    elif length is None:
        return 0 <= start < stop  # type: ignore[operator]
    elif start >= stop:  # type: ignore[operator]
        return False
    return 0 <= start < length


# circular dependencies
from . import datastructures as ds  # noqa: E402

if not t.TYPE_CHECKING:

    def __getattr__(name: str) -> t.Any:
        import warnings

        if name == "HTTP_STATUS_CODES":
            warnings.warn(
                "The 'HTTP_STATUS_CODES' data is deprecated and will be removed in"
                " Werkzeug 4.0. Use Python's built-in 'http.HTTPStatus' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _HTTP_STATUS_CODES

        if name == "is_resource_modified":
            warnings.warn(
                "The 'is_resource_modified' function is deprecated and will be removed"
                " in Werkzeug 4.0. 'Response.apply_conditions' and"
                " 'Response.apply_range' perform their own checks.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _is_resource_modified

        if name == "is_byte_range_valid":
            warnings.warn(
                "The 'is_byte_range_valid' function is deprecated and will be"
                " removed in Werkzeug 4.0. 'Range.from_header',"
                " 'Range.make_content_range', and 'ContentRange.from_header'"
                " validate their values.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _is_byte_range_valid

        if name == "generate_etag":
            warnings.warn(
                "The 'generate_etag' function is deprecated and will be removed in"
                " Werkzeug 4.0. Use 'Response.add_etag' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _generate_etag

        if name == "remove_hop_by_hop_headers":
            warnings.warn(
                "The 'remove_hop_by_hop_headers' function is deprecated and will be"
                " removed in Werkzeug 4.0. Use 'is_hop_by_hop_header' to filter while"
                " building a new 'Headers' object.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _remove_hop_by_hop_headers

        if name == "remove_entity_headers":
            warnings.warn(
                "The 'remove_entity_headers' function is deprecated and will be removed"
                " in Werkzeug 4.0. Use 'Response' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _remove_entity_headers

        if name == "is_entity_header":
            warnings.warn(
                "The 'is_entity_header' function is deprecated and will be removed in"
                " Werkzeug 4.0. Use 'Response' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return _is_entity_header

        alts = {
            "dump_csp_header": "ContentSecurityPolicy.to_header",
            "parse_accept_header": "Accept.from_header",
            "parse_cache_control_header": "CacheControl.from_header",
            "parse_content_range_header": "ContentRange.from_header",
            "parse_csp_header": "ContentSecurityPolicy.from_header",
            "parse_etags": "ETagSet.from_header",
            "parse_if_range_header": "IfRange.from_header",
            "parse_range_header": "Range.from_header",
            "parse_set_header": "HeaderSet.from_header",
            "unquote_etag": "ETag.from_header",
            "quote_etag": "ETag.to_header",
        }

        if name in alts:
            warnings.warn(
                f"The '{name}' function is deprecated and will be removed in"
                f" Werkzeug 4.0. Use the '{alts[name]}' method instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            return globals()[f"_{name}"]

        raise AttributeError(name)
