"""Module for activity supervision routes.

Restricted to activity supervisor, adminstrators, and President.
"""

import sqlalchemy as sa
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user
from flask_uploads import UploadNotAllowed
from sqlalchemy.orm import joinedload
from werkzeug.datastructures import CombinedMultiDict

from collectives.forms.activity_type import (
    ActivityTypeCreationForm,
    ActivityTypeEditForm,
    ActivityTypeSelectionForm,
)
from collectives.forms.badge import (
    BadgeCustomLevelForm,
    BadgeCustomPractitionerLevelForm,
)
from collectives.forms.csv import CSVForm
from collectives.forms.upload import AddActivityDocumentForm
from collectives.forms.user import AddLeaderForm
from collectives.models import (
    ActivityType,
    BadgeCustomLevel,
    BadgeIds,
    Configuration,
    Role,
    RoleIds,
    UploadedFile,
    User,
    db,
)
from collectives.models.badge import BadgeIds
from collectives.utils import badge_import, badges, export
from collectives.utils.access import confidentiality_agreement, user_is, valid_user
from collectives.utils.csv import process_stream
from collectives.utils.leaders_review import (
    COMMENT_MAX_LENGTH,
    INACTIVITY_SEASONS,
    LeadersReview,
)
from collectives.utils.time import current_time
from collectives.utils.url import slugify

blueprint = Blueprint(
    "activity_supervision", __name__, url_prefix="/activity_supervision"
)
""" Activity supervision blueprint

This blueprint contains all routes for activity supervision.
"""


@blueprint.before_request
@valid_user()
@confidentiality_agreement()
@user_is("is_supervisor")
def before_request():
    """Protect all of the admin endpoints.

    Protection is done by the decorator:

    - check if user is valid :py:func:`collectives.utils.access.valid_user`
    - check if user has signed the confidentiality agreement
      :py:func:`collectives.utils.access.confidentiality_agreement`
    """
    pass


@blueprint.route("/leader/add", methods=["POST"])
def add_leader():
    """Route for an activity supervisor to add a "Trainee" or a "EventLeader" role" """

    add_leader_form = AddLeaderForm()
    if not add_leader_form.validate_on_submit():
        flash("Erreur lors de l'ajout des droits", "error")
        return redirect(url_for(".leader_list"))

    user = db.session.get(User, add_leader_form.user_id.data)
    if user is None:
        flash("Utilisateur invalide", "error")
        return redirect(url_for(".leader_list"))

    if user.has_role_for_activity(
        RoleIds.all_relates_to_activity(),
        add_leader_form.activity_id.data,
    ):
        flash(
            "L'utilisateur a déjà un rôle pour cette activité. Vous devez le supprimer avant "
            "de pouvoir en ajouter un sur la même activité.",
            "error",
        )
        return redirect(url_for(".leader_list"))

    role = Role()
    add_leader_form.populate_obj(role)
    db.session.add(role)
    db.session.commit()

    return redirect(url_for(".leader_list"))


@blueprint.route("/leader/delete/<role_id>", methods=["POST"])
def remove_leader(role_id):
    """Route for an activity supervisor to remove a  supervisor manageable role

    :param role_id: Id of role to delete
    :type role_id: int
    """

    from_review = bool(request.form.get("from_review"))
    error_redirect = redirect(
        url_for(".leaders_review") if from_review else url_for(".leader_list")
    )

    role = db.session.get(Role, role_id)
    if role is None or role.role_id not in RoleIds.all_supervisor_manageable():
        flash("Role invalide", "error")
        return error_redirect

    if role.activity_type not in current_user.get_supervised_activities():
        flash("Non autorisé", "error")
        return error_redirect

    # Read before deletion: the role cannot load its relationships afterwards
    activity_id = role.activity_id
    if role.user is not None:
        message = (
            f"Rôle {role.name} retiré à {role.user.full_name()} "
            f"pour l'activité {role.activity_type.name}"
        )
    else:
        message = f"Rôle {role.name} retiré pour l'activité {role.activity_type.name}"

    db.session.delete(role)
    db.session.commit()

    if from_review:
        flash(message, "success")
        return redirect(url_for(".leaders_review", activity_id=activity_id))

    return redirect(url_for(".leader_list"))


@blueprint.route("/leader/comment/<int:role_id>", methods=["POST"])
def comment_leader(role_id):
    """Route for an activity supervisor to set the comment of an activity role,
    from the leaders review page.

    :param role_id: Id of the commented role
    :type role_id: int
    """

    role = db.session.get(Role, role_id)
    if role is None or role.role_id not in RoleIds.all_relates_to_activity():
        flash("Rôle invalide", "error")
        return redirect(url_for(".leaders_review"))

    if role.activity_type not in current_user.get_supervised_activities():
        flash("Non autorisé", "error")
        return redirect(url_for(".leaders_review"))

    review_url = url_for(".leaders_review", activity_id=role.activity_id)

    comment = request.form.get("comment", "").strip()
    if len(comment) > COMMENT_MAX_LENGTH:
        flash(
            f"Commentaire trop long ({COMMENT_MAX_LENGTH} caractères maximum)",
            "error",
        )
        return redirect(review_url)

    role.comment = comment or None
    db.session.commit()

    flash("Commentaire enregistré", "success")
    return redirect(review_url)


@blueprint.route("/leader", methods=["GET"])
def leader_list():
    """Route for activity supervisors to access leader list and trainees
    management form"""

    add_leader_form = AddLeaderForm()
    export_form = ActivityTypeSelectionForm(
        submit_label="Générer Excel",
        activity_list=current_user.get_supervised_activities(),
    )
    return render_template(
        "activity_supervision/leaders_list.html",
        add_leader_form=add_leader_form,
        export_form=export_form,
        title="Encadrants et Organisateurs",
    )


@blueprint.route("/leader/review", methods=["GET"])
def leaders_review():
    """Route for activity supervisors to review the leaders of an activity,
    with their activity over the last seasons."""

    supervised_activities = sorted(
        current_user.get_supervised_activities(), key=lambda a: (a.order, a.name)
    )
    # The form falls back to all activities when given an empty list
    if supervised_activities:
        form = ActivityTypeSelectionForm(
            formdata=request.args,
            meta={"csrf": False},
            activity_list=supervised_activities,
            submit_label="Afficher",
        )
        # The form decides which activities are selectable (eg not deprecated ones)
        selectable_ids = [activity_id for activity_id, _ in form.activity_id.choices]
    else:
        selectable_ids = []
    if not selectable_ids:
        flash("Aucune activité supervisée", "error")
        return redirect(url_for(".activity_supervision"))

    if form.activity_id.data not in selectable_ids:
        form.activity_id.data = selectable_ids[0]
    activity = next(a for a in supervised_activities if a.id == form.activity_id.data)

    return render_template(
        "activity_supervision/leaders_review.html",
        form=form,
        review=LeadersReview(activity),
        inactivity_seasons=INACTIVITY_SEASONS,
        comment_max_length=COMMENT_MAX_LENGTH,
        title="Revue des encadrants",
    )


@blueprint.route("/roles/export/", methods=["POST"])
def export_role():
    """Create an Excel document with the contact information of activity users.

    :return: The Excel file with the roles.
    """
    form = ActivityTypeSelectionForm(
        activity_list=current_user.get_supervised_activities()
    )
    if not form.validate_on_submit():
        abort(400)

    activity_type = db.session.get(ActivityType, form.activity_id.data)

    query = Role.query
    query = query.options(joinedload(Role.user))
    # we remove role not linked anymore to a user
    query = query.filter(Role.user.has(User.id))
    query = query.filter(Role.activity_id == activity_type.id)

    roles = query.all()
    out = export.export_roles(roles)

    return send_file(
        out,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        download_name=f"{Configuration.CLUB_NAME} - Export Roles {activity_type.name}.xlsx",
        as_attachment=True,
    )


@blueprint.route("/volunteers/export", methods=["POST"])
def export_volunteer():
    """Create an Excel document with the contact information of users with badge.

    :return: The Excel file with the roles.
    """
    response = badges.export_badge(badge_types=(BadgeIds.Benevole,))
    if response:
        return response
    flash("Impossible de générer le fichier: droit insuffisants", "error")
    return redirect(url_for(".volunteers_list"))


@blueprint.route("/volunteers/", methods=["GET"])
def volunteers_list():
    """Route for activity supervisors to list user with volunteer badge and manage them"""
    routes = {
        "add": "activity_supervision.add_volunteer",
        "export": "activity_supervision.export_volunteer",
        "delete": "activity_supervision.delete_volunteer",
        "renew": "activity_supervision.renew_volunteer",
    }

    return badges.list_page(
        badge_types=BadgeIds.Benevole, auto_date=True, routes=routes
    )


@blueprint.route("/volunteers/add", methods=["POST"])
def add_volunteer():
    """Route for an activity supervisor to add or renew a Badge to a user" """

    response = badges.add_badge(
        badge_types=[BadgeIds.Benevole],
        back_endpoint="activity_supervision.volunteers_list",
    )
    return response or redirect(url_for(".volunteers_list"))


@blueprint.route("/volunteers/delete/<badge_id>", methods=["POST"])
def delete_volunteer(badge_id):
    """Route for an activity supervisor to remove a user volunteer badge

    :param badge_id: Id of badge to delete
    :type badge_id: int
    """

    badges.delete_badge(badge_id)
    return redirect(url_for(".volunteers_list"))


@blueprint.route("/volunteers/renew/<badge_id>", methods=["POST"])
def renew_volunteer(badge_id):
    """Route for an activity supervisor to remove a user volunteer badge

    :param badge_id: Id of badge to delete
    :type badge_id: int
    """

    badges.renew_badge(badge_id, badge_type=BadgeIds.Benevole)
    return redirect(url_for(".volunteers_list"))


@blueprint.route("/import", methods=["GET", "POST"])
def csv_import():
    """Route to create several events from a csv file."""
    activities = current_user.get_supervised_activities()
    if activities == []:
        flash("Fonction non autorisée.", "error")
        return redirect(url_for("event.index"))

    choices = [(str(a.id), a.name) for a in activities]
    form = CSVForm(choices)

    if not form.is_submitted():
        form.description.data = Configuration.DESCRIPTION_TEMPLATE

    failed = []
    if form.validate_on_submit():
        activity_type = db.session.get(ActivityType, form.type.data)

        file = form.csv_file.data
        processed, failed = process_stream(
            file.stream, activity_type, form.description.data
        )

        flash(
            f"Importation de {processed - len(failed)} éléments sur {processed}",
            "message",
        )

    return render_template(
        "activity_supervision/import_csv.html",
        form=form,
        failed=failed,
        title="Création d'event par CSV",
    )


@blueprint.route("/index", methods=["GET"])
def activity_supervision():
    """Route for activity supervision index page"""

    return render_template(
        "activity_supervision/activity_supervision.html",
        title="Gestion des activités",
    )


@blueprint.route("/activity_documents", methods=["GET", "POST"])
def activity_documents():
    """Route for managing activity documents"""

    add_document_form = AddActivityDocumentForm(
        CombinedMultiDict((request.files, request.form))
    )

    if add_document_form.validate_on_submit():
        uploaded_file = UploadedFile()
        uploaded_file.date = current_time().date()
        uploaded_file.event_id = None
        uploaded_file.session_id = None
        uploaded_file.activity_id = add_document_form.activity_id.data
        uploaded_file.user_id = current_user.id

        try:
            uploaded_file.save_file(add_document_form.document_file.data)

            db.session.add(uploaded_file)
            db.session.commit()
        except UploadNotAllowed:
            flash("Type de fichier non autorisé", "error")

    return render_template(
        "activity_supervision/activity_documents.html",
        add_document_form=add_document_form,
        title="Gestion des activités",
    )


@blueprint.route("/configuration", methods=["GET"])
def configuration():
    """Route for managing activity configuration."""

    activities = current_user.get_supervised_activities()

    if len(activities) == 1:
        return redirect(
            url_for(".configuration_form", activity_type_id=activities[0].id)
        )

    return render_template(
        "activity_supervision/configuration.html",
        activities=activities,
        title="Configuration des activités, initiatives et services",
    )


@blueprint.route("/configuration/<int:activity_type_id>", methods=["GET", "POST"])
@blueprint.route("/configuration/add", methods=["GET", "POST"])
def configuration_form(activity_type_id: int = None):
    """Route for managing activity configuration."""

    if activity_type_id is None:
        if not current_user.can_manage_all_activities():
            flash("Vous n'avez pas le droit de créer une activité.", "error")
            return redirect(url_for(".activity_supervision"))
        activity = None

        form = ActivityTypeCreationForm()
    else:
        activity = ActivityType.query.get(activity_type_id)
        if activity is None:
            flash(f"L'activité #{activity_type_id} n'existe pas", "error")
            return redirect(url_for(".activity_supervision"))
        if activity not in current_user.get_supervised_activities():
            flash("L'activité {activity.name} n'est pas gérable par vous.")
            return redirect(url_for(".activity_supervision"))

        form = ActivityTypeEditForm(obj=activity)

    if form.validate_on_submit():
        if activity is None:
            # May only create services and initiatives, not regular activities
            # (the kind is set by the form). Generate short name from full name
            activity = ActivityType(short=slugify(form.name.data))

        form.populate_obj(activity)
        db.session.add(activity)
        db.session.commit()

        if ActivityType.query.filter(ActivityType.short == activity.short).count() > 1:
            # Make sure short name is unique
            activity.short = f"{activity.short}-{activity.id}"
            db.session.commit()

        flash(f"Activité {activity.name} modifiée avec succès.", "success")

        return redirect(url_for(".configuration"))

    return render_template(
        "basicform.html",
        title=(
            f"Configuration {activity.name}"
            if activity
            else "Nouveau service ou initiative"
        ),
        form=form,
        extends="activity_supervision/activity_supervision.html",
    )


@blueprint.route("/custom_skills", methods=["GET", "POST"])
@blueprint.route("/custom_skill/<int:custom_level_id>", methods=["GET", "POST"])
def manage_custom_skills(custom_level_id: int | None = None):
    """Route for managing custom skill badges"""

    activities = current_user.get_supervised_activities()
    activity_ids = {act.id for act in activities}

    def is_supervisable_level(level: BadgeCustomLevel) -> bool:
        """Check if the given badge custom level is editable by the current user."""
        return level.badge_id == BadgeIds.Skill and (
            level.descriptor.activity_id is None
            or level.descriptor.activity_id in activity_ids
        )

    custom_level = None
    if custom_level_id is not None:
        custom_level = db.session.get(BadgeCustomLevel, custom_level_id)
        if custom_level is None or not is_supervisable_level(custom_level):
            flash("Non autorisé", "error")
            return redirect(url_for(".manage_custom_skills"))

    custom_level_form = BadgeCustomLevelForm(obj=custom_level)

    if custom_level_form.validate_on_submit():
        if custom_level is None:
            custom_level = BadgeCustomLevel(badge_id=BadgeIds.Skill)
            custom_level.level = (
                db.session.query(db.func.max(BadgeCustomLevel.level))
                .filter(BadgeCustomLevel.badge_id == BadgeIds.Skill)
                .scalar()
                or 0
            ) + 1
        custom_level_form.populate_obj(custom_level)
        custom_level.supersedes = custom_level_form.selected_supersedes()
        db.session.add(custom_level)
        db.session.commit()
        BadgeIds.levels.expire_all()
        return redirect(url_for(".manage_custom_skills"))

    skill_levels = BadgeCustomLevel.get_all(
        badge_id=BadgeIds.Skill, include_deprecated=True
    )
    skill_levels = {
        level.level: level for level in skill_levels if is_supervisable_level(level)
    }

    practitioner_level_form = BadgeCustomPractitionerLevelForm(
        activity_list=activities, prefix="practitioner_level"
    )

    return render_template(
        "activity_supervision/custom_skills.html",
        title="Gestion des badges de compétence",
        levels=skill_levels,
        custom_level=custom_level,
        custom_level_form=custom_level_form,
        practitioner_level_form=practitioner_level_form,
    )


@blueprint.route("/set_custom_practitioner_levels", methods=["POST"])
def set_custom_practitioner_levels():
    """Route to define custom practioner badge level names"""

    activities = current_user.get_supervised_activities()

    practitioner_level_form = BadgeCustomPractitionerLevelForm(
        activity_list=activities, prefix="practitioner_level"
    )

    if practitioner_level_form.validate_on_submit():
        default_levels = BadgeIds.Practitioner.levels()

        activity_id = int(practitioner_level_form.activity_id.data)

        # remove all existing custom levels
        db.session.execute(
            sa.delete(BadgeCustomLevel).where(
                sa.and_(
                    BadgeCustomLevel.badge_id == BadgeIds.Practitioner,
                    BadgeCustomLevel.activity_id == activity_id,
                )
            )
        )

        for field, (level, level_desc) in zip(
            practitioner_level_form.level_names, default_levels.items()
        ):
            level_name = field.data.strip()
            if level_name and level_name != level_desc.name:
                new_level = BadgeCustomLevel(
                    name=level_name,
                    badge_id=BadgeIds.Practitioner,
                    activity_id=activity_id,
                    level=level,
                    abbrev=level_desc.abbrev,
                )
                db.session.add(new_level)

        db.session.commit()
        BadgeIds.levels.expire_all()

        flash(
            f"Intitulés des niveaux de pratique mis à jour pour l'activité {ActivityType.get(activity_id).name}",
            "info",
        )

    return redirect(url_for(".manage_custom_skills"))


@blueprint.route("/competency_badge/add", methods=["POST"])
def add_competency_badge():
    """Route for an activity supervisor to add or renew a Badge to a user" """

    response = badges.add_badge(
        badge_types=(BadgeIds.Practitioner, BadgeIds.Skill),
        level=True,
        auto_date=True,
        back_endpoint="activity_supervision.competency_badge_holders",
    )
    return response or redirect(url_for(".competency_badge_holders"))


@blueprint.route("/competency_badge_holders/", methods=["GET"])
def competency_badge_holders():
    """Route for activity supervisors to list user with competency badge"""
    routes = {
        "export": "activity_supervision.export_competency_badge_holders",
        "delete": "activity_supervision.delete_competency_badge",
        "renew": "activity_supervision.renew_competency_badge",
        "add": "activity_supervision.add_competency_badge",
        "bulk_delete": "activity_supervision.bulk_delete_competency_badges",
    }

    return badges.list_page(
        badge_types=(BadgeIds.Practitioner, BadgeIds.Skill),
        auto_date=True,
        routes=routes,
        level=True,
        allow_add=True,
        show_grantor=True,
        title="Pratiquants validés",
    )


@blueprint.route("/badges/import", methods=["POST"])
def confirm_badge_import():
    """Route to import the badges of a file, once the badge of each group of
    lines is chosen (see :py:mod:`collectives.utils.badge_import`)."""
    return badge_import.confirm_import()


@blueprint.route("/competency_badge_holders/export", methods=["POST"])
def export_competency_badge_holders():
    """Create an Excel document with the contact information of users with badge.

    :return: The Excel file with the roles.
    """
    response = badges.export_badge(badge_types=(BadgeIds.Practitioner, BadgeIds.Skill))
    if response:
        return response
    flash("Impossible de générer le fichier: droit insuffisants", "error")
    return redirect(url_for(".competency_badge_holders"))


@blueprint.route("/competency_badge_holders/delete/<int:badge_id>", methods=["POST"])
def delete_competency_badge(badge_id: int):
    """Route for an activity supervisor to remove a user competency badge

    :param badge_id: Id of badge to delete
    """

    badges.delete_badge(badge_id)
    return redirect(url_for(".competency_badge_holders"))


@blueprint.route("/competency_badge_holders/bulk_delete", methods=["POST"])
def bulk_delete_competency_badges():
    """Route for an activity supervisor to delete all the competency badges of
    a given type, level and activity, once confirmed (see
    :py:func:`collectives.utils.badges.bulk_delete_badges`)."""
    return badges.bulk_delete_badges(
        badge_types=[BadgeIds.Practitioner, BadgeIds.Skill],
        back_endpoint="activity_supervision.competency_badge_holders",
    )


@blueprint.route("/competency_badge_holders/renew/<int:badge_id>", methods=["POST"])
def renew_competency_badge(badge_id: int):
    """Route for an activity supervisor to remove a user competency badge

    :param badge_id: Id of badge to delete
    """

    badges.renew_badge(badge_id)
    return redirect(url_for(".competency_badge_holders"))
