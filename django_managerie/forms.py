import argparse
from collections.abc import Callable, Mapping
from typing import Any

from django import forms
from django.contrib.admin.widgets import AdminRadioSelect

BOOLEAN_ACTIONS = (
    argparse._StoreTrueAction,
    argparse._StoreFalseAction,
    argparse._StoreConstAction,
)

FIELD_CLASS_MAP: Mapping[Any, type[forms.Field]] = {
    float: forms.FloatField,
    int: forms.IntegerField,
    str: forms.CharField,
    None: forms.CharField,
}

SINGLE_VALUE_NARGS = (None, argparse.OPTIONAL)
OPTIONAL_LIST_NARGS = (argparse.ZERO_OR_MORE, argparse.REMAINDER)


class ArgumentTypeField(forms.CharField):
    """
    Converts the value with an argument's `type` callable, like `argparse` does.
    """

    def __init__(self, *, argument_type: Callable[[str], Any], argument_default: Any, **kwargs) -> None:
        super().__init__(**kwargs)
        self.argument_type = argument_type
        self.argument_default = argument_default

    def clean(self, value: Any) -> Any:
        value = super().clean(value)
        if value in self.empty_values:
            # argparse only converts string defaults; `SUPPRESS` is a string, but not a value.
            if isinstance(self.argument_default, str) and self.argument_default != argparse.SUPPRESS:
                return self.convert(self.argument_default)
            return self.argument_default
        return self.convert_input(value)

    def convert_input(self, value: str) -> Any:
        return self.convert(value)

    def convert(self, value: str) -> Any:
        try:
            return self.argument_type(value)
        except argparse.ArgumentTypeError as exc:
            raise forms.ValidationError(str(exc)) from exc
        except (TypeError, ValueError) as exc:
            type_name = getattr(self.argument_type, "__name__", repr(self.argument_type))
            raise forms.ValidationError(f"Invalid {type_name} value: {value!r}") from exc


class ArgumentListField(ArgumentTypeField):
    """
    Takes one value per line, for arguments whose `nargs` makes `argparse` return a list.
    """

    def __init__(self, *, nargs: int | str, help_text: str | None = None, **kwargs) -> None:
        self.nargs = nargs
        hint = f"Enter {nargs} value(s), one per line." if isinstance(nargs, int) else "Enter one value per line."
        kwargs.setdefault("widget", forms.Textarea(attrs={"rows": nargs if isinstance(nargs, int) else 4}))
        super().__init__(help_text=(f"{help_text} {hint}" if help_text else hint), **kwargs)
        self.strip = False  # Lines are stripped separately, so line numbers in errors stay correct

    def prepare_value(self, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return "\n".join(str(v) for v in value)
        return value

    def to_python(self, value: Any) -> Any:
        value = super().to_python(value)
        return value if value.strip() else ""

    def convert_input(self, value: str) -> list[Any]:
        values = []
        errors = []
        lines = [(number, line.strip()) for number, line in enumerate(value.splitlines(), 1) if line.strip()]
        for number, line in lines:
            try:
                values.append(self.convert(line))
            except forms.ValidationError as exc:
                errors.append(f"Line {number}: {exc.message}")
        if isinstance(self.nargs, int) and len(lines) != self.nargs:
            errors.append(f"Expected {self.nargs} value(s), got {len(lines)}")
        if errors:
            raise forms.ValidationError(errors)
        return values


class ArgumentParserForm(forms.Form):
    IGNORED_DESTS = {  # noqa: RUF012
        "force_color",
        "no_color",
        "pythonpath",
        "settings",
        "traceback",
    }

    def __init__(self, *, parser: argparse.ArgumentParser, **kwargs) -> None:
        super().__init__(**kwargs)
        self.parser = parser
        for action in self.parser._actions:
            self._process_action(action)

    def _process_action(self, action: argparse.Action) -> None:
        if isinstance(action, argparse._HelpAction):
            return
        if action.dest in self.IGNORED_DESTS:
            return
        field_cls: type[forms.Field] | None = None
        field_kwargs: dict[str, Any] = {
            "initial": None if action.default == argparse.SUPPRESS else action.default,
            "label": action.dest.replace("_", " ").title(),
            "help_text": action.help,
            "required": action.required,
        }
        if isinstance(action, BOOLEAN_ACTIONS):
            field_cls = forms.BooleanField
        elif isinstance(action, argparse._StoreAction):
            if action.choices:
                # Choices are rendered as strings; coerce the selected one back to the argument's type
                field_cls = forms.TypedChoiceField
                field_kwargs["coerce"] = action.type or str
                try:
                    if len(action.choices) < 10:  # type: ignore[arg-type]
                        field_kwargs["widget"] = AdminRadioSelect
                except Exception:  # Might not be len-able, so don't crash  # noqa: BLE001, S110
                    pass
                field_kwargs["choices"] = [(str(c), str(c)) for c in action.choices]
            else:
                field_cls, extra_kwargs = self._get_value_field(action)
                field_kwargs.update(extra_kwargs)
        if field_cls:
            self.fields[action.dest] = field_cls(**field_kwargs)

        # TODO: Probably support for more fields :)

    def _get_value_field(self, action: argparse.Action) -> tuple[type[forms.Field], dict[str, Any]]:
        is_list = action.nargs not in SINGLE_VALUE_NARGS
        if not is_list and action.type in FIELD_CLASS_MAP:
            return FIELD_CLASS_MAP[action.type], {}
        kwargs = {
            "argument_type": action.type or str,
            "argument_default": action.default,
        }
        if not is_list:
            return ArgumentTypeField, kwargs
        kwargs["nargs"] = action.nargs
        if action.nargs in OPTIONAL_LIST_NARGS and not action.option_strings:
            kwargs["required"] = False  # Some Python versions mark these as required
            if action.default is None:
                kwargs["argument_default"] = []  # Like argparse does for omitted positionals
        return ArgumentListField, kwargs

    def clean(self) -> dict[str, Any]:
        cleaned_data = super().clean() or self.cleaned_data
        for action in self.parser._actions:
            # Like argparse, leave out arguments that have no value and a suppressed default
            if action.default == argparse.SUPPRESS and cleaned_data.get(action.dest) in (None, "", argparse.SUPPRESS):
                cleaned_data.pop(action.dest, None)
        return cleaned_data
