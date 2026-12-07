"""Tests for pbrenamer.core.conversion — conversion tables."""

import json

import pytest

from pbrenamer.core.conversion import (
    ConversionTable,
    is_valid_name,
    match_key,
    parse,
    report,
    to_json,
)


@pytest.mark.parametrize("name", ["months", "a", "Lang2", "X9y"])
def test_valid_names(name):
    assert is_valid_name(name)


@pytest.mark.parametrize("name", ["", "2a", "a_b", "a-b", "é", "a b", " a"])
def test_invalid_names(name):
    assert not is_valid_name(name)


class TestMatchKey:
    def test_case_sensitive_is_identity(self):
        assert match_key("Février", True) == "Février"

    def test_ignores_case_and_diacritics(self):
        assert match_key("FÉVRIER", False) == match_key("fevrier", False)
        assert match_key("Nąme_With_Diacritçs", False) == "name_with_diacritcs"

    def test_casefold(self):
        assert match_key("STRASSE", False) == match_key("straße", False)
        assert match_key("Œuvre", False) == match_key("œuvre", False)


class TestLookup:
    def test_case_insensitive(self):
        table = ConversionTable(entries={"Février": "02"})
        assert table.lookup("fevrier") == "02"
        assert table.lookup("FÉVRIER") == "02"
        assert table.lookup("mars") is None

    def test_case_sensitive(self):
        table = ConversionTable(case=True, entries={"Février": "02"})
        assert table.lookup("Février") == "02"
        assert table.lookup("février") is None
        assert table.lookup("Fevrier") is None

    def test_defaults(self):
        table = ConversionTable()
        assert (table.case, table.error, table.entries) == (False, True, {})


class TestDuplicates:
    def test_case_insensitive(self):
        table = ConversionTable(entries={"Février": "1", "fevrier": "2", "x": "3"})
        assert table.duplicates() == {"Février", "fevrier"}

    def test_case_sensitive(self):
        table = ConversionTable(case=True, entries={"Février": "1", "fevrier": "2"})
        assert table.duplicates() == set()


class TestParse:
    def test_round_trip(self):
        tables = {
            "months": ConversionTable(entries={"January": "01"}),
            "Cams": ConversionTable(case=True, error=False, entries={"X": "y"}),
        }
        data = to_json(tables)
        assert data["months"] == {
            "case": False,
            "error": True,
            "lookup_table": {"January": "01"},
        }
        result = parse(json.dumps(data))
        assert result.problems == [] and result.readable
        assert result.usable_tables() == tables

    def test_defaults_when_options_absent(self):
        result = parse('{"t": {"lookup_table": {"a": "b"}}}')
        assert result.problems == []
        assert result.usable_tables() == {"t": ConversionTable(entries={"a": "b"})}

    def test_empty_object(self):
        result = parse("{}")
        assert (result.problems, result.tables, result.readable) == ([], {}, True)

    def test_invalid_json(self):
        result = parse('{"t": ')
        assert not result.readable and result.tables == {}
        assert len(result.problems) == 1
        assert "Invalid JSON" in result.problems[0] and "line 1" in result.problems[0]

    @pytest.mark.parametrize(
        ("text", "found"),
        [
            ("[]", "not a list [ … ]."),
            ('"x"', "not the text “x”."),
            ("3", "not the number 3."),
            ("1.5", "not the number 1.5."),
            ("true", "not true."),
            ("null", "not null."),
        ],
    )
    def test_not_an_object(self, text, found):
        result = parse(text)
        assert not result.readable
        (problem,) = result.problems
        assert problem.startswith("The file must hold the tables between braces")
        assert problem.endswith(found)

    def test_case_conflict(self):
        text = json.dumps(
            {"test13": {"lookup_table": {"january": "Jan", "January": "01"}}}
        )
        result = parse(text)
        assert result.readable
        assert result.problems == [
            "Table “test13”: “january”, “January” match the same text."
        ]
        assert result.tables["test13"].rows == [("january", "Jan"), ("January", "01")]
        assert result.usable_tables() == {}

    def test_no_conflict_when_case_sensitive(self):
        text = json.dumps(
            {"t": {"case": True, "lookup_table": {"january": "1", "January": "2"}}}
        )
        assert parse(text).problems == []

    def test_accent_conflict(self):
        text = json.dumps({"t": {"lookup_table": {"Février": "1", "fevrier": "2"}}})
        assert "match the same text" in parse(text).problems[0]

    def test_duplicate_json_keys(self):
        text = '{"t": {"lookup_table": {"a": "1", "a": "2"}}}'
        result = parse(text)
        assert result.problems == ["Table “t”: “a”, “a” match the same text."]
        assert result.tables["t"].rows == [("a", "1"), ("a", "2")]

    def test_table_defined_twice(self):
        result = parse('{"t": {}, "t": {}}')
        assert result.problems == ["Table “t” is defined more than once."]

    def test_option_key_twice(self):
        result = parse('{"t": {"case": true, "case": false}}')
        assert result.problems == ["Table “t”: the key “case” appears more than once."]

    @pytest.mark.parametrize(
        ("text", "problem"),
        [
            ('{"2bad": {}}', "“2bad” is not a valid table name"),
            (
                '{"t": [1]}',
                "Table “t” must be written between braces, as in "
                '{"lookup_table": {"January": "01"}}, not a list [ … ].',
            ),
            (
                '{"t": {"case": "yes"}}',
                "Table “t”: “case” must be true or false, not the text “yes”.",
            ),
            (
                '{"t": {"error": 0}}',
                "Table “t”: “error” must be true or false, not the number 0.",
            ),
            (
                '{"test13": {"lookup_table": []}}',
                "Table “test13”: “lookup_table” must list the entries between "
                'braces, as in {"January": "01", "February": "02"}, '
                "not a list [ … ].",
            ),
            (
                '{"t": {"lookup_table": {"a": 1}}}',
                "Table “t”: the replacement of “a” must be a text between double "
                'quotes, as in "01", not the number 1.',
            ),
            ('{"t": {"lookup_table": {"a": null}}}', 'as in "01", not null.'),
            ('{"t": {"lookup_table": {"a": {}}}}', "not an object { … }."),
            (
                '{"t": {"lookup_table": {"": "x"}}}',
                "Table “t”: an entry has an empty text to match.",
            ),
            ('{"t": {"lookuptable": {}}}', "Table “t”: unknown key “lookuptable”."),
        ],
    )
    def test_problems(self, text, problem):
        result = parse(text)
        assert result.readable
        assert len(result.problems) == 1 and problem in result.problems[0]
        assert result.usable_tables() == {}

    def test_all_problems_reported(self):
        result = parse('{"2bad": {}, "t": {"case": 1, "lookup_table": {"a": 2}}}')
        assert len(result.problems) == 3


def test_report():
    message = report("/p/conversion_tables.json", ["one", "two"])
    assert "/p/conversion_tables.json" in message
    assert "• one" in message and "• two" in message
    assert "Conversion Tables" in message
