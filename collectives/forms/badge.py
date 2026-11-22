"""Module containing forms for updating user information"""

from datetime import date

from flask import request
from flask_login import current_user
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileRequired
from wtforms import (
    FieldList,
    FileField,
    HiddenField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    ValidationError,
)
from wtforms_alchemy import ModelForm

from collectives.forms.activity_type import ActivityTypeSelectionForm
from collectives.forms.order import OrderedModelForm
from collectives.forms.utils import coerce_optional
from collectives.models import (
    ActivityType,
    Badge,
    BadgeCustomLevel,
    BadgeIds,
)


def compute_default_expiration_date(
    badge_id: BadgeIds | None = None,
    level: int | None = None,
    attribution_date: date | None = None,
) -> date | None:
    """Compute the default expiration date for a badge"""
    # For now, the default expiration date is hard-coded.
    # It could be managable in the admin panel in a next version
    # NB: when we are after the default hard-coded date, but still in the same year,
    # then increment the year

    if attribution_date is None:
        attribution_date = date.today()

    if badge_id and level in badge_id.levels():
        level_desc = badge_id.levels()[level]
        return level_desc.expiry_date(from_date=attribution_date)

    default_date = date(attribution_date.year, 9, 30)
    if attribution_date >= default_date:
        default_date = date(default_date.year + 1, default_date.month, default_date.day)
    return default_date


class BadgeForm(OrderedModelForm, ActivityTypeSelectionForm):
    """Form for administrators to add badges to users"""

    class Meta:
        """Fields to expose"""

        model = Badge
        exclude = ["creation_time"]

    submit = SubmitField("Ajouter")

    level = SelectField("Niveau", choices=[], coerce=coerce_optional(int))

    badge_id = SelectField("Badge", choices=BadgeIds.choices(), coerce=BadgeIds.coerce)

    field_order = ["badge_id", "activity_id", "level", "*"]

    def __init__(self, *args, badge_ids: list[BadgeIds] = None, **kwargs):
        """Overloaded constructor populating activity list"""

        if not badge_ids:
            badge_ids = list(BadgeIds)

        if "no_enabled" not in kwargs:
            kwargs["no_enabled"] = any(
                not badge_id.requires_activity() for badge_id in badge_ids
            )

        super().__init__(*args, **kwargs)

        self.badge_id.choices = [
            (badge_id.value, badge_id.display_name()) for badge_id in badge_ids
        ]

        if badge_ids is not None and len(badge_ids) == 1:
            self.badge_id.data = badge_ids[0]

        if "expiration_date" not in request.form:
            badge = kwargs.get("obj", None)
            if badge:
                self.expiration_date.data = compute_default_expiration_date(
                    badge.badge_id, badge.level
                )
            else:
                self.expiration_date.data = compute_default_expiration_date()

        if self.badge_id.data:
            if self.badge_id.data.requires_level():
                levels = self.badge_id.data.levels()
                self.level.choices = [(k, desc.name) for k, desc in levels.items()]
            else:
                if self.level.data:
                    self.level.choices = [(self.level.data, self.level.data)]
                else:
                    self.level.choices = [("", "Aucun")]
                self.level.validate_choice = False

    def validate_activity_id(self, field):
        """WTFForms validator function that make sure the activity_id field is not set
        if the selected badge is not related to an activity"""
        badge_id = self.badge_id.coerce(self.badge_id.data)
        if badge_id is not None:
            if not badge_id.accepts_activity():
                field.data = None
            if badge_id.requires_activity() and not field.data:
                raise ValidationError(
                    "Ce type de badge nécessite une activité associée."
                )

    def validate_level(self, field):
        """WTFForms validator function that make sure the level is consistent"""
        badge_id = BadgeIds(int(self.badge_id.data))
        levels = badge_id.levels()

        if not badge_id.requires_level():
            return

        level = self.level.coerce(field.data)
        if level not in levels:
            raise ValidationError(f"Niveau invalide: {level}")

        level_desc = levels[level]
        if not level_desc.is_compatible_with_activity(self.activity_id.data):
            raise ValidationError(
                f"Le choix '{level_desc.name}' est spécifique à l'activité '{level_desc.activity_name()}'"
            )


class RenewBadgeForm(ModelForm, FlaskForm):
    """Form for administrators to add badges to users"""

    class Meta:
        """Fields to expose"""

        model = Badge
        only = ["expiration_date"]

    submit = SubmitField("Renouveler")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if "expiration_date" not in request.form:
            badge = kwargs.get("obj", None)
            if badge:
                self.expiration_date.data = compute_default_expiration_date(
                    badge.badge_id, badge.level
                )
            else:
                self.expiration_date.data = compute_default_expiration_date()


class AddBadgeForm(BadgeForm):
    """Form for supervisors to add badges to Users"""

    user_id = HiddenField(id="user-search-resultid")
    user_search = StringField(
        "Adhérent",
        render_kw={
            "autocomplete": "off",
            "class": "search-input",
            "placeholder": "Nom...",
        },
    )

    csv_file = FileField(
        "Fichier",
        description=(
            "Fichier CSV avec une ligne par adhérent à qui attribuer le badge. "
            "Chaque ligne doit au moins contenir le numéro de licence, et optionellement, "
            "la date d'attribution, l'activité associée au badge, et le niveau du badge. "
            "Si ceux-ci ne sont pas fournis, les valeurs du formulaire seront utilisées"
        ),
    )
    """ CSV file of users to add the badge to. Excel files are rejected, see
    :py:func:`is_excel_file`."""

    def __init__(self, *args, badge_type: str = "badge", **kwargs):
        """Overloaded constructor populating activity list.

        :param badge_type: The type of badge to be displayed in submit label"""

        if current_user.is_hotline():
            activity_list = ActivityType.get_all_types()
        else:
            activity_list = current_user.get_supervised_activities()

        submit_label = f"Ajouter un {badge_type}"
        kwargs["expiration_date"] = compute_default_expiration_date()

        super().__init__(
            *args,
            activity_list=activity_list,
            submit_label=submit_label,
            **kwargs,
        )


class CompetencyBadgeForm(ActivityTypeSelectionForm):
    """Form for leaders to add practitioner badges to users"""

    level = SelectField(
        "Niveau",
        coerce=int,
        validators=[InputRequired()],
        choices=[],
    )

    def __init__(self, badge_id: BadgeIds, *args, **kwargs):
        """Overloaded constructor populating activity list"""

        led_activities = {
            a.id: a for a in current_user.get_organizable_activities(need_leader=True)
        }

        super().__init__(
            activity_list=led_activities.values(),
            submit_label="Attribuer",
            *args,
            **kwargs,
        )

        self.badge_id = badge_id
        self.submit.name = str(badge_id)

        if badge_id == BadgeIds.Practitioner:
            self.level.choices = [(0, "Aucun")] + [
                (k, f"{desc.name} ({desc.abbrev})")
                for k, desc in badge_id.levels().items()
                if desc.activity_id is None or desc.activity_id in led_activities
            ]
        else:
            self.level.choices = [
                (k, f"{desc.name} ({desc.activity_name()})")
                for k, desc in badge_id.levels().items()
                if desc.activity_id is None or desc.activity_id in led_activities
            ]
            del self.activity_id

    def empty(self) -> bool:
        """Returns True if the form has no selectable level"""
        return len(self.level.choices) == 0

    def validate_level(self, field):
        """WTFForms validator function that make sure the level field is not set
        if the selected badge has not meaningful levels"""
        badge_id = self.badge_id
        levels = badge_id.levels()

        if not field.data:
            field.data = None
            return

        level = int(field.data)
        if level not in levels:
            raise ValidationError("Niveau invalide")

        if self.activity_id is not None:
            level_desc = levels[level]
            if not level_desc.is_compatible_with_activity(self.activity_id.data):
                raise ValidationError(
                    f"Le choix '{level_desc.name}' est spécifique à l'activité '{level_desc.activity_name()}'"
                )


class BadgeCustomLevelForm(OrderedModelForm):
    """Form for activity supervisors to add or edit custom badge levels"""

    class Meta:
        """Fields to expose"""

        model = BadgeCustomLevel
        exclude = ["badge_id", "level"]

    activity_id = SelectField("Activité", choices=[], coerce=coerce_optional(int))

    submit = SubmitField("Enregistrer")

    field_order = [
        "name",
        "abbrev",
        "activity_id",
        "*",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        supervised_activities = current_user.get_supervised_activities()
        self.activity_id.choices = [("", "N'importe quelle activité")] + [
            (activity.id, activity.name) for activity in supervised_activities
        ]


class BadgeCustomPractitionerLevelForm(ActivityTypeSelectionForm):
    """Form for setting custom names for practitioner badge levels"""

    level_names = FieldList(
        label="Intitulés des niveaux de pratique",
        unbound_field=StringField(),
        min_entries=len(BadgeIds.Practitioner.levels()),
        max_entries=len(BadgeIds.Practitioner.levels()),
    )

    def __init__(self, activity_list, *args, **kwargs):
        """Overloaded  constructor"""

        super().__init__(
            *args, activity_list=activity_list, submit_label="Modifier", **kwargs
        )

        default_levels = BadgeIds.Practitioner.levels()
        for level_name, (level, level_desc) in zip(
            self.level_names, default_levels.items()
        ):
            level_name.label = level_desc.name
            level_name.id = f"{self.level_names.id}-{level}"
            level_name.name = f"{self.level_names.id}-{level}"
            if not request.form:
                level_name.data = level_desc.name


EXCEL_EXTENSIONS = (".xlsx", ".xls")
""" Extensions of Excel files."""

_ZIP_SIGNATURE = b"PK\x03\x04"
""" First bytes of ``.xlsx`` files, which are zip archives."""


def is_excel_file(file_storage) -> bool:
    """Whether an uploaded file is an Excel file rather than a CSV file.

    Used to reject Excel files, such as FFCAM extranet exports, uploaded in
    place of CSV files. Detection relies on the file content, and on the file
    name for older ``.xls`` files.

    :param file_storage: the uploaded file
    :type file_storage: :py:class:`werkzeug.datastructures.FileStorage`
    :return: True for an Excel file
    """
    if (file_storage.filename or "").lower().endswith(EXCEL_EXTENSIONS):
        return True
    stream = file_storage.stream
    position = stream.tell()
    signature = stream.read(len(_ZIP_SIGNATURE))
    stream.seek(position)
    return signature == _ZIP_SIGNATURE


class ExtranetImportUploadForm(FlaskForm):
    """Form for supervisors to upload an FFCAM extranet export of competency
    groups or practitioner levels, before choosing the badges to grant for each
    group or level."""

    export_file = FileField(
        "Export extranet FFCAM (.xlsx)",
        description=(
            "Fichier Excel des « Groupes de compétences » ou des « Niveaux de "
            "pratique validés » exporté de l'extranet. Le badge à attribuer pour "
            "chaque groupe ou niveau sera choisi à l'étape suivante."
        ),
        validators=[
            FileRequired("Veuillez sélectionner un fichier."),
            FileAllowed(["xlsx"], "Le fichier doit être un export Excel (.xlsx)."),
        ],
        render_kw={"accept": ".xlsx"},
    )
    submit = SubmitField("Analyser le fichier")


class ExtranetImportMappingForm(FlaskForm):
    """Form for supervisors to choose the badge to grant for each group of an
    FFCAM extranet export (competency group or practitioner level).

    Use :py:meth:`build` to create it, as it has one select field per group."""

    payload = HiddenField(validators=[DataRequired()])
    submit = SubmitField("Importer les badges")

    @classmethod
    def build(
        cls,
        groups: list[str],
        choices: dict[str, list[tuple[str, str]]],
        defaults: list[str],
        **kwargs,
    ) -> "ExtranetImportMappingForm":
        """Creates a form with one select field per group.

        Fields are named ``group_<i>``, ``i`` being the index of the group in
        ``groups``.

        :param groups: groups of the export
        :param choices: choices of the select fields, grouped by category
        :param defaults: default choice for each group
        :param kwargs: passed to the form constructor
        :return: the form instance
        """

        class MappingForm(cls):
            """Form with one select field per group"""

        for i, group in enumerate(groups):
            setattr(
                MappingForm,
                f"group_{i}",
                SelectField(group, choices=choices, default=defaults[i]),
            )

        form = MappingForm(**kwargs)
        form.group_names = groups
        return form

    def group_fields(self) -> list[tuple[str, SelectField]]:
        """:return: list of (group, select field)"""
        return [(group, self[f"group_{i}"]) for i, group in enumerate(self.group_names)]
