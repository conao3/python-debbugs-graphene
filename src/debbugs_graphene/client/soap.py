"""Shared response decoding for the Debbugs SOAP 1.1 methods."""

import xml.etree.ElementTree as ET

DEBBUGS_NS = "urn:Debbugs/SOAP"
SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"


class DebbugsError(Exception):
    """A request to Debbugs failed or its response could not be decoded."""


class DebbugsFault(DebbugsError):
    """Debbugs returned a SOAP fault."""


def local_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def is_nil(element: ET.Element) -> bool:
    return element.get(f"{{{XSI_NS}}}nil") in ("true", "1")


def response_payload(document: bytes | str, operation: str) -> ET.Element:
    """Extract the single return value from the expected operation response."""
    try:
        envelope = ET.fromstring(document)
    except (ET.ParseError, LookupError) as exc:
        raise DebbugsError("Invalid Debbugs SOAP XML") from exc

    body = envelope.find(f"{{{SOAP_NS}}}Body")
    if envelope.tag != f"{{{SOAP_NS}}}Envelope" or body is None:
        raise DebbugsError("Missing Debbugs SOAP envelope or body")

    fault = body.find(f"{{{SOAP_NS}}}Fault")
    if fault is not None:
        detail = next(
            (element.text for element in fault if local_name(element) == "faultstring"),
            None,
        )
        raise DebbugsFault(detail or "Debbugs returned a SOAP fault")

    response = body.find(f"{{{DEBBUGS_NS}}}{operation}Response")
    if response is None or len(response) != 1:
        raise DebbugsError(f"Missing or ambiguous {operation} SOAP result")
    payload = response[0]
    if len(payload) == 0 and (payload.text or "").strip():
        raise DebbugsError(f"Invalid {operation} SOAP result")
    return payload


def string_list(element: ET.Element) -> list[str] | None:
    if is_nil(element):
        return None
    if len(element):
        return [
            value
            for child in element
            if not is_nil(child) and (value := (child.text or "").strip())
        ]
    return (element.text or "").split()
