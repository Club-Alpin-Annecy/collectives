"""Module containing forms for updating user information"""

from datetime import date

from flask import request
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import (
    FieldList,
    FileField,
    HiddenField,
    SelectField,
    SelectMultipleField,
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
from collectives.forms.order import OrderedForm, OrderedModelForm
from collectives.forms.utils import coerce_optional
from collectives.models import (
    ActivityType,
    Badge,
    BadgeCustomLevel,
    BadgeIds,
    db,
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


class ExportBadgeForm(OrderedForm, ActivityTypeSelectionForm):
    """Form to export badges of a given type, activity and level"""

    badge_id = SelectField("Badge", coerce=coerce_optional(BadgeIds.coerce))
    level = SelectField("Niveau", coerce=coerce_optional(int), validate_choice=False)

    field_order = ["badge_id", "activity_id", "level", "*"]

    def __init__(self, *args, badge_ids: list[BadgeIds], **kwargs):
        """Overloaded constructor populating badge list

        The badge type can only be selected if there are several, and the level
        only if at least one of them requires a level.

        :param badge_ids: The types of badge which can be exported
        """
        super().__init__(*args, prefix="export", all_enabled=True, **kwargs)
        self.badge_id.choices = [("", "Tous badges")] + [
            (badge_id.value, badge_id.display_name()) for badge_id in badge_ids
        ]
        if len(badge_ids) == 1:
            del self.badge_id
        if not any(badge_id.requires_level() for badge_id in badge_ids):
            del self.level


class BulkDeleteBadgeForm(OrderedForm, ActivityTypeSelectionForm):
    """Form to delete all the badges of a given type and level.

    Practice level badges are those of the selected activity. Skill badges are
    those of the selected skill, whatever their activity: the activity field
    does not apply to them.

    Deletion takes two steps: the form is first submitted with
    :py:attr:`submit`, which only displays the badges to delete, then with
    :py:attr:`confirm`, along with the number of badges to delete typed in
    :py:attr:`confirmation`.
    """

    badge_id = SelectField("Badge", coerce=BadgeIds.coerce)
    activity_id = SelectField(
        "Activité", coerce=coerce_optional(int), validate_choice=False
    )
    level = SelectField(
        "Niveau",
        coerce=coerce_optional(int),
        validate_choice=False,
        validators=[InputRequired()],
    )
    confirmation = StringField(
        "Nombre de badges à supprimer",
        description="Saisissez le nombre de badges qui vont être supprimés "
        "pour confirmer la suppression.",
        render_kw={"autocomplete": "off"},
    )
    confirm = SubmitField("Supprimer définitivement ces badges")

    field_order = ["badge_id", "activity_id", "level", "*"]

    def __init__(self, *args, badge_ids: list[BadgeIds], **kwargs):
        """Overloaded constructor populating badge and activity lists

        As in :py:class:`AddBadgeForm`, the activities are those the user
        supervises (all for hotline users).

        :param badge_ids: The types of badge which can be deleted. Only those
            requiring a level are kept.
        """
        if current_user.is_hotline():
            activity_list = ActivityType.get_all_types()
        else:
            activity_list = current_user.get_supervised_activities()

        super().__init__(
            *args,
            prefix="bulk_delete",
            activity_list=activity_list,
            submit_label="Supprimer...",
            **kwargs,
        )
        self.badge_id.choices = [
            (badge_id.value, badge_id.display_name())
            for badge_id in badge_ids
            if badge_id.requires_level()
        ]

    def skill_level_choices(self) -> list[tuple[int, str]]:
        """:return: the skills whose badges the user may delete, as
        (level, label) choices: those without activity, and those of the
        selectable activities"""
        activity_ids = set(self.activity_ids())
        levels = BadgeIds.Skill.levels(include_deprecated=True)
        choices = [
            (level, f"{desc.name} ({desc.activity_name()})")
            for level, desc in levels.items()
            if desc.activity_id is None or desc.activity_id in activity_ids
        ]
        return sorted(choices, key=lambda choice: choice[1].lower())

    def validate_activity_id(self, field):
        """WTFForms validator function that makes sure a selectable activity
        is selected for practice level badges, and ignores the activity of
        skill badges"""
        badge_id = self.badge_id.data
        if not isinstance(badge_id, BadgeIds):
            return
        if not badge_id.requires_activity():
            field.data = None
        elif field.data not in self.activity_ids():
            raise ValidationError("Veuillez choisir une activité.")

    def validate_level(self, field):
        """WTFForms validator function that makes sure the level exists for the
        selected badge type and activity"""
        badge_id = self.badge_id.data
        if not isinstance(badge_id, BadgeIds):
            return
        if badge_id == BadgeIds.Skill:
            valid = field.data in dict(self.skill_level_choices())
        else:
            activity_id = self.activity_id.data
            level_desc = badge_id.level(field.data, activity_id=activity_id)
            valid = level_desc is not None and level_desc.is_compatible_with_activity(
                activity_id
            )
        if not valid:
            raise ValidationError("Niveau invalide pour ce badge et cette activité")

    def is_confirmed(self, count: int) -> bool:
        """Whether the deletion of the badges was confirmed.

        :param count: the number of badges to delete
        :return: True if :py:attr:`confirm` was pressed and the typed number
            matches ``count``
        """
        typed = (self.confirmation.data or "").strip()
        return bool(self.confirm.data) and count > 0 and typed == str(count)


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
            "Fichier CSV ou export Excel de l'extranet FFCAM, avec une ligne par "
            "adhérent à qui attribuer un badge. Le badge de chaque groupe de lignes "
            "sera choisi à l'étape suivante."
        ),
    )
    """ File of users to add badges to: a CSV file or an FFCAM extranet export
    (see :py:mod:`collectives.utils.badge_import`). Its name is kept for
    compatibility."""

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
                (k, desc.tagged_name())
                for k, desc in badge_id.levels().items()
                if desc.activity_id is None or desc.activity_id in led_activities
            ]
        else:
            self.level.choices = [
                (k, f"{desc.tagged_name()} ({desc.activity_name()})")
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

    supersedes_ids = SelectMultipleField(
        "Supérieure à",
        choices=[],
        coerce=int,
        description="Spécialisations que celle-ci englobe. "
        "Sert uniquement à l'affichage.",
    )

    submit = SubmitField("Enregistrer")

    field_order = [
        "name",
        "abbrev",
        "activity_id",
        "supersedes_ids",
        "*",
    ]

    def __init__(self, *args, obj: BadgeCustomLevel | None = None, **kwargs):
        super().__init__(*args, obj=obj, **kwargs)
        self.custom_level = obj

        supervised_activities = current_user.get_supervised_activities()
        self.activity_id.choices = [("", "N'importe quelle activité")] + [
            (activity.id, activity.name) for activity in supervised_activities
        ]

        current_ids = {level.id for level in obj.supersedes} if obj else set()
        other_skills = [
            level
            for level in BadgeCustomLevel.get_all(
                BadgeIds.Skill, include_deprecated=True
            )
            if (obj is None or level.id != obj.id)
            and (not level.deprecated or level.id in current_ids)
        ]
        other_skills.sort(key=lambda level: level.name.lower())
        self.supersedes_ids.choices = [
            (level.id, f"{level.name} ({level.activity_name()})")
            for level in other_skills
        ]
        if obj is not None and not self.is_submitted():
            self.supersedes_ids.data = list(current_ids)

    def validate_supersedes_ids(self, field: SelectMultipleField):
        """Forbids cycles in the "supersedes" partial order, and relations
        between skills of different activities."""
        activity_id = self.activity_id.data
        for level_id in field.data or []:
            level = db.session.get(BadgeCustomLevel, level_id)
            if level is None:
                continue
            if not BadgeCustomLevel.may_supersede(activity_id, level.activity_id):
                raise ValidationError(
                    f"'{level.name}' est spécifique à une autre activité "
                    f"({level.activity_name()})."
                )
            if self.custom_level is not None and self.custom_level in (
                level.all_superseded() | {level}
            ):
                raise ValidationError(
                    f"'{level.name}' est déjà supérieure à cette spécialisation."
                )

        # Changing the activity must not break existing relations
        if self.custom_level is not None:
            for superior in self.custom_level.superseded_by:
                if not BadgeCustomLevel.may_supersede(
                    superior.activity_id, activity_id
                ):
                    raise ValidationError(
                        f"'{superior.name}' ({superior.activity_name()}) est "
                        "supérieure à cette spécialisation : impossible de changer "
                        "d'activité."
                    )

    def selected_supersedes(self) -> list[BadgeCustomLevel]:
        """Returns the skills selected in :py:attr:`supersedes_ids`"""
        if not self.supersedes_ids.data:
            return []
        return BadgeCustomLevel.query.filter(
            BadgeCustomLevel.id.in_(self.supersedes_ids.data),
            BadgeCustomLevel.badge_id == BadgeIds.Skill,
        ).all()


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

    Excel files are FFCAM extranet exports. Detection relies on the file
    content, and on the file name for older ``.xls`` files.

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


class BadgeImportMappingForm(FlaskForm):
    """Form to choose the badge to grant for each group of lines of an imported
    file (see :py:mod:`collectives.utils.badge_import`).

    Use :py:meth:`build` to create it, as it has a badge type, an activity and
    a level field per group."""

    payload = HiddenField(validators=[DataRequired()])
    submit = SubmitField("Importer les badges")

    @classmethod
    def build(
        cls,
        groups: list[str],
        badge_choices: list[tuple[str, str]],
        activity_choices: list[tuple[str, str]],
        defaults: list[tuple[str, str, str]],
        **kwargs,
    ) -> "BadgeImportMappingForm":
        """Creates a form with badge type, activity and level fields per group.

        Fields are named ``badge_<i>``, ``activity_<i>`` and ``level_<i>``, ``i``
        being the index of the group in ``groups``. Level choices depend on the
        badge type and activity: they are filled in the browser, and checked by
        :py:func:`collectives.utils.badge_import.resolve_target`.

        :param groups: groups of the file
        :param badge_choices: choices of the badge type fields, "" to ignore
        :param activity_choices: choices of the activity fields, "" for none
        :param defaults: default (badge type, activity, level) of each group
        :param kwargs: passed to the form constructor
        :return: the form instance
        """

        class MappingForm(cls):
            """Form with fields per group"""

        for i, (badge, activity, level) in enumerate(defaults):
            setattr(
                MappingForm,
                f"badge_{i}",
                SelectField("Badge", choices=badge_choices, default=badge),
            )
            setattr(
                MappingForm,
                f"activity_{i}",
                SelectField("Activité", choices=activity_choices, default=activity),
            )
            setattr(
                MappingForm,
                f"level_{i}",
                SelectField(
                    "Niveau",
                    choices=[(level, level)],
                    default=level,
                    validate_choice=False,
                    render_kw={"data-initial": level},
                ),
            )

        form = MappingForm(**kwargs)
        form.group_names = groups
        return form

    def group_fields(self) -> list[tuple[str, SelectField, SelectField, SelectField]]:
        """:return: list of (group, badge type field, activity field, level field)"""
        return [
            (group, self[f"badge_{i}"], self[f"activity_{i}"], self[f"level_{i}"])
            for i, group in enumerate(self.group_names)
        ]
