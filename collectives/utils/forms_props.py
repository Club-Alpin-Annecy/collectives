"""Helpers to serialize WTForms forms and flash messages as React island props."""

from collections.abc import Mapping
from typing import Any

from flask import get_flashed_messages
from markupsafe import Markup
from wtforms.validators import Email

SKIPPED_FIELD_TYPES = frozenset({"CSRFTokenField", "SubmitField"})
"""WTForms field types exposed at the top level instead of inside ``fields``."""

SUBMIT_FIELD_NAMES = ("submit", "submit_button")
"""Conventional attribute names for the primary submit button on forms."""


def _is_email_field(field: Any) -> bool:
    """Return True when a field should render as an HTML email input."""
    if field.type == "EmailField":
        return True
    if field.type != "StringField":
        return False
    return any(isinstance(validator, Email) for validator in field.validators)


def _field_input_type(field: Any) -> str:
    """Map a WTForms field to an HTML input type string."""
    if field.type == "PasswordField":
        return "password"
    if field.type == "DateField":
        return "date"
    if field.type == "BooleanField":
        return "checkbox"
    if field.type == "SelectField":
        return "select"
    if field.type == "HiddenField":
        return "hidden"
    if _is_email_field(field):
        return "email"
    return "text"


def _serialize_choices(field: Any) -> tuple[list[dict[str, str]], str]:
    """Extract select options and the currently selected option value."""
    choices: list[dict[str, str]] = []
    selected_value = ""
    for choice in field.iter_choices():
        # WTForms 3.1+ yields (value, label, selected, render_kw).
        value, label, selected = choice[0], choice[1], choice[2]
        value_str = "" if value is None else str(value)
        choices.append({"value": value_str, "label": str(label)})
        if selected:
            selected_value = value_str
    return choices, selected_value


def _serialize_value(field: Any, input_type: str, keep_password: bool) -> str | bool:
    """Return the JSON-safe value for a serialized form field."""
    if input_type == "password":
        if keep_password and field.data is not None:
            return str(field.data)
        return ""
    if input_type == "checkbox":
        return bool(field.data)
    if input_type == "date":
        if field.data is not None and hasattr(field.data, "isoformat"):
            return field.data.isoformat()
        if field.raw_data:
            return str(field.raw_data[0])
        return ""
    if field.data is None:
        return ""
    return str(field.data)


def _serialize_field(
    field: Any,
    keep_password: bool,
    override: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize a single WTForms field into a JSON-compatible dictionary."""
    render_kw = field.render_kw or {}
    input_type = _field_input_type(field)

    choices: list[dict[str, str]] | None = None
    if input_type == "select":
        choices, value = _serialize_choices(field)
    else:
        value = _serialize_value(field, input_type, keep_password)

    label_text = field.label.text
    field_props: dict[str, Any] = {
        "name": field.name,
        "id": field.id,
        "type": input_type,
        "label": str(label_text),
        "labelIsHtml": isinstance(label_text, Markup),
        "value": value,
        "errors": [str(error) for error in field.errors],
        "required": bool(field.flags.required),
        "description": str(field.description) if field.description else "",
    }

    autocomplete = render_kw.get("autocomplete")
    if autocomplete is not None:
        field_props["autocomplete"] = str(autocomplete)

    input_mode = render_kw.get("inputmode")
    if input_mode is not None:
        field_props["inputMode"] = str(input_mode)

    placeholder = render_kw.get("placeholder")
    if placeholder is not None:
        field_props["placeholder"] = str(placeholder)

    pattern = render_kw.get("pattern")
    if pattern is not None:
        field_props["pattern"] = str(pattern)

    if render_kw.get("passsword-reveal") or render_kw.get("password-reveal"):
        field_props["passwordReveal"] = True

    class_name = render_kw.get("class")
    if class_name is not None:
        field_props["className"] = str(class_name)

    aria_hidden = render_kw.get("aria-hidden")
    if aria_hidden is not None:
        field_props["ariaHidden"] = str(aria_hidden)

    if "tabindex" in render_kw:
        field_props["tabIndex"] = int(render_kw["tabindex"])

    if choices is not None:
        field_props["choices"] = choices

    if override:
        field_props.update(override)

    return field_props


def _extract_csrf_token(form: Any) -> str:
    """Return the CSRF token string from a Flask-WTF form, if present."""
    csrf_field = getattr(form, "csrf_token", None)
    if csrf_field is None:
        return ""
    token = getattr(csrf_field, "current_token", None) or csrf_field.data
    return str(token) if token else ""


def _extract_submit(form: Any) -> tuple[str | None, str | None]:
    """Return ``(name, label)`` for the form's submit button, if any."""
    for name in SUBMIT_FIELD_NAMES:
        submit_field = getattr(form, name, None)
        if submit_field is not None:
            return submit_field.name, str(submit_field.label.text)
    return None, None


def serialize_form(
    form: Any,
    action: str = "",
    form_id: str = "basic_form",
    keep_password: bool = False,
    field_overrides: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Serialize a WTForms form into JSON-compatible props for a React island.

    Password values are never included unless ``keep_password`` is explicitly
    set to ``True`` (used when the user must disambiguate between multiple
    accounts sharing the same e-mail and password).

    Args:
        form: Bound or unbound WTForms/Flask-WTF form instance.
        action: Form submission URL (preserving query parameters like ``?next=``).
        form_id: HTML ``id`` attribute for the rendered ``<form>`` element.
        keep_password: Whether to echo password field values in the output.
        field_overrides: Optional mapping of field name to presentation overrides
            (e.g. label, placeholder, autocomplete, inputMode).

    Returns:
        Dictionary suitable for passing to ``react_island(..., props=...)``.
    """
    overrides = field_overrides or {}
    fields = [
        _serialize_field(field, keep_password, overrides.get(field.name))
        for field in form
        if field.type not in SKIPPED_FIELD_TYPES
    ]
    submit_name, submit_label = _extract_submit(form)
    generic_error = getattr(form, "generic_error", None)

    return {
        "id": form_id,
        "action": action,
        "method": "post",
        "csrfToken": _extract_csrf_token(form),
        "genericError": str(generic_error) if generic_error else None,
        "fields": fields,
        "submitName": submit_name,
        "submitLabel": submit_label,
    }


def get_flashed_messages_props() -> list[dict[str, Any]]:
    """Return pending Flask flash messages as JSON-compatible island props.

    Pops flashes from the session like ``get_flashed_messages()`` in Jinja.
    Because Flask caches flashes on the current request context, templates
    rendering these props must also suppress ``base.html``'s flash block.
    Only trusted :class:`markupsafe.Markup` messages are marked ``isHtml=True``.

    Returns:
        List of ``{"category", "text", "isHtml"}`` dictionaries.
    """
    return [
        {
            "category": "info" if not category or category == "message" else category,
            "text": str(message),
            "isHtml": isinstance(message, Markup),
        }
        for category, message in get_flashed_messages(with_categories=True)
    ]
