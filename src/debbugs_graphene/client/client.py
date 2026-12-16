"""HTTP transport for the Debbugs SOAP client."""

from collections.abc import Iterable
from math import isfinite

import requests

from ..types import Bug, BugLog
from .method import get_bug_log, get_status
from .soap import DEBBUGS_NS, DebbugsError, DebbugsFault, response_payload


def _bug_number(value: int) -> int:
    if type(value) is not int or not 1 <= value <= 2_147_483_647:
        raise ValueError("Bug numbers must be positive 32-bit integers")
    return value


class DebbugsClient:
    """Read from an explicit endpoint, optionally using a caller-owned session."""

    def __init__(
        self,
        endpoint: str,
        *,
        timeout: float = 10.0,
        session: requests.Session | None = None,
    ) -> None:
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("The request timeout must be finite and positive")
        self.endpoint = endpoint
        self.timeout = timeout
        self._session = session

    def get_status(self, bug_numbers: Iterable[int]) -> dict[int, Bug]:
        """Return records that exist, keyed by bug number."""
        numbers = list(dict.fromkeys(_bug_number(number) for number in bug_numbers))
        if not numbers:
            return {}
        body = get_status.template.render(bugs=numbers)
        return get_status.parse_response(self._post("get_status", body))

    def get_bug_log(self, bug_number: int) -> list[BugLog]:
        """Return messages in the order supplied by Debbugs."""
        body = get_bug_log.template.render(
            bug_number=_bug_number(bug_number),
        )
        return get_bug_log.parse_response(self._post("get_bug_log", body))

    def _post(self, operation: str, body: str) -> bytes:
        post = requests.post if self._session is None else self._session.post
        try:
            response = post(
                self.endpoint,
                data=body.encode("utf-8"),
                headers={
                    "Content-Type": "text/xml; charset=utf-8",
                    "SOAPAction": f'"{DEBBUGS_NS}#{operation}"',
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.HTTPError as exc:
            if exc.response is not None:
                try:
                    response_payload(exc.response.content, operation)
                except DebbugsFault:
                    raise
                except DebbugsError:
                    pass
                raise DebbugsError(
                    f"Debbugs {operation} returned HTTP {exc.response.status_code}",
                ) from exc
            raise DebbugsError(f"Debbugs {operation} request failed") from exc
        except requests.RequestException as exc:
            raise DebbugsError(f"Debbugs {operation} request failed") from exc
        return response.content
