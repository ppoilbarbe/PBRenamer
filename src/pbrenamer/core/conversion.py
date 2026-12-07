"""Conversion tables: map a text to a replacement value.

A table is used by a replacement field through its format, ``{1:%months%}``:
the field's value is looked up in the table ``months`` and replaced by the
matching value.  Tables belong to the profile (see ``settings``).
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field

_log = logging.getLogger(__name__)

NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")

# JSON keys of one table.
KEY_CASE = "case"
KEY_ERROR = "error"
KEY_ENTRIES = "lookup_table"


def is_valid_name(name: str) -> bool:
    """True when *name* is made of letters and digits and starts with a letter."""
    return bool(NAME_RE.match(name))


def match_key(text: str, case_sensitive: bool) -> str:
    """Return the key *text* is matched on.

    Case-sensitive tables match the text exactly; the others ignore case and
    diacritics.
    """
    if case_sensitive:
        return text
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold())
        if unicodedata.category(c) != "Mn"
    )


@dataclass(frozen=True)
class ConversionTable:
    """One conversion table: its options and its entries (match → value)."""

    case: bool = False
    error: bool = True
    entries: dict[str, str] = field(default_factory=dict)

    def _index(self) -> dict[str, str]:
        index = self.__dict__.get("_index_cache")
        if index is None:
            index = {}
            for key, value in self.entries.items():
                index.setdefault(match_key(key, self.case), value)
            # Frozen dataclass: cache through the instance dict.
            object.__setattr__(self, "_index_cache", index)
        return index

    def lookup(self, value: str) -> str | None:
        """Replacement value of *value*, or None when the table has no match."""
        return self._index().get(match_key(value, self.case))

    def duplicates(self) -> set[str]:
        """Entries whose match key is shared with another entry."""
        seen: dict[str, list[str]] = {}
        for key in self.entries:
            seen.setdefault(match_key(key, self.case), []).append(key)
        return {key for keys in seen.values() if len(keys) > 1 for key in keys}


@dataclass
class RawTable:
    """A table as read from the file: its rows may hold duplicates."""

    case: bool = False
    error: bool = True
    rows: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class LoadResult:
    """Outcome of reading the conversion tables file.

    *tables* holds what could be read, duplicates included, for the editor;
    *problems* describes everything wrong with the file (empty when valid);
    *readable* is False when nothing at all could be read from it.
    """

    tables: dict[str, RawTable] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    readable: bool = True

    def usable_tables(self) -> dict[str, ConversionTable]:
        """The tables to rename with: none at all while the file is invalid."""
        if self.problems:
            return {}
        return {
            name: ConversionTable(
                case=raw.case, error=raw.error, entries=dict(raw.rows)
            )
            for name, raw in self.tables.items()
        }


class _JsonObject(list):
    """Key/value pairs of a JSON object, duplicate keys kept."""


def _quoted(text: str) -> str:
    """*text* between quotation marks (translated: « » in French)."""
    return _("“{text}”").format(text=text)


def _found(value: object) -> str:
    """Describe the JSON value *value* for a message ("not a list [ … ]")."""
    if isinstance(value, _JsonObject):
        return _("an object { … }")
    if isinstance(value, list):
        return _("a list [ … ]")
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _("the text {text}").format(text=_quoted(value))
    if isinstance(value, int | float):
        return _("the number {number}").format(number=value)
    return "null"


def duplicate_groups(keys: list[str], case_sensitive: bool) -> list[list[str]]:
    """Groups of *keys* (in order) that match the same text."""
    groups: dict[str, list[str]] = {}
    for key in keys:
        groups.setdefault(match_key(key, case_sensitive), []).append(key)
    return [group for group in groups.values() if len(group) > 1]


def _parse_table(name: str, spec: object, problems: list[str]) -> RawTable | None:
    if not isinstance(spec, _JsonObject):
        problems.append(
            _(
                "Table {name} must be written between braces, as in"
                ' {{"lookup_table": {{"January": "01"}}}}, not {found}.'
            ).format(name=_quoted(name), found=_found(spec))
        )
        return None
    table = RawTable()
    seen_keys: set[str] = set()
    entries: object = _JsonObject()
    for key, value in spec:
        if key in seen_keys:
            problems.append(
                _("Table {name}: the key {key} appears more than once.").format(
                    name=_quoted(name), key=_quoted(key)
                )
            )
        seen_keys.add(key)
        if key in (KEY_CASE, KEY_ERROR):
            if isinstance(value, bool):
                setattr(table, key, value)
            else:
                problems.append(
                    _("Table {name}: {key} must be true or false, not {found}.").format(
                        name=_quoted(name), key=_quoted(key), found=_found(value)
                    )
                )
        elif key == KEY_ENTRIES:
            entries = value
        else:
            problems.append(
                _("Table {name}: unknown key {key}.").format(
                    name=_quoted(name), key=_quoted(key)
                )
            )
    if not isinstance(entries, _JsonObject):
        problems.append(
            _(
                "Table {name}: {key} must list the entries between braces, as"
                ' in {{"January": "01", "February": "02"}}, not {found}.'
            ).format(
                name=_quoted(name), key=_quoted(KEY_ENTRIES), found=_found(entries)
            )
        )
        return table
    for match, value in entries:
        if not match:
            problems.append(
                _("Table {name}: an entry has an empty text to match.").format(
                    name=_quoted(name)
                )
            )
        if not isinstance(value, str):
            problems.append(
                _(
                    "Table {name}: the replacement of {match} must be a text"
                    ' between double quotes, as in "01", not {found}.'
                ).format(name=_quoted(name), match=_quoted(match), found=_found(value))
            )
            continue
        table.rows.append((match, value))
    for group in duplicate_groups([m for m, _v in table.rows if m], table.case):
        problems.append(
            _("Table {name}: {entries} match the same text.").format(
                name=_quoted(name), entries=", ".join(map(_quoted, group))
            )
        )
    return table


def parse(text: str) -> LoadResult:
    """Read the JSON text of the conversion tables file, reporting every
    problem found."""
    result = LoadResult()
    try:
        data = json.loads(text, object_pairs_hook=_JsonObject)
    except json.JSONDecodeError as exc:
        result.readable = False
        result.problems.append(
            _("Invalid JSON: {error} (line {line}, column {column}).").format(
                error=exc.msg, line=exc.lineno, column=exc.colno
            )
        )
        return result
    if not isinstance(data, _JsonObject):
        result.readable = False
        result.problems.append(
            _(
                "The file must hold the tables between braces, as in"
                ' {{"months": {{"lookup_table": {{"January": "01"}}}}}},'
                " not {found}."
            ).format(found=_found(data))
        )
        return result
    for name, spec in data:
        if not is_valid_name(name):
            result.problems.append(
                _(
                    "{name} is not a valid table name (letters and digits,"
                    " starting with a letter)."
                ).format(name=_quoted(name))
            )
            continue
        if name in result.tables:
            result.problems.append(
                _("Table {name} is defined more than once.").format(name=_quoted(name))
            )
            continue
        table = _parse_table(name, spec, result.problems)
        if table is not None:
            result.tables[name] = table
    if result.problems:
        _log.debug("Conversion tables: %s", "; ".join(result.problems))
    return result


def report(path: str, problems: list[str]) -> str:
    """Message describing an invalid conversion tables file (GUI and CLI)."""
    lines = [
        _("The conversion tables file is invalid:"),
        path,
        "",
        *(f"• {problem}" for problem in problems),
        "",
        _(
            "No conversion table can be used until the file is fixed, by hand or"
            " with Profile → Conversion Tables…."
        ),
    ]
    return "\n".join(lines)


def to_json(tables: dict[str, ConversionTable]) -> dict:
    """Return the JSON form of *tables*."""
    return {
        name: {
            KEY_CASE: table.case,
            KEY_ERROR: table.error,
            KEY_ENTRIES: dict(table.entries),
        }
        for name, table in tables.items()
    }
