"""Module for payment related routes

This modules contains the /payment Blueprint
"""

import dataclasses
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from sqlalchemy import inspect
from sqlalchemy.orm import selectinload

from collectives.forms.payment import (
    CopyItemForm,
    NewItemPriceForm,
    OfflinePaymentForm,
    PaymentItemsForm,
)
from collectives.models import (
    ONLINE_PAYMENT_TYPES,
    Configuration,
    Event,
    ItemPrice,
    Payment,
    PaymentItem,
    PaymentStatus,
    PaymentType,
    Registration,
    RegistrationStatus,
    UserGroup,
    db,
)
from collectives.utils.access import (
    confidentiality_agreement,
    payments_enabled,
    user_is,
    valid_user,
)
from collectives.utils.misc import deepgetattr, sanitize_file_name
from collectives.utils.payment import extract_payments
from collectives.utils.payment_provider import (
    get_active_provider,
    get_all_providers,
    get_provider_by_name,
    retrieve_remote_status,
    unique_order_ref,
)
from collectives.utils.time import current_time
from collectives.utils.url import slugify

blueprint = Blueprint("payment", __name__, url_prefix="/payment")

""" Event blueprint

This blueprint contains all routes for event display and management
"""

PENDING_PAYMENT_DELAY = timedelta(hours=1)
""" Age from which online payments still in progress are listed to the accountant.

:type: :py:class:`datetime.timedelta`
"""

# Layout of the payments Excel export
EXPORT_WIDE_COLUMN_WIDTH = 25
EXPORT_NARROW_COLUMN_WIDTH = 16
EXPORT_MONEY_FORMAT = "#,##0.00€"
EXPORT_WIDE_FIELDS = (
    "item.event.main_leader.first_name",
    "item.event.main_leader.last_name",
    "item.event.title",
    "item.event.start",
    "buyer.license",
    "buyer.first_name",
    "buyer.mail",
    "item.title",
    "finalization_time",
    "processor_order_ref",
)


@blueprint.before_request
@payments_enabled()
def before_request():
    """Protect all of the payment endpoints.

    Protection is done by the decorator:
    - check if payments are enabled for the site
      :py:func:`collectives.utils.access.payments_enabled`
    """
    pass


# pylint: disable=too-many-statements,too-many-nested-blocks
@blueprint.route("/event/<event_id>/edit_prices", methods=["GET", "POST"])
@valid_user()
def edit_prices(event_id):
    """Route for editing payment items and prices associated to an event

    :param event_id: The primary key of the event we're editing the prices of
    :type event_id: int
    """
    event = db.session.get(Event, event_id)
    if event is None:
        flash("Événement inexistant", "error")
        return redirect(url_for("event.index"))

    if not event.has_edit_rights(current_user):
        flash("Accès refusé", "error")
        return redirect(url_for("event.view_event", event_id=event_id))

    # Only populate the form corresponding to the submit button
    # that has been clicked

    # Add a new payment option
    if "add" in request.form:
        new_price_form = NewItemPriceForm(event.payment_items)
        if new_price_form.validate():
            new_price = ItemPrice(
                update_time=current_time(),
            )

            if new_price_form.existing_item.data:
                new_price.item = db.session.get(
                    PaymentItem, new_price_form.existing_item.data
                )
            else:
                if event.registrations and not event.requires_payment():
                    # Event was free, it is now paid.
                    # Switch all existing registrations back to 'PaymentPending'
                    for registration in event.registrations:
                        if registration.status.is_valid():
                            registration.status = RegistrationStatus.PaymentPending
                    flash(
                        "L'événement est devenu payant ; les inscriptions existantes sont "
                        "passées 'en attente'. Elles ne seront validées qu'après paiement "
                        "en ligne sur la page de l'événement ou saisie manuelle par un "
                        "encadrant.",
                        "info",
                    )

                new_item = PaymentItem(
                    title=new_price_form.item_title.data, event_id=event.id
                )
                new_item.prices.append(new_price)

                db.session.add(new_item)

            new_price_form.populate_obj(new_price)

            db.session.add(new_price)
            db.session.commit()

            # Reset form data
            new_price_form = NewItemPriceForm(event.payment_items, formdata=None)
    else:
        new_price_form = NewItemPriceForm(event.payment_items, formdata=None)

    # Update or delete items
    if "update" in request.form:
        form = PaymentItemsForm()
        if form.validate():
            has_deleted_items = False

            try:
                for item_form in form.items:
                    item = item_form.get_item(event)
                    item.title = item_form.title.data
                    db.session.add(item)
                    db.session.commit()

                    for price_form in item_form.item_prices:
                        price = price_form.get_price(item)
                        if price_form.delete.data:
                            if len(price.payments) > 0:
                                flash(
                                    f'Impossible de supprimer le tarif "{item.title} '
                                    f'{price.title}" car il a déjà été utilisé',
                                    "warning",
                                )
                                continue

                            db.session.delete(price)
                            if len(item.prices) == 0:
                                db.session.delete(item)
                                has_deleted_items = True

                            db.session.commit()
                        else:
                            price.title = price_form.title.data
                            price.enabled = price_form.enabled.data
                            price.start_date = price_form.start_date.data
                            price.end_date = price_form.end_date.data
                            price.max_uses = price_form.max_uses.data or None
                            if price.amount != price_form.amount.data:
                                price.amount = price_form.amount.data
                                price.update_time = current_time()

                            if price.user_group is None:
                                price.user_group = UserGroup()
                            price_form.user_group.populate_obj(price, "user_group")

                            db.session.add(price)
                            db.session.commit()

            except ValueError:
                flash("Données incorrectes", "error")

            # Reset form data
            form = PaymentItemsForm(formdata=None)
            form.populate_items(event.payment_items)

            if has_deleted_items:
                # If we have deleted items, make sure to remove them from the new price form
                new_price_form = NewItemPriceForm(event.payment_items, formdata=None)

                # If all items have been deleted, the event is now free
                # Transition all registration in "PaymentPending" state to "Active"
                if event.registrations and not event.requires_payment():
                    for registration in event.registrations:
                        if registration.status == RegistrationStatus.PaymentPending:
                            registration.status = RegistrationStatus.Active
                            db.session.add(registration)
                    flash(
                        "L'événement est devenu gratuit ; les inscriptions existantes en attente"
                        " de paiement sont passées 'confirmées'. ",
                        "info",
                    )
                    db.session.commit()

    else:
        form = PaymentItemsForm(formdata=None)
        form.populate_items(event.payment_items)

    return render_template(
        "payment/edit_prices.html",
        event=event,
        event_activity_ids=[a.id for a in event.activity_types],
        form=form,
        new_price_form=new_price_form,
        copy_item_form=CopyItemForm(),
    )


# pylint: enable=too-many-statements,too-many-nested-blocks


@blueprint.route("/list", methods=["GET"])
@valid_user()
@user_is("is_accountant")
@confidentiality_agreement()
def list_all():
    """Route to display all payments to the accountant"""
    return render_template(
        "payment/list_all.html",
    )


@blueprint.route("/pending", methods=["GET"])
@valid_user()
@user_is("is_accountant")
@confidentiality_agreement()
def list_pending():
    """Route listing the online payments still in progress a while after their
    creation.

    They may have been paid without the site being notified, for instance when
    the payment processor could not be reached. The accountant may check them
    again with the payment processor, see :py:func:`check_pending`.

    Payments never submitted to the payment processor are left out: they cannot
    have been paid.
    """
    payments = (
        Payment.query.filter(
            Payment.payment_type.in_(ONLINE_PAYMENT_TYPES),
            Payment.status == PaymentStatus.Initiated,
            Payment.processor_url != "",
            Payment.processor_token != "",
            Payment.creation_time <= current_time() - PENDING_PAYMENT_DELAY,
        )
        .options(
            selectinload(Payment.buyer),
            selectinload(Payment.registration),
            selectinload(Payment.item).selectinload(PaymentItem.event),
        )
        .order_by(Payment.creation_time.desc())
        .all()
    )

    return render_template("payment/list_pending.html", payments=payments)


@blueprint.route("/<int:payment_id>/check", methods=["POST"])
@valid_user()
@user_is("is_accountant")
@confidentiality_agreement()
def check_pending(payment_id):
    """Route asking the payment processor for the status of a payment still in
    progress, and finalizing the payment accordingly.

    :param payment_id: The primary key of the payment to check
    :type payment_id: int
    """
    try:
        # Lock the payment row against concurrent checks, payment requests,
        # and processor callbacks (process()).
        payment = (
            db.session.query(Payment)
            .filter_by(id=payment_id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if payment is None:
            abort(404)

        if payment.status != PaymentStatus.Initiated:
            flash(
                f"Le paiement n°{payment.id} est déjà finalisé : "
                f"{payment.status.display_name()}."
            )
        elif not payment.is_submitted_to_processor():
            flash(
                f"Le paiement n°{payment.id} n'a jamais été transmis au prestataire "
                "de paiement : l'adhérent n'a pas atteint la page de paiement.",
                "warning",
            )
        else:
            provider = get_provider_by_name(payment.payment_type)
            provider_name = payment.payment_type.display_name()
            status = provider.retrieve_remote_payment_status(payment)
            if status is not None and status.status == PaymentStatus.Initiated:
                if provider.checkout_expired(payment, status):
                    # The buyer can no longer pay on this checkout (HelloAsso
                    # never reports it as expired by itself)
                    status = dataclasses.replace(status, status=PaymentStatus.Expired)

            if status is None:
                flash(
                    f"{provider_name} n'a pas répondu, veuillez réessayer "
                    "ultérieurement.",
                    "error",
                )
            elif status.status == PaymentStatus.Initiated:
                flash(
                    f"{provider_name} indique que le paiement n°{payment.id} est "
                    "toujours en cours.",
                    "warning",
                )
            else:
                registration = payment.registration
                finalize_payment(payment, status, buyer_messages=False)
                flash(
                    f"Le paiement n°{payment.id} a été mis à jour d'après "
                    f"{provider_name} : {payment.status.display_name()}."
                )
                flash_registration_outcome(payment, registration)
    finally:
        # Make sure to unlock the payment row
        db.session.rollback()

    return redirect(url_for("payment.list_pending"))


def flash_registration_outcome(payment, registration):
    """Tells the accountant what became of the registration of a payment they
    have just finalized, when it needs their attention.

    :param payment: The finalized payment
    :type payment: :py:class:`collectives.models.payment.Payment`
    :param registration: The registration of the payment before finalization
    :type registration: :py:class:`collectives.models.registration.Registration`
    """
    if registration is not None and inspect(registration).was_deleted:
        flash(f"L'inscription associée au paiement n°{payment.id} a été supprimée.")
    elif payment.status != PaymentStatus.Approved:
        return
    elif registration is None:
        if not payment.item.event.is_leader(payment.buyer):
            flash(
                f"Le paiement n°{payment.id} n'est associé à aucune inscription : "
                "voyez avec l'encadrant de la collective.",
                "warning",
            )
    elif not registration.status.is_valid():
        flash(
            f"Le paiement n°{payment.id} a été accepté, mais l'inscription associée "
            f"est « {registration.status.display_name()} » : voyez avec l'encadrant "
            "de la collective, un remboursement est peut-être nécessaire.",
            "warning",
        )


@blueprint.route("/event/<event_id>/list_payments", methods=["GET"])
@valid_user()
@confidentiality_agreement()
def list_payments(event_id):
    """Route for listing all payments associated to an event

    :param event_id: The primary key of the event we're listing the prices of
    :type event_id: int
    """
    event = db.session.get(Event, event_id)
    if event is None:
        flash("Événement inexistant", "error")
        return redirect(url_for("event.index"))

    if not current_user.is_accountant() and not event.has_edit_rights(current_user):
        flash("Accès refusé", "error")
        return redirect(url_for("event.view_event", event_id=event_id))

    return render_template("payment/payment_list.html", event=event)


@blueprint.route("/export/event/<event_id>", methods=["GET"])
@blueprint.route("/export", methods=["GET"])
@valid_user()
@confidentiality_agreement()
def export_payments(event_id=None):
    """Create an Excel document listing all approved payments associated to an event

    :param event_id: The primary key of the event we're listing the prices of
    :type event_id: int
    :return: The Excel file with the payments.
    """

    # Check that the user is allowed to retrieve the payments
    if event_id is not None:
        event = db.session.get(Event, event_id)
        if event is None:
            return abort(404)
        if not current_user.is_accountant() and not event.has_edit_rights(current_user):
            return abort(403)
    else:
        if not current_user.is_accountant():
            return abort(403)

    # Fetch all associated payments
    filters = {k: v for (k, v) in request.args.items() if k.startswith("filters")}
    payments = extract_payments(event_id, None, None, filters)

    # Create the excel document
    workbook = Workbook()
    worksheet = workbook.active
    fields = {
        "item.event.id": "Numéro de collective",
        "item.event.event_type.name": "Type d'événement",
        "item.event.activity_type_names": "Activités",
        "item.event.main_leader.first_name": "Prénom encadrant",
        "item.event.main_leader.last_name": "Nom encadrant",
        "item.event.title": "Collective",
        "item.event.start": "Date de la collective",
        "buyer.license": "Licence",
        "buyer.first_name": "Prénom",
        "buyer.last_name": "Nom",
        "buyer.mail": "Email",
        "buyer.phone": "Téléphone",
        "item.title": "Objet",
        "price.title": "Tarif",
        "amount_paid": "Prix payé",
        "finalization_time": "Date du paiement",
        "payment_status_str": "État",
        "payment_type_str": "Type",
        "processor_order_ref": "Référence",
    }
    worksheet.append(list(fields.values()))

    for payment in payments:
        payment.payment_type_str = payment.payment_type.display_name()
        payment.payment_status_str = payment.status.display_name()
        worksheet.append([deepgetattr(payment, field, "-") for field in fields])

    # set column widths and formats from the field names, not from letters
    for index, field in enumerate(fields, start=1):
        dimension = worksheet.column_dimensions[get_column_letter(index)]
        dimension.width = (
            EXPORT_WIDE_COLUMN_WIDTH
            if field in EXPORT_WIDE_FIELDS
            else EXPORT_NARROW_COLUMN_WIDTH
        )
        if field == "amount_paid":
            dimension.number_format = EXPORT_MONEY_FORMAT
            # The column format only applies to empty cells: set it on the
            # written cells too
            for (cell,) in worksheet.iter_rows(min_row=2, min_col=index, max_col=index):
                cell.number_format = EXPORT_MONEY_FORMAT

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    time_str = current_time().strftime("%d_%m_%Y %H_%M")

    club_name = sanitize_file_name(Configuration.CLUB_NAME)

    if event_id is not None:
        title = slugify(event.title)
        filename = f"{club_name} - Export paiements {title} au {time_str}.xlsx"
    else:
        filename = f"{club_name} - Export paiements au {time_str}.xlsx"

    return send_file(
        out,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        download_name=filename,
        as_attachment=True,
    )


@blueprint.route("/<payment_id>/details", methods=["GET"])
@valid_user()
@confidentiality_agreement()
def payment_details(payment_id):
    """Route for displaying details about a given payment

    :param payment_id: Payment primary key
    :type payment_id: int
    """
    payment = db.session.get(Payment, payment_id)
    if payment is None:
        flash("Accès refusé", "error")
        return redirect(url_for("event.index"))

    event = payment.item.event
    if not current_user.is_accountant():
        if event is None or not event.has_edit_rights(current_user):
            flash("Accès refusé", "error")
            return redirect(url_for("event.view_event", event_id=event.id))

    return render_template(
        "payment/payment_details.html",
        payment=payment,
        event=event,
    )


@blueprint.route("/<payment_id>/receipt", methods=["GET"])
@blueprint.route(
    "/<payment_id>/refund_receipt", endpoint="refund_receipt", methods=["GET"]
)
@valid_user()
def payment_receipt(payment_id):
    """Route for printing user receipt / refund receipt for a given payment

    :param payment_id: Payment primary key
    :type payment_id: int
    """

    is_refund = "refund" in request.endpoint

    payment = db.session.get(Payment, payment_id)
    if payment is None or payment.item.event is None or payment.buyer != current_user:
        flash("Accès refusé", "error")
        return redirect(url_for("event.index"))
    event = payment.item.event

    if is_refund:
        if not payment.has_refund_receipt():
            flash(
                "Justificatif de remboursement indisponible pour ce paiement", "error"
            )
            return redirect(url_for("event.view_event", event_id=event.id))
    elif not payment.has_receipt():
        flash("Recu indisponible pour ce paiement", "error")
        return redirect(url_for("event.view_event", event_id=event.id))

    activity_names = [at.name for at in event.activity_types]
    template = "payment/refund_receipt.html" if is_refund else "payment/receipt.html"
    return render_template(
        template,
        payment=payment,
        event=event,
        activity_names=activity_names,
    )


@blueprint.route(
    "/registration/<registration_id>/report_offline", methods=["GET", "POST"]
)
@blueprint.route(
    "/<payment_id>/registration/<registration_id>/edit_offline", methods=["GET", "POST"]
)
@valid_user()
@confidentiality_agreement()
def report_offline(registration_id, payment_id=None):
    """Route for entering/editing an offline payment

    :param registration_id: The registration associated to the payment
    :type registration_id: int
    :param payment_id: If editing an existing payment, its primary key. Defaults to None
    :type payment_id: int, optional
    """
    registration = db.session.get(Registration, registration_id)
    if registration is None:
        flash("Inscription invalide", "error")
        return redirect(url_for("event.index"))

    event = registration.event
    if not current_user.is_accountant():
        if event is None or not event.has_edit_rights(current_user):
            flash("Accès refusé", "error")
            return redirect(url_for("event.view_event", event_id=event.id))

    payment = None
    if payment_id is not None:
        payment = db.session.get(Payment, payment_id)
        if (
            payment is None
            or payment.registration_id != int(registration_id)
            or not payment.is_offline()
        ):
            flash("Paiement invalide", "error")
            return redirect(url_for("event.view_event", event_id=event.id))

    form = OfflinePaymentForm(registration, obj=payment)

    all_valid = False
    if form.validate_on_submit():
        item_price = db.session.get(ItemPrice, form.item_price.data)
        if (
            item_price is None
            or item_price.item.event_id != event.id
            or not item_price.is_available_to_user(registration.user)
        ):
            flash("Tarif invalide.", "error")
        else:
            all_valid = True

    if all_valid:
        if payment is None:
            payment = Payment(registration=registration, item_price=item_price)
        else:
            payment.item_price_id = item_price.id
            payment.payment_item_id = item_price.item.id
            payment.amount_charged = item_price.amount
        form.populate_obj(payment)

        payment.reporter_id = current_user.id
        if payment.status == PaymentStatus.Refunded:
            payment.refund_time = current_time()
        else:
            payment.finalization_time = current_time()

        db.session.add(payment)

        if hasattr(form, "make_active") and form.make_active and form.make_active.data:
            registration.status = RegistrationStatus.Active
        db.session.add(registration)

        db.session.commit()
        return redirect(url_for(".list_payments", event_id=event.id))

    return render_template(
        "basicform.html",
        form=form,
        title="Paiement hors-ligne",
        subtitle=f"Inscription de {registration.user.full_name()} à {event.title}",
    )


@blueprint.route("/<payment_id>/pay", methods=["GET"])
@valid_user()
def request_payment(payment_id):
    """Route for redirecting the user to the payment processor checkout page.
    If the item is free approve the payment immediately with a 0.0 "Cash" transaction.

    :param payment_id: The primary key of the payment being made
    :type payment_id: int
    """

    try:
        # Lock the payment row to avoid concurrent modifications
        payment = (
            db.session.query(Payment)
            .filter_by(id=payment_id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if payment is None or payment.status != PaymentStatus.Initiated:
            abort(403)

        if payment.buyer.id != current_user.id:
            abort(403)

        # If the item is free, approve the payment immediately
        if payment.amount_charged == Decimal(0):
            payment.payment_type = PaymentType.Cash
            payment.status = PaymentStatus.Approved
            payment.finalization_time = current_time()
            payment.amount_paid = Decimal(0)
            if payment.registration is not None:
                flash("Votre inscription est désormais confirmée.")
                payment.registration.status = RegistrationStatus.Active
                db.session.add(payment.registration)

            db.session.add(payment)
            db.session.commit()

            return redirect(url_for("event.view_event", event_id=payment.item.event.id))

        provider = get_active_provider()

        if payment.is_submitted_to_processor():
            # Check that the payment has not already been finalized
            status = retrieve_remote_status(payment)
            if status is not None and status.status != PaymentStatus.Initiated:
                finalize_payment(payment, status)
                return redirect(
                    url_for("event.view_event", event_id=payment.item.event_id)
                )

            # Simply redirect to the processor url, unless its checkout page
            # has expired: then fall through to create a new checkout
            original_provider = get_provider_by_name(payment.payment_type)
            if status is None or not original_provider.checkout_expired(
                payment, status
            ):
                return redirect(payment.processor_url)

        # Redirect to the payment processor page
        checkout = provider.create_checkout(payment, current_user)

        if checkout is None:
            flash(
                "Erreur survenue lors de la demande de paiement, veuillez réessayer ultérieurement"
            )
            return redirect(url_for("event.view_event", event_id=payment.item.event.id))

        if not checkout.accepted:
            # Payment request has not been accepted, log error
            current_app.logger.error(
                "Payment request error: %s %s",
                checkout.error_code,
                checkout.error_message,
            )
            flash(
                "Erreur survenue lors de la demande de paiement, veuillez réessayer ultérieurement"
            )
            return redirect(url_for("event.view_event", event_id=payment.item.event.id))

        payment.payment_type = provider.payment_type
        payment.processor_token = checkout.token
        payment.processor_order_ref = unique_order_ref(payment)
        payment.processor_url = checkout.redirect_url
        # Also drops the metadata of any previous, expired checkout
        payment.raw_metadata = checkout.raw_metadata
        db.session.add(payment)
        db.session.commit()
        return redirect(payment.processor_url)

    finally:
        # Make sure to unlock the payment row
        db.session.rollback()


@blueprint.route("/do_mock_payment/<token>", methods=["GET"])
def do_mock_payment(token):
    """Route for rendering a fake payment page for testing the workflow
    without making real API calls

    :param token: The unique string identifying the payment
    :type token: string
    """
    payment = Payment.query.filter_by(processor_token=token).first()
    if payment is None:
        abort(403)

    provider = get_provider_by_name(payment.payment_type)
    if not provider.mock_allowed():
        abort(404)

    amount = int((payment.amount_charged * 100).to_integral_exact())

    return render_template(
        "payment/mock.html",
        payment=payment,
        amount=amount,
        token_param=provider.mock_callback_param,
    )


def finalize_payment(payment, status, buyer_messages=True):
    """Finalize a payment using data return by payment processor.
    Update the associated registration if necessary.

    :param payment: The payment database entry
    :type payment: :py:class:`collectives.models.payment.Payment`
    :param status: The payment processor status response
    :type status: :py:class:`collectives.utils.payment_provider.PaymentStatusResult`
    :param buyer_messages: Whether to flash messages addressed to the buyer
    :type buyer_messages: bool
    """
    notify_buyer = flash if buyer_messages else lambda *args, **kwargs: None

    payment.status = status.status
    payment.finalization_time = current_time()
    payment.amount_paid = status.amount
    payment.raw_metadata = status.raw_metadata

    if payment.status == PaymentStatus.Approved:
        if payment.registration is not None:
            if payment.registration.is_pending_payment():
                notify_buyer(
                    "Votre paiement a été accepté, votre inscription est désormais confirmée."
                )
                payment.registration.status = RegistrationStatus.Active
                db.session.add(payment.registration)
            elif payment.registration.status.is_valid():
                notify_buyer("Votre paiement a été accepté.")
            else:
                # The registration has been cancelled meanwhile, do not revive it
                notify_buyer(
                    "Votre paiement a été accepté, mais votre inscription n'est plus "
                    "en attente de paiement. Veuillez vous rapprocher de l'encadrant "
                    "de la collective concernée.",
                    "warning",
                )
        elif payment.item.event.is_leader(payment.buyer):
            # Buyer is a leader and does not need registration
            notify_buyer("Votre paiement a été accepté.")
        else:
            # This should not be possible, but still check nonetheless
            notify_buyer(
                "L'inscription associée à ce paiement a été supprimée. Veuillez vous rapprocher "
                "de l'encadrant de la collective concernée.",
                "warning",
            )
    else:
        # The registration may have been settled meanwhile, e.g. by another payment
        if (
            payment.registration is not None
            and payment.registration.is_self
            and payment.registration.is_pending_payment()
        ):
            notify_buyer(
                "Votre paiement a été refusé ou annulé, votre inscription a été supprimée."
            )
            db.session.delete(payment.registration)

    db.session.add(payment)
    db.session.commit()


@blueprint.route("/process", methods=["GET", "POST"])
@blueprint.route("/cancel", endpoint="cancel", methods=["GET", "POST"])
@blueprint.route("/notify", endpoint="notify", methods=["GET", "POST"])
def process():
    """Route for fetching the result of a payment after a user has
    completed or cancelled the process, or upon notification from the
    payment processor after a timeout has expired.

    The route has several URLs, but the logic for updating the registration
    does not depend on how it was accessed. Since the active payment
    processor is not known upfront, every registered processor is tried in
    turn to extract a token from the request (see
    :py:meth:`collectives.utils.payment_provider.PaymentProvider.parse_callback`).

    :return: Redirection to event page or simple HTTP code for notify
    """

    # Notify calls are made by a server, do not serve them real pages
    is_notify = "notify" in request.endpoint

    token = None
    for candidate in get_all_providers():
        token = candidate.parse_callback(request.endpoint, request.args, request.form)
        if token:
            break

    if not token:
        abort(403)

    try:
        # Lock the payment row to prevent concurrent callbacks (e.g. browser
        # return and server notification) from finalizing the same payment twice.
        payment = (
            db.session.query(Payment)
            .filter_by(processor_token=token)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if payment is None:
            current_app.logger.error(
                f"Invalid token '{token}' for '{request.endpoint}'"
            )
            abort(404)

        event_id = payment.item.event_id

        if payment.status != PaymentStatus.Initiated:
            # Payment has already been finalized
            if is_notify:
                # Return empty response
                return {}, 200
            flash("Le paiement a déjà été finalisé")
            return redirect(url_for("event.view_event", event_id=event_id))

        status = retrieve_remote_status(payment)
        finalized = status is not None and status.status != PaymentStatus.Initiated
        if finalized:
            finalize_payment(payment, status)

        if is_notify:
            if not finalized:
                # Do not acknowledge a payment we could not finalize, so that
                # Payline may notify us again
                current_app.logger.warning(
                    f"Payment {payment.id} not finalized on notification"
                )
                return {}, 503
            # Return empty response
            return {}, 200
        return redirect(url_for("event.view_event", event_id=event_id))
    finally:
        # Make sure to unlock the payment row
        db.session.rollback()


@blueprint.route("/refund_all/<event_id>", methods=["POST"])
@valid_user()
@confidentiality_agreement()
def refund_all(event_id):
    """Route for refunding all online payments associated to an event

    :param event_id: Id of event
    :type event_id: int

    :return: Redirection to event page
    """

    # Check that the user is allowed to modify this event
    event = db.session.get(Event, event_id)
    if event is None:
        return abort(403)
    if not event.has_edit_rights(current_user):
        return abort(403)
    if not Configuration.REFUND_ENABLED:
        return abort(403)

    # Fetch IDs of all associated approved online payments
    payment_ids = [
        row[0]
        for row in db.session.query(Payment.id)
        .filter(Payment.status == PaymentStatus.Approved)
        .filter(Payment.payment_type.in_(ONLINE_PAYMENT_TYPES))
        .filter(PaymentItem.event_id == event_id)
        .filter(PaymentItem.id == Payment.payment_item_id)
        .all()
    ]

    success_count = 0

    # Lock, re-check, refund and commit each payment individually, so that a
    # refund made by the processor stays recorded if a later one fails, and is
    # not requested again by a second submission.
    # Use the provider that originally processed it, regardless of which
    # provider is currently active.
    for payment_id in payment_ids:
        try:
            # review-ok: PERF1 each payment is locked and committed on its own
            payment = (
                db.session.query(Payment)
                .filter_by(id=payment_id)
                .with_for_update()
                .populate_existing()
                .first()
            )
            if payment is None or payment.status != PaymentStatus.Approved:
                continue

            provider = get_provider_by_name(payment.payment_type)
            refund = provider.do_refund(payment)

            if refund is not None and refund.accepted:
                # Successful refund, update and commit payment immediately
                payment.status = PaymentStatus.Refunded
                payment.refund_time = current_time()
                payment.refund_metadata = refund.raw_metadata
                db.session.add(payment)
                db.session.commit()
                success_count += 1
            else:
                # Do not update payment, warn user
                if refund is not None:
                    error_str = f"Erreur {refund.error_code} {refund.error_message}"
                else:
                    error_str = "API indisponible"
                flash(
                    f"Remboursement échoué pour {payment.buyer.full_name()}, commande nº "
                    f"{payment.processor_order_ref}: {error_str}.",
                    "error",
                )
        finally:
            # Make sure to unlock the payment row
            db.session.rollback()

    if success_count > 0:
        flash(
            f"Remboursement effectué pour {success_count}/{len(payment_ids)} paiements"
        )

    return redirect(url_for("event.view_event", event_id=event_id))


@blueprint.route("/event/<event_id>/copy_prices", methods=["POST"])
@valid_user()
@confidentiality_agreement()
def copy_prices(event_id):
    """Route copy prices from another event

    :param event_id: Id of receiving event
    :type event_id: int

    :return: Redirection to price edit page
    """
    # Check that the user is allowed to modify this event
    event = db.session.get(Event, event_id)
    if event is None:
        return abort(403)
    if not event.has_edit_rights(current_user):
        return abort(403)

    form = CopyItemForm()
    if not form.validate_on_submit():
        flash("Erreur en recopiant les tarifs. Contactez le support.")
        return redirect(url_for("payment.edit_prices"))

    copied_event = db.session.get(Event, form.copied_event_id.data)
    if copied_event is None:
        abort(400)

    if len(copied_event.payment_items) == 0:
        flash("Cet événement ne possède pas de tarif.", "error")
        return redirect(url_for("payment.edit_prices", event_id=event_id))

    if form.purge.data:
        for payment in event.payment_items:
            remaining_count = len(payment.prices)
            for price in payment.prices:
                if price.total_use_count() == 0:
                    db.session.delete(price)
                    remaining_count -= 1
                else:
                    price.enabled = False
            # No prices remaining, delete payment item
            if remaining_count == 0:
                db.session.delete(payment)

    time_shift = event.start - copied_event.start
    event.copy_payment_items(copied_event, time_shift)

    db.session.commit()

    flash("Import réalisé.", "success")
    return redirect(url_for("payment.edit_prices", event_id=event_id))
