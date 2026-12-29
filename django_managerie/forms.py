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
            value = self.argument_default
            if not isinstance(value, str):  # argparse only converts string defaults
                return value
        try:
            return self.argument_type(value)
        except argparse.ArgumentTypeError as exc:
            raise forms.ValidationError(str(exc)) from exc
        except (TypeError, ValueError) as exc:
            type_name = getattr(self.argument_type, "__name__", repr(self.argument_type))
            raise forms.ValidationError(f"Invalid {type_name} value: {value!r}") from exc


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
        field_kwargs = {
            "initial": action.default,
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
            elif action.type in FIELD_CLASS_MAP:
                field_cls = FIELD_CLASS_MAP[action.type]
            else:
                field_cls = ArgumentTypeField
                field_kwargs["argument_type"] = action.type
                field_kwargs["argument_default"] = action.default
        if field_cls:
            self.fields[action.dest] = field_cls(**field_kwargs)

        # TODO: Probably support for more fields :)
