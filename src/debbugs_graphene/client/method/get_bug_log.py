"""Build get_bug_log requests and decode log messages."""

import jinja2
from pydantic import ValidationError

from ...types import BugLog
from ..soap import DebbugsError, is_nil, local_name, response_payload

jinja_env = jinja2.Environment(autoescape=True)

xml = """\
<soap:Envelope
    soapenc:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:ns1="urn:Debbugs/SOAP"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/"
>
<soap:Body>
<ns1:get_bug_log>
<ns1:bugnumber xsi:type="xsd:int">{{ bug_number }}</ns1:bugnumber>
</ns1:get_bug_log>
</soap:Body>
</soap:Envelope>
"""

template = jinja_env.from_string(xml)


def parse_response(document: bytes | str) -> list[BugLog]:
    payload = response_payload(document, "get_bug_log")
    result = []
    for item in payload:
        if is_nil(item):
            continue
        fields = {}
        for element in item:
            name = local_name(element)
            if name not in BugLog.model_fields:
                continue
            if is_nil(element):
                fields[name] = None
            elif name == "attachments":
                if len(element):
                    fields[name] = [
                        child.text
                        for child in element
                        if child.text and not is_nil(child)
                    ]
                else:
                    fields[name] = (
                        [element.text] if (element.text or "").strip() else []
                    )
            else:
                fields[name] = (
                    element.text if name == "msg_num" else (element.text or "")
                )

        if not fields:
            raise DebbugsError("Invalid message in get_bug_log response")
        fields.setdefault("msg_num", None)
        try:
            result.append(BugLog.model_validate(fields))
        except ValidationError as exc:
            raise DebbugsError(
                "Invalid message fields in get_bug_log response"
            ) from exc
    return result
