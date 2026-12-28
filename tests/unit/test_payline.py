"""Unit tests for the Payline zeep SOAP client."""

import base64
import decimal
import json
from unittest.mock import MagicMock

import pytest
import requests
from lxml import etree
from zeep.exceptions import Fault
from zeep.proxy import ServiceProxy

from collectives.models import Configuration, db
from collectives.models.payment import Payment, PaymentStatus
from collectives.utils.payment_provider.payline import (
    BuyerInfo,
    OrderInfo,
    PaylineApi,
    PaymentDetails,
)


def _soap_response(content: bytes, status_code: int = 200) -> MagicMock:
    """Build a fake requests.Response carrying a SOAP XML envelope."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = content
    resp.headers = {"Content-Type": "text/xml; charset=utf-8"}
    return resp


DO_WEB_PAYMENT_OK = b"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:impl="http://impl.ws.payline.experian.com"
                  xmlns:obj="http://obj.ws.payline.experian.com">
  <soapenv:Body>
    <impl:doWebPaymentResponse>
      <impl:result>
        <obj:code>00000</obj:code>
        <obj:shortMessage>ACCEPTED</obj:shortMessage>
        <obj:longMessage>Transaction approved</obj:longMessage>
      </impl:result>
      <impl:token>tok_zeep_123</impl:token>
      <impl:redirectURL>https://homologation-webpayment.payline.com/v2/?token=tok_zeep_123</impl:redirectURL>
    </impl:doWebPaymentResponse>
  </soapenv:Body>
</soapenv:Envelope>"""

GET_WEB_PAYMENT_DETAILS_OK = b"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:impl="http://impl.ws.payline.experian.com"
                  xmlns:obj="http://obj.ws.payline.experian.com">
  <soapenv:Body>
    <impl:getWebPaymentDetailsResponse>
      <impl:result>
        <obj:code>00000</obj:code>
        <obj:shortMessage>ACCEPTED</obj:shortMessage>
        <obj:longMessage>Transaction approved</obj:longMessage>
      </impl:result>
      <impl:transaction>
        <obj:id>13289144956729</obj:id>
        <obj:date>16/10/2022 16:49:56</obj:date>
      </impl:transaction>
      <impl:payment>
        <obj:amount>1000</obj:amount>
        <obj:currency>978</obj:currency>
        <obj:action>101</obj:action>
        <obj:mode>CPT</obj:mode>
        <obj:contractNumber>1234567</obj:contractNumber>
      </impl:payment>
      <impl:authorization>
        <obj:number>A55A</obj:number>
        <obj:date>16/10/2022 16:49:56</obj:date>
      </impl:authorization>
    </impl:getWebPaymentDetailsResponse>
  </soapenv:Body>
</soapenv:Envelope>"""


def _refund_xml(tag: str, code: str, short_message: str, long_message: str) -> bytes:
    """Build a SOAP response envelope for doReset or doRefund."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:impl="http://impl.ws.payline.experian.com"
                  xmlns:obj="http://obj.ws.payline.experian.com">
  <soapenv:Body>
    <impl:{tag}>
      <impl:result>
        <obj:code>{code}</obj:code>
        <obj:shortMessage>{short_message}</obj:shortMessage>
        <obj:longMessage>{long_message}</obj:longMessage>
      </impl:result>
      <impl:transaction>
        <obj:id>987654321</obj:id>
        <obj:date>16/10/2022 17:00:00</obj:date>
      </impl:transaction>
    </impl:{tag}>
  </soapenv:Body>
</soapenv:Envelope>""".encode("utf-8")


@pytest.fixture
def configured_payline(app):
    """Return a fresh PaylineApi configured with test credentials and timeout."""
    values = {
        "PAYLINE_MERCHANT_ID": "merchant-id",
        "PAYLINE_ACCESS_KEY": "secret-access-key",
        "PAYLINE_CONTRACT_NUMBER": "1234567",
        "PAYLINE_MERCHANT_NAME": "CAF Annecy",
        "PAYLINE_CURRENCY": "978",
        "PAYLINE_COUNTRY": "FR",
        "PAYMENT_PROCESSOR_TIMEOUT": 15,
    }
    for key, val in values.items():
        Configuration.get_item(key).content = val
    db.session.commit()
    for key in values:
        Configuration.uncache(key)

    api = PaylineApi()
    yield api

    for key in values:
        Configuration.uncache(key)


def _sample_order_and_buyer():
    """Create minimal OrderInfo and BuyerInfo objects for do_web_payment tests."""
    order = OrderInfo()
    order.amount_in_cents = 1000
    order.date = "16/10/2022 16:49"
    order.details = {"details": [{"ref": 1, "comment": "Sortie", "price": 1000}]}
    order.metadata = {"collective": "Alpi", "activite": ["Alpinisme"]}
    order.unique_ref = lambda: "CAF20221016TEST"

    buyer = BuyerInfo()
    buyer.title = "M."
    buyer.first_name = "Jean"
    buyer.last_name = "Dupont"
    buyer.email = "jean@example.com"
    buyer.birth_date = "1990/01/01"
    return order, buyer


def test_create_client_sets_auth_and_timeout(app, configured_payline):
    """_create_client returns a ServiceProxy configured with Basic auth and timeout."""
    configured_payline.reload_config()
    service = configured_payline._create_client(app.config["PAYLINE_WSDL"])  # pylint: disable=protected-access
    assert isinstance(service, ServiceProxy)

    transport = service._client.transport  # pylint: disable=protected-access
    assert transport.session.auth == ("merchant-id", "secret-access-key")
    assert transport.load_timeout == 15
    assert transport.operation_timeout == 15


def test_reload_config_resets_clients_on_auth_or_timeout_change(
    app, configured_payline
):
    """Changing merchant id, access key, or timeout clears cached SOAP clients."""
    configured_payline.reload_config()
    configured_payline._webpayment_client = object()  # pylint: disable=protected-access
    configured_payline._directpayment_client = object()  # pylint: disable=protected-access

    Configuration.get_item("PAYLINE_ACCESS_KEY").content = "rotated-key"
    db.session.commit()
    Configuration.uncache("PAYLINE_ACCESS_KEY")

    configured_payline.reload_config()
    assert configured_payline._webpayment_client is None  # pylint: disable=protected-access
    assert configured_payline._directpayment_client is None  # pylint: disable=protected-access


def test_do_web_payment_zeep(app, configured_payline, monkeypatch):
    """do_web_payment sends valid SOAP XML with auth/timeout and parses response."""
    captured = {}

    def fake_send(self, request, **kwargs):
        captured["auth_header"] = request.headers.get("Authorization")
        captured["timeout"] = kwargs.get("timeout")
        captured["body"] = (
            request.body.decode("utf-8")
            if isinstance(request.body, bytes)
            else request.body
        )
        return _soap_response(DO_WEB_PAYMENT_OK)

    monkeypatch.setattr(requests.Session, "send", fake_send)

    order, buyer = _sample_order_and_buyer()
    with app.test_request_context("/"):
        req = configured_payline.do_web_payment(order, buyer)

    assert req is not None
    assert req.result.is_accepted()
    assert req.token == "tok_zeep_123"
    assert req.redirect_url.endswith("token=tok_zeep_123")

    expected_auth = base64.b64encode(b"merchant-id:secret-access-key").decode("ascii")
    assert captured["auth_header"] == f"Basic {expected_auth}"
    assert captured["timeout"] == 15
    assert (
        "<ns12:selectedContract" in captured["body"]
        or "selectedContract>" in captured["body"]
    )
    assert "1234567" in captured["body"]
    assert "privateData>" in captured["body"]
    assert "Alpinisme" in captured["body"]
    assert "CAF20221016TEST" in captured["body"]


def test_get_web_payment_details_zeep(app, configured_payline, monkeypatch):
    """get_web_payment_details returns serialized PaymentDetails with valid JSON metadata."""
    monkeypatch.setattr(
        requests.Session,
        "send",
        lambda self, request, **kwargs: _soap_response(GET_WEB_PAYMENT_DETAILS_OK),
    )

    details = configured_payline.get_web_payment_details("tok_zeep_123")
    assert details is not None
    assert isinstance(details.response, dict)
    assert details.result.payment_status() == PaymentStatus.Approved
    assert details.amount() == decimal.Decimal("10")
    assert details.transaction["id"] == "13289144956729"
    assert details.authorization["number"] == "A55A"
    parsed = json.loads(details.raw_metadata())
    assert parsed["payment"]["amount"] == "1000"


def test_do_refund_reset_accepted(app, configured_payline, monkeypatch):
    """_do_refund stops after doReset when the transaction has not been debited yet."""
    calls = []

    def fake_send(self, request, **kwargs):
        body = (
            request.body.decode("utf-8")
            if isinstance(request.body, bytes)
            else request.body
        )
        calls.append(body)
        return _soap_response(
            _refund_xml("doResetResponse", "00000", "ACCEPTED", "Reset accepted")
        )

    monkeypatch.setattr(requests.Session, "send", fake_send)

    details = PaymentDetails(
        {
            "result": {"code": "00000", "shortMessage": "ACCEPTED", "longMessage": ""},
            "transaction": {"id": "13289144956729"},
            "payment": {
                "amount": "1000",
                "currency": "978",
                "action": "101",
                "mode": "CPT",
                "contractNumber": "1234567",
            },
        }
    )

    refund = configured_payline._do_refund(details)  # pylint: disable=protected-access
    assert refund is not None
    assert refund.result.is_accepted()
    assert refund.transaction["id"] == "987654321"
    assert isinstance(refund.response, dict)
    assert json.loads(refund.raw_metadata())["result"]["code"] == "00000"
    assert len(calls) == 1
    assert "doResetRequest" in calls[0]


def test_do_refund_fallback_to_do_refund(app, configured_payline, monkeypatch):
    """_do_refund falls back to doRefund when doReset returns code 01917."""
    calls = []

    def fake_send(self, request, **kwargs):
        body = (
            request.body.decode("utf-8")
            if isinstance(request.body, bytes)
            else request.body
        )
        calls.append(body)
        if "doResetRequest" in body:
            return _soap_response(
                _refund_xml("doResetResponse", "01917", "REFUSED", "Already captured")
            )
        return _soap_response(
            _refund_xml("doRefundResponse", "00000", "ACCEPTED", "Refund accepted")
        )

    monkeypatch.setattr(requests.Session, "send", fake_send)

    details = PaymentDetails(
        {
            "result": {"code": "00000", "shortMessage": "ACCEPTED", "longMessage": ""},
            "transaction": {"id": "13289144956729"},
            "payment": {
                "amount": "1000",
                "currency": "978",
                "action": "101",
                "mode": "CPT",
                "contractNumber": "1234567",
            },
        }
    )

    refund = configured_payline._do_refund(details)  # pylint: disable=protected-access
    assert refund is not None
    assert refund.result.is_accepted()
    assert refund.result.long_message == "Refund accepted"
    assert len(calls) == 2
    assert "doResetRequest" in calls[0]
    assert "doRefundRequest" in calls[1]
    assert "<ns1:amount" in calls[1] or "amount>1000" in calls[1]


@pytest.mark.parametrize(
    "exc",
    [
        Fault("SOAP error"),
        requests.ConnectionError("network down"),
        OSError("socket timeout"),
    ],
)
def test_soap_and_network_errors_return_none(app, configured_payline, monkeypatch, exc):
    """SOAP faults and network/OS errors are caught and return None."""
    fake_client = MagicMock()
    fake_client.doWebPayment.side_effect = exc
    fake_client.getWebPaymentDetails.side_effect = exc
    fake_client.doReset.side_effect = exc
    monkeypatch.setattr(
        configured_payline, "_create_client", lambda wsdl_path: fake_client
    )

    order, buyer = _sample_order_and_buyer()
    details = PaymentDetails(
        {
            "result": {"code": "00000", "shortMessage": "ACCEPTED", "longMessage": ""},
            "transaction": {"id": "123"},
            "payment": {"amount": "1000"},
        }
    )

    with app.test_request_context("/"):
        assert configured_payline.do_web_payment(order, buyer) is None
        assert configured_payline.get_web_payment_details("tok") is None
        assert configured_payline._do_refund(details) is None  # pylint: disable=protected-access


def _soap_bodies(monkeypatch, *responses):
    """Answer the next SOAP calls with the given responses, in order.

    :return: The list filled with the body of each request sent
    """
    bodies = []
    queue = list(responses)

    def fake_send(self, request, **kwargs):
        bodies.append(request.body.decode("utf-8"))
        return _soap_response(queue.pop(0))

    monkeypatch.setattr(requests.Session, "send", fake_send)
    return bodies


def test_requests_only_carry_values(app, configured_payline, monkeypatch):
    """Unset elements of the WSDL are left out of the requests, not sent as nil."""
    bodies = _soap_bodies(
        monkeypatch,
        DO_WEB_PAYMENT_OK,
        _refund_xml("doResetResponse", "00000", "ACCEPTED", "Reset accepted"),
    )
    order, buyer = _sample_order_and_buyer()

    with app.test_request_context("/"):
        configured_payline.do_web_payment(order, buyer)
    details = PaymentDetails(
        {
            "result": {"code": "00000", "shortMessage": "ACCEPTED", "longMessage": ""},
            "transaction": {"id": "123"},
            "payment": {},
        }
    )
    configured_payline._do_refund(details)  # pylint: disable=protected-access

    assert len(bodies) == 2
    for body in bodies:
        assert "nil=" not in body


def _disturb(element):
    """Reverse the order of the elements of a response, and add to each of them
    an element the WSDL does not know."""
    children = list(element)
    if not children:
        return
    for child in children:
        _disturb(child)
        element.remove(child)
    element.append(element.makeelement("{http://obj.ws.payline.experian.com}new"))
    element.extend(reversed(children))


def test_unexpected_response_elements_lose_nothing(
    app, configured_payline, monkeypatch
):
    """Unknown or reordered elements do not hide the other ones."""
    envelope = etree.fromstring(GET_WEB_PAYMENT_DETAILS_OK)
    _disturb(envelope[0][0])
    _soap_bodies(monkeypatch, GET_WEB_PAYMENT_DETAILS_OK, etree.tostring(envelope))

    expected = configured_payline.get_web_payment_details("tok")
    disturbed = configured_payline.get_web_payment_details("tok")

    assert disturbed.response == expected.response
    assert json.loads(disturbed.raw_metadata()) == expected.response


def test_refund_from_metadata_of_previous_client(app, configured_payline, monkeypatch):
    """Metadata stored with null values, or with fields unknown to the WSDL, can
    still be refunded."""
    bodies = _soap_bodies(
        monkeypatch,
        _refund_xml("doResetResponse", "01917", "REFUSED", "Already captured"),
        _refund_xml("doRefundResponse", "00000", "ACCEPTED", "Refund accepted"),
    )
    payment = Payment()
    payment.raw_metadata = json.dumps(
        {
            "result": {"code": "00000", "shortMessage": "ACCEPTED", "longMessage": ""},
            "transaction": {"id": "13289144956729", "fraudResult": None},
            "payment": {
                "amount": "1000",
                "currency": "978",
                "action": "101",
                "mode": "CPT",
                "differedActionDate": None,
                "cardBrand": None,
                "unknownField": "x",
            },
        }
    )

    refund = configured_payline.do_refund(payment)

    assert refund.accepted
    assert ">1000<" in bodies[1]
    assert "unknownField" not in bodies[1]
    assert "differedActionDate" not in bodies[1]


@pytest.mark.parametrize(
    "content",
    [
        b"Bad gateway",
        GET_WEB_PAYMENT_DETAILS_OK.split(b"</obj:amount>", maxsplit=1)[0],
    ],
    ids=["plain_text", "truncated"],
)
def test_malformed_response_is_an_error(app, configured_payline, monkeypatch, content):
    """A damaged response is reported as a failed call, not read partially."""
    _soap_bodies(monkeypatch, content)

    assert configured_payline.get_web_payment_details("tok") is None
