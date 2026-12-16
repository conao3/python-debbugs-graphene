"""Build get_status requests and decode the returned bug map."""

import jinja2
from pydantic import ValidationError

from ...types import Bug, BugPendingEnum
from ..soap import DebbugsError, is_nil, local_name, response_payload, string_list

jinja_env = jinja2.Environment(autoescape=True)

xml = """\
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ns1="urn:Debbugs/SOAP"
    xmlns:ns3="urn:Debbugs/SOAP/TYPES"
    xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    soapenc:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"
>
    <soap:Body>
        <ns1:get_status>
            <ns1:bugs xsi:type="soapenc:Array" soapenc:arrayType="xsd:int[{{ bugs | length }}]">
                {%- for bug in bugs %}
                <ns1:bugs xsi:type="xsd:int">{{ bug }}</ns1:bugs>
                {%- endfor %}
            </ns1:bugs>
        </ns1:get_status>
    </soap:Body>
</soap:Envelope>
"""

template = jinja_env.from_string(xml)
_LIST_FIELDS = {"fixed_versions", "found_versions", "mergedwith", "tags"}
_OPTIONAL_NUMBERS = {"archived", "date", "last_modified", "log_modified", "unarchived"}
_PENDING = {status.value for status in BugPendingEnum}


def parse_response(document: bytes | str) -> dict[int, Bug]:
    result = {}
    seen = set()
    payload = response_payload(document, "get_status")
    for item in payload:
        parts = {local_name(child): child for child in item}
        key, value = parts.get("key"), parts.get("value")
        if key is None or value is None or is_nil(key):
            raise DebbugsError("Invalid get_status map entry")

        try:
            number = int(key.text or "")
        except ValueError as exc:
            raise DebbugsError("Invalid bug number in get_status response") from exc
        if not 1 <= number <= 2_147_483_647 or number in seen:
            raise DebbugsError("Invalid or duplicate bug number in get_status response")
        seen.add(number)
        if is_nil(value):
            continue

        fields = {"bug_num": number}
        for element in value:
            name = local_name(element)
            if name not in Bug.model_fields or name == "bug_num":
                continue
            text = element.text or ""
            if is_nil(element):
                fields[name] = None
            elif name in _LIST_FIELDS:
                fields[name] = string_list(element)
            elif name in _OPTIONAL_NUMBERS:
                fields[name] = text.strip() or None
            elif name == "pending":
                status = text.strip()
                fields[name] = status if status in _PENDING else None
            else:
                fields[name] = text

        try:
            result[number] = Bug.model_validate(fields)
        except ValidationError as exc:
            raise DebbugsError(
                f"Invalid status fields for Debbugs bug {number}"
            ) from exc
    return result
