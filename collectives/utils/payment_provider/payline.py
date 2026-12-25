"""Module to handle connexions to Payline."""

import decimal
import json
import uuid
from typing import Any, Dict, Optional

import requests
from flask import current_app, request, url_for
from lxml import etree
from zeep import Client, Plugin, Settings
from zeep.exceptions import Error as ZeepError
from zeep.exceptions import TransportError
from zeep.helpers import serialize_object
from zeep.proxy import ServiceProxy
from zeep.transports import Transport

from collectives.models import Configuration, User
from collectives.models.payment import Payment, PaymentStatus, PaymentType
from collectives.utils.misc import to_ascii, truncate
from collectives.utils.payment_provider import (
    CheckoutResult,
    PaymentProvider,
    PaymentStatusResult,
    RefundResult,
    unique_order_ref,
)
from collectives.utils.time import format_date

PAYLINE_VERSION = 26
""" Version of payline API
:type: int
"""

PAYMENT_ACTION = 101
"""
Payment action, as per https://docs.payline.com/display/DT/Codes+-+Action
101 stand for "Authorization and Capture"

:type: int
"""

PAYMENT_MODE = "CPT"
"""Payment mode, as per https://docs.payline.com/display/DT/Codes+-+Mode
CPT stands for "Full"

:type: string
"""

PAYMENT_FIELDS = (
    "amount",
    "currency",
    "action",
    "mode",
    "contractNumber",
    "differedActionDate",
    "method",
    "softDescriptor",
    "cardBrand",
    "registrationToken",
    "cumulatedAmount",
)
"""Fields of the ``payment`` object in the Payline WSDL. Only those can be sent
back to Payline from stored metadata.

:type: tuple(string)
"""

NIL_ATTRIBUTE = "{http://www.w3.org/2001/XMLSchema-instance}nil"
"""XML attribute marking an element without value.

:type: string
"""


class _OmitNilElements(Plugin):
    """Zeep plugin leaving unset elements out of the requests.

    Zeep sends every unset nillable element of the WSDL as ``xsi:nil``, only the
    values we set are meant to be sent.
    """

    def egress(self, envelope, http_headers, operation, binding_options):
        """Removes nil elements from a request before it is sent.

        :return: The envelope and the HTTP headers
        """
        for element in list(envelope.iter()):
            if element.get(NIL_ATTRIBUTE) == "true":
                element.getparent().remove(element)
        return envelope, http_headers


class _StrictXmlTransport(Transport):
    """Transport rejecting malformed XML, which zeep repairs when not strict."""

    def post(self, address, message, headers):
        """Posts a request and checks that the response is well-formed XML.

        :return: The HTTP response
        :raises TransportError: if the response is not well-formed XML
        """
        response = super().post(address, message, headers)
        if not response.content:
            return response
        try:
            etree.fromstring(response.content, etree.XMLParser(resolve_entities=False))
        except etree.XMLSyntaxError as err:
            raise TransportError(
                f"Malformed XML in response: {err}", response.status_code
            ) from err
        return response


def _without_empty_values(value: Any) -> Any:
    """Drops from a serialized response the elements without value, and the
    elements unknown to the WSDL, which zeep keeps as raw XML.

    :param value: Part of a response, as built by :py:func:`serialize_object`
    :return: The same part with only the elements carrying a value
    """
    if isinstance(value, dict):
        return {
            key: _without_empty_values(item)
            for key, item in value.items()
            if item is not None and key != "_raw_elements"
        }
    if isinstance(value, list):
        return [_without_empty_values(item) for item in value]
    return value


def _to_dict(response: Any) -> Dict[str, Any]:
    """:return: A zeep response as plain dictionaries and lists"""
    return _without_empty_values(serialize_object(response, target_cls=dict))


class PaymentResult:
    """Result returned after payline API requests. Gives information
    about whether the request has succeeded, or why it has not

    :param response: response dictionary from SOAP endpoint
    """

    def __init__(self, response: Dict[str, str] = None):
        """Constructor"""

        self.code = ""
        """ Return code, see https://docs.payline.com/display/DT/Return+codes"""
        self.short_message = ""
        """ short message of transaction status
        i.e. : ACCEPTED, REFUSED, ERROR...
        See https://docs.payline.com/display/DT/Codes+-+ShortMessage"""
        self.long_message = ""
        """ long message of transaction status details"""

        if response is not None:
            self.code = response["code"]
            self.long_message = response.get("longMessage", "")
            self.short_message = response.get("shortMessage", "")

    def payment_status(self) -> PaymentStatus:
        """Maps the API response short message and code to
        a value from our PaymentStatus enum.

        :return: The corresponding payment status
        """
        if self.short_message == "ACCEPTED":
            return PaymentStatus.Approved
        if self.short_message == "CANCELLED":
            return PaymentStatus.Cancelled
        if self.short_message == "REFUSED":
            if self.code == "02533":
                # If the user has not been redirected to the payment page yet,
                # Payline returns a "REFUSED" code, even though "REFUSED" is
                # supposed to be definitive
                # For our purposes we must consider this case as "in progress"
                return PaymentStatus.Initiated
            if self.code == "02324":
                return PaymentStatus.Expired
            return PaymentStatus.Refused
        if self.short_message == "ERROR":
            return PaymentStatus.Refused

        return PaymentStatus.Initiated

    def is_accepted(self) -> bool:
        """Checks whether the call was successful

        :return: True if successful (return message 'ACCEPTED'), False for any other
        """
        return self.payment_status() == PaymentStatus.Approved


class PaymentRequest:
    """
    Response from a payment creation request
    """

    def __init__(self):
        """Constructor"""

        self.result: PaymentResult = PaymentResult()
        """Whether the request has succeeded, or why it has not"""
        self.token: str = ""
        """ Time stamped token that identifies the merchant's web payment request"""
        self.redirect_url = ""
        """ URL on which the shopper's browser
        must be redirected to make the payment."""


class PaymentDetails:
    """
    Class wrapping the results of a "get payment details" API request

    :param response: Dictionnary containing API call result.
        Must contain a 'result' key.
    """

    def __init__(self, response: Dict[str, Any]):
        """Constructor"""

        self.result: PaymentResult = PaymentResult(response["result"])
        """Whether the request has succeeded, or why it has not"""

        self.response: Dict[str, Any] = response
        """ Dictionary containing the raw SOAP api response for
        a payment details query.
        See https://docs.payline.com/display/DT/Webservice+-+getWebPaymentDetailsResponse
        """

    def raw_metadata(self) -> str:
        """
        :return: the raw response dictionary as a Json string
        """
        # default=str: the WSDL declares a few dates, which json cannot encode
        return json.dumps(self.response, default=str)

    def amount(self) -> decimal.Decimal:
        """
        :return: The payment amount in decimal currency units
        """
        try:
            amount_in_cents = self.payment["amount"]
            return decimal.Decimal(amount_in_cents) / 100
        except (decimal.InvalidOperation, KeyError, TypeError):
            return decimal.Decimal(0)

    @property
    def authorization(self) -> Dict[str, Any]:
        """
        :return: The dictionary corresponding to the "authorization" par of the response
        """
        return self.response.get("authorization", {})

    @property
    def transaction(self) -> Dict[str, Any]:
        """
        See https://docs.payline.com/display/DT/Object+-+transaction

        :return: The dictionary corresponding to the "transaction" par of the response
        """
        return self.response.get("transaction", {})

    @property
    def payment(self) -> Dict[str, Any]:
        """
        See https://docs.payline.com/display/DT/Object+-+payment

        :return: The dictionary corresponding to the "payment" par of the response
        """
        return self.response.get("payment", {})

    @staticmethod
    def from_metadata(raw_metadata: str) -> "PaymentDetails":
        """
        Constructs a PaymentDetails object from a metadata string

        :param: raw_metadata Json-encoded metadata string
        :return: Payment details
        """
        response = json.loads(raw_metadata)
        return PaymentDetails(response)


class RefundDetails:
    """
    Class wrapping the results of a "do refund" API request

    :param response: Dictionnary containing API call result.
        Must contain a 'result' key.
    """

    def __init__(self, response: Dict[str, Any]):
        """Constructor"""

        self.result: PaymentResult = PaymentResult(response["result"])
        """Whether the request has succeeded, or why it has not"""

        self.response: Dict[str, Any] = response
        """ Dictionary containing the raw SOAP api response for
        a payment refund query.
        See https://docs.payline.com/display/DT/Webservice+-+doRefundResponse
        """

    def raw_metadata(self) -> str:
        """
        :return: the raw response dictionary as a Json string
        """
        # default=str: the WSDL declares a few dates, which json cannot encode
        return json.dumps(self.response, default=str)

    @property
    def transaction(self) -> Dict[str, Any]:
        """
        See https://docs.payline.com/display/DT/Object+-+transaction

        :return: The dictionary corresponding to the "transaction" par of the response
        """
        return self.response.get("transaction", {})


class OrderInfo:
    """Class describing an order for a payment request.

    :param payment: Payment database entry, defaults to None
    """

    def unique_ref(self) -> str:
        """
        :return: An unique reference for the order
        """
        return unique_order_ref(self.payment)

    def private_data(self) -> Dict[str, Any]:
        """
        :return: Metadata in the Payline key-value list format
        """
        key_value = []
        for key, value in self.metadata.items():
            if isinstance(value, list):
                for i, multi_v in enumerate(value):
                    key_value.append({"key": f"{key}_{i + 1}", "value": multi_v})
            else:
                key_value.append({"key": key, "value": value})

        for pair in key_value:
            ascii_val = to_ascii(pair["value"])
            pair["value"] = ascii_val[:50]

        return {"privateData": key_value}

    def __init__(self, payment: Payment = None):
        """Constructor"""

        self.amount_in_cents: int = 0
        """ Amount in smallest currency unit (e.g euro cents)"""
        self.payment: Payment = None
        """ Related database Payment entry"""
        self.date: str = "01/01/1970 12:34"
        """ Date and time at which the order is being made,
        with format dd/mm/YYYY HH:MM
        """
        self.details: Dict[str, Any] = {}
        """ Dictionary containing details about the order
            See https://docs.payline.com/display/DT/Object+-+orderDetail
        """
        self.metadata: Dict[str, Any] = {}
        """ Dictionnary containing free-form metadata about the order.
            Used in lieu of details as Payline does not seem to acknowledge orderDetails
        """

        if payment is not None:
            self.payment = payment
            self.amount_in_cents = (payment.amount_charged * 100).to_integral_exact()
            self.date = payment.creation_time.strftime("%d/%m/%Y %H:%M")
            item_details = {
                "ref": payment.price.id,
                "comment": truncate(
                    to_ascii(
                        f"{payment.item.event.title} -- {payment.item.title} -- "
                        f"{payment.price.title}"
                    ),
                    max_len=255,
                    append_ellipsis=False,
                ),
                "price": self.amount_in_cents,
            }

            self.details = {"details": [item_details]}
            self.metadata = {
                "collective": payment.item.event.title,
                "collective_id": payment.item.event.id,
                "date": format_date(payment.item.event.start),
                "activite": [a.name for a in payment.item.event.activity_types],
                "objet": payment.item.title,
                "tarif": payment.price.title,
                "encadrants": [
                    u.full_name() for u in payment.item.event.ranked_leaders()
                ],
            }


class BuyerInfo:
    """Information about the user making the payment

    :param payment: User database entry, defaults to None
    """

    def __init__(self, user: User = None):
        """Constructor from an optional user object"""

        self.title: str = ""
        """ Title, e.g. 'M.', 'Mme.', etc"""
        self.last_name: str = ""
        """Buyer last name"""
        self.first_name: str = ""
        """ Buyer first name"""
        self.email: str = ""
        """ Email address, must be valid"""
        self.birth_date: str = ""
        """ Data of birth, ptional"""

        if user is not None:
            self.first_name = user.first_name
            self.last_name = user.last_name
            self.email = user.mail
            if "@" not in user.mail:
                # For testing with admin account
                self.email += "@example.com"

            self.birth_date = user.date_of_birth.strftime("%Y/%m/%d")


class PaylineApi(PaymentProvider):
    """SOAP Client to process payment with payline, refer to Payline docs"""

    payment_type = PaymentType.Payline

    def __init__(self):
        """Constructor"""

        self._webpayment_client: ServiceProxy = None
        """ SOAP client object to connect to Payline WebPaymentAPI."""
        self._directpayment_client: ServiceProxy = None
        """ SOAP client object to connect to Payline DirectPaymentAPI."""

        self.payline_currency: str = ""
        """ payment currency : euro = 978"""
        self.payline_contract_number: str = ""
        """ payline contract number"""
        self.payline_merchant_id: str = ""
        """ Payline merchant id refer to payline account"""
        self.payline_merchant_name: str = ""
        """ Payline merchant name"""
        self.payline_access_key: str = ""
        """ Payline access key (to be set in payline backoffice)"""
        self.payline_country: str = ""
        """ Payline country code"""
        self.payline_timeout: int = None
        """ Timeout in seconds of requests to Payline"""

    def reload_config(self):
        """Reads current configuration, reset client if necessary"""

        merchant_id_changed = (
            self.payline_merchant_id != Configuration.PAYLINE_MERCHANT_ID
        )
        access_key_changed = self.payline_access_key != Configuration.PAYLINE_ACCESS_KEY
        timeout_changed = (
            self.payline_timeout != Configuration.PAYMENT_PROCESSOR_TIMEOUT
        )

        self.payline_merchant_id = Configuration.PAYLINE_MERCHANT_ID
        self.payline_access_key = Configuration.PAYLINE_ACCESS_KEY
        self.payline_currency = Configuration.PAYLINE_CURRENCY
        self.payline_contract_number = Configuration.PAYLINE_CONTRACT_NUMBER
        self.payline_merchant_name = Configuration.PAYLINE_MERCHANT_NAME
        self.payline_country = Configuration.PAYLINE_COUNTRY
        self.payline_timeout = Configuration.PAYMENT_PROCESSOR_TIMEOUT

        if timeout_changed or access_key_changed:
            # Reset clients, as their timeout and auth are set at creation
            self._webpayment_client = None
            self._directpayment_client = None

        if merchant_id_changed:
            # Reset clients
            self._webpayment_client = None
            self._directpayment_client = None
            if self.disabled():
                current_app.logger.warning("Payment API is not configured")

    def _create_client(self, wsdl_path: str) -> ServiceProxy:
        """Creates a SOAP client service proxy from a WSDL file.

        :param wsdl_path: Relative path to the WSDL file.
        :return: Zeep service proxy configured with Basic auth and timeout.
        """
        session = requests.Session()
        session.auth = (self.payline_merchant_id, self.payline_access_key)
        transport = _StrictXmlTransport(
            session=session,
            timeout=self.payline_timeout,
            operation_timeout=self.payline_timeout,
        )
        # Read the responses by element name: with the default settings, zeep
        # loses all the elements following one it does not expect
        client = Client(
            wsdl=wsdl_path,
            settings=Settings(strict=False, xsd_ignore_sequence_order=True),
            transport=transport,
            plugins=[_OmitNilElements()],
        )
        return client.service

    @property
    def webpayment_client(self) -> ServiceProxy:
        """Cached SOAP client object to connect to Payline WebPaymentAPI."""
        if self._webpayment_client is None:
            self._webpayment_client = self._create_client(
                wsdl_path=current_app.config["PAYLINE_WSDL"],
            )

        return self._webpayment_client

    @property
    def directpayment_client(self) -> ServiceProxy:
        """Cached SOAP client object to connect to Payline DirectPaymentAPI."""
        if self._directpayment_client is None:
            self._directpayment_client = self._create_client(
                wsdl_path=current_app.config["PAYLINE_DIRECTPAYMENT_WSDL"],
            )

        return self._directpayment_client

    def do_web_payment(
        self, order_info: OrderInfo, buyer_info: BuyerInfo
    ) -> PaymentRequest:
        """Initiates a payment request with Payline and returns the
        resulting token identifier on success, or information about the error

        :param order_info: Information about the item being ordered
        :param buyer_info: Information about the user amking the order
        :return: An object representing the API response, or None if the API call failed
        """
        self.reload_config()

        payment_response = PaymentRequest()

        if self.disabled():
            if self.mock_refused():
                return None
            # Dev mode, every payment is valid with fake token
            payment_response.result.code = "00000"
            payment_response.result.short_message = "ACCEPTED"
            payment_response.token = str(uuid.uuid4())
            payment_response.redirect_url = url_for(
                "payment.do_mock_payment", token=payment_response.token
            )

            return payment_response

        try:
            response = self.webpayment_client.doWebPayment(
                version=PAYLINE_VERSION,
                payment={
                    "amount": order_info.amount_in_cents,
                    "currency": self.payline_currency,
                    "action": PAYMENT_ACTION,
                    "mode": PAYMENT_MODE,
                    "contractNumber": self.payline_contract_number,
                },
                returnURL=url_for("payment.process", _external=True),
                cancelURL=url_for("payment.cancel", _external=True),
                notificationURL=url_for("payment.notify", _external=True),
                order={
                    "ref": order_info.unique_ref(),
                    "amount": order_info.amount_in_cents,
                    "currency": self.payline_currency,
                    "date": order_info.date,
                    "details": order_info.details,
                    "country": self.payline_country,
                },
                selectedContractList={
                    "selectedContract": [self.payline_contract_number]
                },
                buyer={
                    "title": buyer_info.title,
                    "lastName": buyer_info.last_name,
                    "firstName": buyer_info.first_name,
                    "email": buyer_info.email,
                    "birthDate": buyer_info.birth_date,
                },
                merchantName=self.payline_merchant_name,
                privateDataList=order_info.private_data(),
                securityMode="SSL",
            )
            response = _to_dict(response)
            payment_response.result = PaymentResult(response["result"])

            if payment_response.result.is_accepted():
                payment_response.token = response["token"]
                payment_response.redirect_url = response["redirectURL"]

            return payment_response

        except (ZeepError, requests.RequestException, OSError) as err:
            # OSError and RequestException cover network errors and timeouts
            current_app.logger.error(f"Payment API error: {err}")

        return None

    def get_web_payment_details(self, token: str) -> PaymentDetails:
        """Returns the details about a payment that has been previously initiated

        :param token: The unique identifer returned by the :py:meth:`do_web_payment()` call
        :return: An object representing the payment details, or None if the API call failed
        """
        self.reload_config()

        if self.disabled():
            if self.mock_refused():
                return None
            # Dev mode, result is read from url parameters
            message = request.args.get("message")
            amount = request.args.get("amount")
            response = {
                "result": {
                    "code": "00000",
                    "shortMessage": message,
                    "longMessage": message,
                },
                "transaction": {"id": "12345678", "date": "02/05/2020 22:00:00"},
                "authorization": {"number": "A55A"},
                "payment": {"amount": amount},
            }
            return PaymentDetails(response)

        try:
            response = self.webpayment_client.getWebPaymentDetails(
                version=PAYLINE_VERSION, token=token
            )
            response = _to_dict(response)
            return PaymentDetails(response)

        except (ZeepError, requests.RequestException, OSError) as err:
            # OSError and RequestException cover network errors and timeouts
            current_app.logger.error(f"Payment API error: {err}")

        return None

    def _do_refund(self, payment_details: PaymentDetails) -> RefundDetails:
        """Tries to refund a previously approved online payment.

        Will first try a 'reset' call (cancel immediately the payment if it has not
        been debited yet), and if this fail will try a full 'refund' call.

        :param payment_details: The payment details as returned by :py:meth:`getWebPaymentDetails`
        :return: An object representing the response details, or None if the API call failed
        """
        self.reload_config()

        if self.disabled():
            if self.mock_refused():
                return None
            # Dev mode, refund always succeeds
            response = {
                "result": {
                    "code": "00000",
                    "shortMessage": "ACCEPTED",
                    "longMessage": "Transaction accepted",
                },
                "transaction": {"id": "12345678", "date": "02/05/2020 22:00:00"},
            }
            return RefundDetails(response)

        try:
            # First try reset in case payment has not been debited yet
            response = _to_dict(
                self.directpayment_client.doReset(
                    version=PAYLINE_VERSION,
                    transactionID=payment_details.transaction["id"],
                )
            )

            # If payment has already been debited, try full refund
            if response["result"]["code"] == "01917":
                response = _to_dict(
                    self.directpayment_client.doRefund(
                        version=PAYLINE_VERSION,
                        transactionID=payment_details.transaction["id"],
                        payment={
                            key: value
                            for key, value in payment_details.payment.items()
                            if key in PAYMENT_FIELDS
                        },
                    )
                )

            return RefundDetails(response)

        except (ZeepError, requests.RequestException, OSError) as err:
            # OSError and RequestException cover network errors and timeouts
            current_app.logger.error(f"Payment API error: {err}")

        return None

    def disabled(self) -> bool:
        """Check if Payline merchant Id has been set.
        :return: True if PaylineApi is disabled.
        """
        return not self.payline_merchant_id

    # PaymentProvider interface

    def create_checkout(self, payment: Payment, user: User) -> Optional[CheckoutResult]:
        """See :py:meth:`collectives.utils.payment_provider.PaymentProvider.create_checkout`"""
        order_info = OrderInfo(payment)
        buyer_info = BuyerInfo(user)
        payment_request = self.do_web_payment(order_info, buyer_info)

        if payment_request is None:
            return None

        return CheckoutResult(
            accepted=payment_request.result.is_accepted(),
            token=payment_request.token,
            redirect_url=payment_request.redirect_url,
            error_code=payment_request.result.code,
            error_message=payment_request.result.long_message,
        )

    def retrieve_remote_payment_status(
        self, payment: Payment
    ) -> Optional[PaymentStatusResult]:
        """See :py:meth:`collectives.utils.payment_provider.PaymentProvider.retrieve_remote_payment_status`"""
        details = self.get_web_payment_details(payment.processor_token)
        if details is None:
            return None

        return PaymentStatusResult(
            status=details.result.payment_status(),
            amount=details.amount(),
            raw_metadata=details.raw_metadata(),
        )

    def do_refund(self, payment: Payment) -> Optional[RefundResult]:
        """See :py:meth:`collectives.utils.payment_provider.PaymentProvider.do_refund`

        :param payment: The database payment entry to refund
        """
        details = PaymentDetails.from_metadata(payment.raw_metadata)
        refund_details = self._do_refund(details)
        if refund_details is None:
            return None

        return RefundResult(
            accepted=refund_details.result.is_accepted(),
            raw_metadata=refund_details.raw_metadata(),
            error_code=refund_details.result.code,
            error_message=refund_details.result.long_message,
        )

    def parse_callback(self, endpoint, args, form):
        """See :py:meth:`collectives.utils.payment_provider.PaymentProvider.parse_callback`

        Payline uses a different parameter name for its server-to-server
        `notify` calls (`token`) than for the user-facing `process`/`cancel`
        redirects (`paylinetoken`).
        """
        param = "token" if "notify" in endpoint else "paylinetoken"
        token = args.get(param)
        if token is None:
            token = form.get(param)
        return token

    @property
    def mock_callback_param(self) -> str:
        """:return: Payline uses ``paylinetoken`` for the mock payment page."""
        return "paylinetoken"


api: PaylineApi = PaylineApi()
""" PaylineApi object that will handle request to Payline.

`api` requires to be initialized with :py:meth:`PaylineApi.init_app` to be used.
"""
