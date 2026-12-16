import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock

import requests

from debbugs_graphene.client import DebbugsClient, DebbugsError, DebbugsFault

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
DEBBUGS_NS = "urn:Debbugs/SOAP"
SOAP_ENC_NS = "http://schemas.xmlsoap.org/soap/encoding/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"


def envelope(body):
    return (
        f'<env:Envelope xmlns:env="{SOAP_NS}" xmlns:d="{DEBBUGS_NS}" '
        f'xmlns:enc="{SOAP_ENC_NS}" xmlns:xsi="{XSI_NS}">'
        f"<env:Body>{body}</env:Body></env:Envelope>"
    ).encode("utf-8")


def response(operation, content, status=200):
    return http_response(
        envelope(f"<d:{operation}Response>{content}</d:{operation}Response>"), status
    )


def http_response(content, status=200):
    result = requests.Response()
    result.status_code = status
    result._content = content
    return result


STATUS = """
<d:s-gensym42>
  <d:item>
    <d:key>42</d:key>
    <d:value>
      <d:bug_num>99</d:bug_num>
      <d:subject>Résumé &amp; issue</d:subject>
      <d:summary/>
      <d:owner xsi:nil="true"/>
      <d:tags>  patch
       help </d:tags>
      <d:archived>0</d:archived>
      <d:pending>done</d:pending>
      <d:fixed_versions>app/2.0  app/2.1</d:fixed_versions>
      <d:found_versions><d:item>app/1.0</d:item><d:item xsi:nil="1"/></d:found_versions>
      <d:mergedwith> 44 45 </d:mergedwith>
      <d:date>1700000000</d:date>
      <d:last_modified/>
      <d:future_extension>ignored</d:future_extension>
    </d:value>
  </d:item>
  <item><key>43</key><value><pending>forwarded</pending><tags/></value></item>
  <item><key>44</key><value xsi:nil="true"/></item>
</d:s-gensym42>
"""

LOG = """
<enc:Array>
  <d:item>
    <d:msg_num>7</d:msg_num>
    <d:header>Subject: first</d:header>
    <d:body>line 1&#10;  line 2</d:body>
    <d:attachments><d:item>my file.txt</d:item><d:item xsi:nil="true"/></d:attachments>
  </d:item>
  <d:item xsi:nil="1"/>
  <item><header/><body xsi:nil="true"/><attachments>another file.txt</attachments></item>
  <item><msg_num>2</msg_num><attachments/></item>
</enc:Array>
"""


class DebbugsClientTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock(spec=requests.Session)
        self.client = DebbugsClient(
            "https://debbugs.example.invalid/soap", timeout=4, session=self.session
        )

    def test_status_decodes_map_and_normalizes_lists(self):
        self.session.post.return_value = response("get_status", STATUS)
        self.session.post.return_value.encoding = (
            "ascii"  # XML bytes retain their encoding.
        )
        bugs = self.client.get_status(number for number in (42, 43, 42, 44))
        self.assertEqual(list(bugs), [42, 43])
        bug = bugs[42]
        self.assertEqual(bug.subject, "Résumé & issue")
        self.assertEqual(bug.summary, "")
        self.assertIsNone(bug.owner)
        self.assertEqual(bug.tags, ["patch", "help"])
        self.assertIs(bug.archived, False)
        self.assertEqual(bug.pending.value, "done")
        self.assertEqual(bug.fixed_versions, ["app/2.0", "app/2.1"])
        self.assertEqual(bug.found_versions, ["app/1.0"])
        self.assertEqual(bug.mergedwith, [44, 45])
        self.assertEqual(bug.date.isoformat(), "2023-11-14T22:13:20+00:00")
        self.assertIsNone(bug.last_modified)
        self.assertIsNone(bugs[43].pending)
        self.assertEqual(bugs[43].tags, [])
        self.session.post.assert_called_once()
        (url,) = self.session.post.call_args.args
        self.assertEqual(url, "https://debbugs.example.invalid/soap")
        kwargs = self.session.post.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 4)
        self.assertEqual(
            kwargs["headers"],
            {
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": '"urn:Debbugs/SOAP#get_status"',
            },
        )
        numbers = ET.fromstring(kwargs["data"]).findall(
            f".//{{{DEBBUGS_NS}}}get_status/{{{DEBBUGS_NS}}}bugs/{{{DEBBUGS_NS}}}bugs",
        )
        self.assertEqual([number.text for number in numbers], ["42", "43", "44"])

    def test_log_keeps_message_order_and_whitespace(self):
        self.session.post.return_value = response("get_bug_log", LOG)
        logs = self.client.get_bug_log(413)
        self.assertEqual([log.msg_num for log in logs], [7, None, 2])
        self.assertEqual(logs[0].body, "line 1\n  line 2")
        self.assertEqual(logs[0].attachments, ["my file.txt"])
        self.assertEqual(logs[1].header, "")
        self.assertIsNone(logs[1].body)
        self.assertEqual(logs[1].attachments, ["another file.txt"])
        self.assertEqual(logs[2].attachments, [])
        body = ET.fromstring(self.session.post.call_args.kwargs["data"])
        self.assertEqual(body.findtext(f".//{{{DEBBUGS_NS}}}bugnumber"), "413")

    def test_empty_results(self):
        self.assertEqual(self.client.get_status([]), {})
        self.session.post.assert_not_called()
        self.session.post.return_value = response("get_status", "<d:s-gensym12/>")
        self.assertEqual(self.client.get_status([42]), {})
        self.session.post.return_value = response("get_bug_log", "<enc:Array/>")
        self.assertEqual(self.client.get_bug_log(42), [])

    def test_validation_does_not_call_transport(self):
        for number in (None, False, 0, -1, 2**31, "42", 1.5):
            with (
                self.subTest(number=number),
                self.assertRaisesRegex(
                    ValueError,
                    "positive 32-bit integers",
                ),
            ):
                self.client.get_bug_log(number)
        with self.assertRaises(ValueError):
            self.client.get_status([42, 0])
        for timeout in (0, -1, float("inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                DebbugsClient("https://example.invalid", timeout=timeout)
        self.session.post.assert_not_called()

    def test_faults_report_the_server_message_for_success_and_error_http_status(self):
        fault = envelope(
            "<env:Fault><faultcode>env:Server</faultcode>"
            "<faultstring>Example upstream refusal</faultstring></env:Fault>",
        )
        for status in (200, 500):
            with self.subTest(status=status):
                self.session.post.return_value = http_response(fault, status)
                with self.assertRaisesRegex(DebbugsFault, "Example upstream refusal"):
                    self.client.get_status([42])

    def test_transport_errors_hide_response_contents(self):
        self.session.post.side_effect = requests.Timeout("internal transport details")
        with self.assertRaisesRegex(
            DebbugsError, "^Debbugs get_status request failed$"
        ):
            self.client.get_status([42])
        self.session.post.side_effect = None
        self.session.post.return_value = http_response(
            b"<html>proxy offline</html>", 503
        )
        with self.assertRaisesRegex(
            DebbugsError, "^Debbugs get_status returned HTTP 503$"
        ):
            self.client.get_status([42])

    def test_malformed_status_responses_are_explicit_errors(self):
        samples = [
            http_response(b"<broken"),
            http_response(b"<not-soap />"),
            http_response(envelope("<d:differentResponse/>")),
            response("get_status", "<map/><unexpected/>"),
            response("get_status", "<map>not a map</map>"),
            response(
                "get_status", "<map><item><key>not-a-number</key><value/></item></map>"
            ),
            response("get_status", "<map><item><key>42</key></item></map>"),
            response(
                "get_status",
                "<map><item><key>42</key><value>"
                "<archived>unexpected</archived></value></item></map>",
            ),
            response(
                "get_status",
                "<map><item><key>42</key><value/></item>"
                "<item><key>42</key><value/></item></map>",
            ),
        ]
        for sample in samples:
            with self.subTest(content=sample.content):
                self.session.post.return_value = sample
                with self.assertRaises(DebbugsError):
                    self.client.get_status([42])

    def test_malformed_log_number_reports_validation_error(self):
        self.session.post.return_value = response(
            "get_bug_log",
            "<enc:Array><item><msg_num>not-a-number</msg_num></item></enc:Array>",
        )
        with self.assertRaisesRegex(DebbugsError, "Invalid message fields"):
            self.client.get_bug_log(42)
