import argparse
import datetime
import pathlib

import pytest

from django_managerie.forms import ArgumentParserForm

date = datetime.date.fromisoformat


def get_form(value, *args, **kwargs):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(*args, **kwargs)
    return ArgumentParserForm(parser=parser, data={"x": value})


@pytest.mark.parametrize("type", [None, str, int, float, date])
def test_suppressed_default(type):
    form = get_form("", "--x", type=type, default=argparse.SUPPRESS)
    assert "SUPPRESS" not in form.as_p()
    assert form.is_valid(), form.errors
    assert form.cleaned_data == {}


def test_suppressed_default_with_value():
    form = get_form("2026-12-01", "--x", type=date, default=argparse.SUPPRESS)
    assert form.is_valid(), form.errors
    assert form.cleaned_data == {"x": datetime.date(2026, 12, 1)}


@pytest.mark.parametrize(
    ("value", "argv", "kwargs"),
    [
        ("a\r\n\r\n  b c \r\n", ["a", "b c"], {"nargs": "+", "type": pathlib.Path}),
        ("a", ["a"], {"nargs": "+"}),
        ("C:\\temp\nit's", ["C:\\temp", "it's"], {"nargs": "+"}),
        (" \r\n ", [], {"nargs": "*"}),
        ("1\n2", ["1", "2"], {"nargs": 2, "type": int}),
        ("2026-12-01", ["2026-12-01"], {"nargs": "*", "type": date}),
        ("2026-12-01", ["2026-12-01"], {"nargs": "?", "type": date}),
        ("", [], {"nargs": "*"}),
        ("", [], {"nargs": "*", "default": [1]}),
        ("", [], {"nargs": "*", "default": argparse.SUPPRESS}),
    ],
)
@pytest.mark.parametrize("name", ["x", "--x"])
def test_nargs_matches_argparse(name, value, argv, kwargs):
    form = get_form(value, name, **kwargs)
    assert form.is_valid(), form.errors
    if argv and name == "--x":
        argv = ["--x", *argv]
    assert form.cleaned_data == vars(form.parser.parse_args(argv))


@pytest.mark.parametrize(
    ("value", "messages"),
    [
        ("1", ["Expected 2 value(s), got 1"]),
        ("\n1\n\nb", ["Line 4: Invalid int value: 'b'"]),
        ("a\nb", ["Line 1: Invalid int value: 'a'", "Line 2: Invalid int value: 'b'"]),
        ("1 2", ["Line 1: Invalid int value: '1 2'", "Expected 2 value(s), got 1"]),
    ],
)
def test_nargs_errors(value, messages):
    assert get_form(value, "--x", nargs=2, type=int).errors == {"x": messages}


def test_list_default_is_rendered_as_lines():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--x", nargs="+", default=["a", "b c"])
    assert ArgumentParserForm(parser=parser)["x"].value() == "a\nb c"
