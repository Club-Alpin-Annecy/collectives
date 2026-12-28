"""Build JSON-serializable props for the EventPage React island."""

from flask import render_template, url_for
from flask_wtf.csrf import generate_csrf
from PIL import Image

from collectives.models import (
    Configuration,
    Event,
    EventStatus,
    EventVisibility,
    RegistrationCardState,
    photos,
)
from collectives.routes.auth import get_bad_phone_message
from collectives.utils.numbers import format_bytes, format_currency
from collectives.utils.time import (
    format_date,
    format_datetime,
    format_datetime_range,
    format_duration,
)

COUNTDOWN_MAX_SECONDS = 86400  # 24 hours

# Widths of the cover photo files: phones, screens, and screens too wide for the
# latter. images.fit never enlarges a smaller original.
PHONE_PHOTO_WIDTH = 800
PHOTO_WIDTH = 1920
WIDE_PHOTO_WIDTH = 3840

EXIF_ORIENTATION_TAG = 0x0112
# For a photo of size (w, h): the upright size and the affine matrix giving it
EXIF_ROTATIONS = {
    3: lambda w, h: (w, h, (-1, 0, w, 0, -1, h)),
    6: lambda w, h: (h, w, (0, 1, 0, -1, 0, h)),
    8: lambda w, h: (h, w, (0, -1, w, 1, 0, 0)),
}


def _avatar_url(user, size: int) -> str:
    """Return the avatar URL for a user, falling back to the default avatar.

    Args:
        user: User to show.
        size: Width and height of the avatar, in pixels.

    Returns:
        URL of the cropped avatar, or of a default one chosen from the user id.
    """
    if user.avatar:
        return url_for("images.crop", filename=user.avatar, width=size, height=size)
    return url_for(
        "static", filename=f"img/default/users/avatar-0{user.id % 6 + 1}.png"
    )


def _cover_photo_props(filename: str | None) -> dict:
    """Build the props of the cover photo.

    The photo is never cropped, so a file as wide as the screen is sharp enough.
    A photo rotated by its EXIF orientation is turned upright, as images.fit
    drops this tag.

    Args:
        filename: Name of the uploaded photo, if any.

    Returns:
        URL of each file, and the upright size of the original when readable.
    """
    width = height = None
    rotation = {}
    if filename:
        try:
            with Image.open(photos.path(filename)) as image:
                width, height = image.size
                orientation = image.getexif().get(EXIF_ORIENTATION_TAG)
        except OSError:
            orientation = None
        if orientation in EXIF_ROTATIONS:
            width, height, matrix = EXIF_ROTATIONS[orientation](width, height)
            rotation = {"transform": ["affine", width, height, *matrix]}

    def url(file_width):
        """Return the URL of the photo file of this width, if there is a photo."""
        if not filename:
            return None
        return url_for("images.fit", filename=filename, width=file_width, **rotation)

    return {
        "photoUrl": url(PHOTO_WIDTH),
        "photoPhoneUrl": url(PHONE_PHOTO_WIDTH),
        "photoWideUrl": url(WIDE_PHOTO_WIDTH),
        "photoWidth": width,
        "photoHeight": height,
    }


def _serialize_person(
    user, role: str, show_full: bool, profile_url: str | None, size: int = 96
) -> dict:
    """Serialize a leader, co-leader, or participant for display.

    Args:
        user: User to show.
        role: Label of the role of the user in the event.
        show_full: Whether to give the full name and the profile link rather
            than the abbreviated name only.
        profile_url: Link to the profile of the user, if any.
        size: Width and height of the avatar, in pixels.

    Returns:
        The person as read by the island.
    """
    return {
        "id": user.id,
        "name": user.full_name().title() if show_full else user.abbrev_name().title(),
        "role": role,
        "avatarUrl": _avatar_url(user, size),
        "profileUrl": profile_url if show_full else None,
    }


def serialize_payment_choice_form(
    event: Event, form, is_leader: bool, is_finalizing: bool
) -> dict | None:
    """Serialize PaymentItemChoiceForm so the React modal posts to the exact existing route.

    Args:
        event: Event whose prices are chosen.
        form: Price choice form, if any.
        is_leader: Whether the user chooses a price as a leader of the event.
        is_finalizing: Whether the user is already registered and only has to
            choose a price.

    Returns:
        The form as read by the island, or None without a form.
    """
    if form is None:
        return None
    action_url = (
        url_for("event.select_payment_item", event_id=event.id)
        if (is_leader or is_finalizing)
        else url_for("event.self_register", event_id=event.id)
    )
    options = [
        {
            "id": opt.id,
            "name": opt.name,
            "value": str(opt.data),
            "label": str(opt.label.text),
            "checked": bool(opt.checked),
        }
        for opt in form.item_price
    ]
    terms_file = event.event_type.get_terms_file()
    # The form has no guide field for leaders or when the event type has no terms
    accept_guide = form.accept_guide
    return {
        "actionUrl": action_url,
        "isLeader": is_leader,
        "isFinalizing": is_finalizing,
        "label": str(form.item_price.label.text),
        "options": options,
        "acceptTermsName": form.accept_payment_terms.name,
        "acceptTermsHidden": bool(getattr(form.accept_payment_terms, "hidden", False)),
        "acceptTermsChecked": bool(form.accept_payment_terms.data),
        "acceptGuideName": accept_guide.name if accept_guide else None,
        "acceptGuideChecked": bool(accept_guide and accept_guide.data),
        "submitName": form.submit.name,
        "submitLabel": str(form.submit.label.text),
        "paymentsTermsUrl": url_for(
            "static", filename=Configuration.PAYMENTS_TERMS_FILE
        ),
        "guideTermsUrl": url_for("static", filename=terms_file) if terms_file else None,
        "guideTermsTitle": event.event_type.get_terms_title() if terms_file else None,
    }


def build_event_page_props(
    event: Event,
    current_user,
    now,
    payment_item_choice_form,
) -> dict:
    """Build the complete JSON-serializable props payload for the EventPage island.

    Args:
        event: Event being displayed.
        current_user: Current Flask-Login user (authenticated or anonymous).
        now: Current local reference datetime.
        payment_item_choice_form: Optional WTForm for selecting a payment item price.

    Returns:
        Dictionary safe to pass to ``react_island("EventPage", props=...)``.
    """
    card_state = event.registration_card_state(current_user, now)
    is_editor = event.has_edit_rights(current_user)
    is_auth = current_user.is_authenticated

    visibility_badge = None
    if event.visibility == EventVisibility.Activity:
        visibility_badge = {"label": "Interne", "variant": "info"}
    elif event.visibility == EventVisibility.External:
        visibility_badge = {"label": "Grand public", "variant": "success"}

    status_badge = None
    if not event.is_confirmed():
        status_badge = {
            "label": event.status_string(),
            "variant": "danger" if event.status == EventStatus.Cancelled else "warning",
        }

    leaders = [
        _serialize_person(
            leader,
            "Responsable" if leader.id == event.main_leader_id else "Encadrant",
            show_full=is_auth and current_user.can_see_leader_profile(leader),
            profile_url=url_for("profile.show_leader", leader_id=leader.id),
        )
        for leader in event.ranked_leaders()
    ]
    coleaders = [
        _serialize_person(
            reg.user,
            "Co-encadrant(e) en formation",
            show_full=is_editor,
            profile_url=url_for(
                "profile.show_user", user_id=reg.user.id, event_id=event.id
            ),
        )
        for reg in event.coleaders()
    ]
    participants = [
        _serialize_person(
            reg.user,
            "Participant",
            show_full=is_editor,
            profile_url=url_for(
                "profile.show_user", user_id=reg.user.id, event_id=event.id
            ),
            size=80,
        )
        for reg in event.active_normal_registrations()
    ]
    waiting_participants = [
        _serialize_person(
            reg.user,
            "Liste d'attente",
            show_full=is_editor,
            profile_url=url_for(
                "profile.show_user", user_id=reg.user.id, event_id=event.id
            ),
            size=80,
        )
        for reg in event.waiting_registrations()
    ]

    prices = []
    enabled_amounts = []
    for item in event.payment_items:
        for price in item.prices:
            if not price.enabled:
                continue
            enabled_amounts.append(price.amount)
            meta = []
            if price.start_date:
                meta.append(f"à partir du {price.start_date.strftime('%d/%m/%Y')}")
            if price.end_date:
                meta.append(f"jusqu'au {price.end_date.strftime('%d/%m/%Y')}")
            if price.max_uses:
                meta.append(
                    f"{price.max_uses} maximum ({price.active_use_count()} déjà commandés)"
                )
            ug_html = (
                render_template(
                    "partials/user-group-text.html", user_group=price.user_group
                )
                if price.user_group and price.user_group.has_conditions()
                else None
            )
            prices.append(
                {
                    "itemTitle": item.title,
                    "priceTitle": price.title,
                    "amountFormatted": format_currency(price.amount),
                    "meta": meta,
                    "userGroupTextHtml": ug_html,
                }
            )

    min_price_label = None
    if enabled_amounts:
        min_amt = min(enabled_amounts)
        max_amt = max(enabled_amounts)
        prefix = "à partir de " if min_amt != max_amt else ""
        min_price_label = f"{prefix}{format_currency(min_amt)}"

    taken_slots = event.num_taken_slots()
    online_free = max(event.num_online_slots - taken_slots, 0)
    free_slots = event.free_slots()
    has_reg_dates = event.has_defined_registration_date() and (
        event.num_online_slots > 0 or event.num_waiting_list > 0
    )

    bad_phone_messages = []
    if current_user.is_active:
        if not current_user.has_valid_phone_number():
            bad_phone_messages.append(get_bad_phone_message(current_user))
        if not current_user.has_valid_phone_number(emergency=True):
            bad_phone_messages.append(
                get_bad_phone_message(current_user, emergency=True)
            )

    conditions = {
        "licenseTypes": event.event_type.license_types or None,
        "hasValidLicense": bool(
            is_auth and event.event_type.has_valid_license(current_user)
        ),
        "userGroupTextHtml": (
            render_template(
                "partials/user-group-text.html", user_group=event.user_group
            )
            if event.user_group and event.user_group.has_conditions()
            else None
        ),
        "inUserGroup": bool(is_auth and event.is_user_in_user_group(current_user)),
    }

    pending_payments = []
    is_finalizing = False
    if event.is_registered(current_user):
        for reg in event.existing_registrations(current_user):
            if reg.is_pending_payment():
                unsettled = reg.unsettled_payments()
                if unsettled:
                    for p in unsettled:
                        pending_payments.append(
                            {
                                "id": p.id,
                                "amountFormatted": format_currency(p.amount_charged),
                                "itemTitle": p.item.title,
                                "priceTitle": p.price.title,
                                "payUrl": url_for(
                                    "payment.request_payment", payment_id=p.id
                                ),
                                "isSubmittedToProcessor": bool(
                                    p.is_submitted_to_processor()
                                ),
                            }
                        )
                else:
                    is_finalizing = True

    countdown_seconds = None
    card_state_at_opening = None
    if (
        card_state == RegistrationCardState.NotYetOpen
        and current_user.is_authenticated
        and not (current_user.is_active and current_user.is_suspended())
        and not bad_phone_messages
        and event.event_type.has_valid_license(current_user)
        and event.is_user_in_user_group(current_user)
    ):
        seconds_before_opening = (event.registration_open_time - now).total_seconds()
        if 0 < seconds_before_opening < COUNTDOWN_MAX_SECONDS:
            countdown_seconds = seconds_before_opening
            # The page is not reloaded at opening: the island switches to the
            # state computed here.
            card_state_at_opening = event.registration_card_state(
                current_user, event.registration_open_time
            )

    upcoming_price_choices = []
    if (
        card_state == RegistrationCardState.NotYetOpen
        and payment_item_choice_form
        and payment_item_choice_form.item_price.choices
    ):
        upcoming_price_choices = [
            str(label) for _, label in payment_item_choice_form.item_price.choices
        ]

    retex_html = None
    if Configuration.RETEX_ENABLED and (
        event.retex or (event.needs_retex() and is_editor)
    ):
        retex_html = render_template(
            "retex/partials/display.html", event=event, current_user=current_user
        )

    terms_file = event.event_type.get_terms_file()
    payment_choice_form = None
    if card_state == RegistrationCardState.PaymentToChoose:
        # Other states get their prices when the registration modal opens, see
        # collectives.api.event.event_payment_choices
        payment_choice_form = serialize_payment_choice_form(
            event,
            payment_item_choice_form,
            is_leader=False,
            is_finalizing=is_finalizing,
        )

    icon_base = "img/icon/ionicon/"
    icons = {
        "back": url_for("static", filename=f"{icon_base}ios-arrow-back.svg"),
        "time": url_for("static", filename=f"{icon_base}md-time.svg"),
        "document": url_for("static", filename=f"{icon_base}md-document.svg"),
        "arrowDown": url_for("static", filename=f"{icon_base}ios-arrow-down.svg"),
        "alert": url_for("static", filename=f"{icon_base}md-alert.svg"),
        "info": url_for(
            "static", filename=f"{icon_base}md-information-circle-outline.svg"
        ),
        "ribbon": url_for("static", filename=f"{icon_base}md-ribbon.svg"),
        "card": url_for("static", filename=f"{icon_base}card-outline.svg"),
        "refresh": url_for("static", filename=f"{icon_base}refresh.svg"),
        "exit": url_for("static", filename=f"{icon_base}md-exit.svg"),
    }

    return {
        "id": event.id,
        "title": event.title,
        "descriptionRaw": event.description or "",
        "renderedDescription": event.rendered_description or "",
        **_cover_photo_props(event.photo),
        "backUrl": url_for("event.index"),
        "loginUrl": url_for("auth.login"),
        "startIsoDate": event.start.strftime("%Y-%m-%d"),
        "endIsoDate": event.end.strftime("%Y-%m-%d"),
        "startTimeStr": event.start.strftime("%H:%M"),
        "endTimeStr": event.end.strftime("%H:%M"),
        "dateRangeLabel": format_datetime_range(event.start, event.end).capitalize(),
        "startDateLabel": format_date(event.start),
        "durationLabel": format_duration(event.start, event.end),
        "visibilityBadge": visibility_badge,
        "statusBadge": status_badge,
        "eventTypeIcon": {
            "src": f"/static/caf/icon/{event.event_type.short}.svg",
            "title": event.event_type.name,
        },
        "eventTypeName": event.event_type.name,
        "activityIcons": [
            {"src": f"/static/caf/icon/{a.icon}.svg", "title": a.name}
            for a in event.activity_types
        ],
        "tags": [
            {"src": f"/static/caf/icon/{tag['short']}.svg", "title": tag["name"]}
            for tag in event.tags
        ],
        "numSlots": event.num_slots,
        "numWaitingList": event.num_waiting_list,
        "takenSlots": taken_slots,
        "pendingCount": event.num_pending_registrations(),
        "onlineFreeSlots": online_free,
        "emptySlotsToShow": min(free_slots, 6) if free_slots > 0 else 0,
        "hasFreeSlots": event.has_free_slots(),
        "hasFreeOnlineSlots": event.has_free_online_slots(),
        "hasFreeWaitingSlots": event.has_free_waiting_slots(),
        "showWaitingBlock": (
            (event.num_waiting_list != 0 and not event.has_free_online_slots())
            or len(waiting_participants) > 0
        ),
        "registrationOpenRangeLabel": (
            format_datetime_range(
                event.registration_open_time, event.registration_close_time
            )
            if has_reg_dates
            else None
        ),
        "registrationOpenDateShort": (
            format_date(event.registration_open_time, short=True)
            if has_reg_dates
            else None
        ),
        "registrationCloseDateShort": (
            format_date(event.registration_close_time, short=True)
            if has_reg_dates
            else None
        ),
        "registrationCloseDateTimeLabel": (
            format_datetime(event.registration_close_time) if has_reg_dates else None
        ),
        "minPriceLabel": min_price_label,
        "requiresPayment": event.requires_payment(),
        "leaders": leaders,
        "coleaders": coleaders,
        "participants": participants,
        "waitingParticipants": waiting_participants,
        "prices": prices,
        "files": [
            {
                "name": f.name,
                "sizeFormatted": format_bytes(f.size),
                "url": f.url(),
            }
            for f in event.uploaded_files
        ],
        "userAnswers": [
            {"questionTitle": qa.question.title, "value": qa.value}
            for qa in event.user_answers(current_user)
        ],
        "retexHtml": retex_html,
        "cardState": card_state.value,
        "csrfToken": generate_csrf(),
        "selfRegisterUrl": url_for("event.self_register", event_id=event.id),
        "paymentChoicesUrl": url_for("api.event_payment_choices", event_id=event.id),
        "selfUnregisterUrl": url_for("event.self_unregister", event_id=event.id),
        "forceSyncUrl": url_for("profile.force_user_sync"),
        "paymentsTermsUrl": url_for(
            "static", filename=Configuration.PAYMENTS_TERMS_FILE
        ),
        "guideTermsUrl": url_for("static", filename=terms_file) if terms_file else None,
        "guideTermsTitle": event.event_type.get_terms_title() if terms_file else None,
        "canUnregister": bool(
            event.is_registered(current_user)
            and not event.is_rejected(current_user)
            and not event.is_unregistered(current_user)
            and now < event.start
        ),
        "isLateUnregister": bool(event.is_in_late_unregistration_period(current_user)),
        "enableSanctions": bool(Configuration.ENABLE_SANCTIONS),
        "needsLicenseRenewal": bool(
            is_auth and not current_user.check_license_valid_at_time(event.end)
        ),
        "suspensionEndDateLabel": (
            format_date(current_user.suspension_end_date())
            if current_user.is_active and current_user.is_suspended()
            else None
        ),
        "badPhoneMessages": bad_phone_messages,
        "conditions": conditions,
        "upcomingPriceChoices": upcoming_price_choices,
        "countdownSeconds": countdown_seconds,
        "cardStateAtOpening": (
            card_state_at_opening.value if card_state_at_opening else None
        ),
        "paymentChoiceForm": payment_choice_form,
        "pendingPayments": pending_payments,
        "icons": icons,
    }
