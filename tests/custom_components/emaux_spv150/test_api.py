"""Tests for the low-level pump HTTP client."""

import asyncio
from unittest.mock import MagicMock

import pytest
from aiohttp import ClientConnectorError, ClientError, ClientResponseError, RequestInfo
from aiohttp.client_reqrep import ConnectionKey
from multidict import CIMultiDict, CIMultiDictProxy
from yarl import URL

from custom_components.emaux_spv150.api import PumpAPI, PumpError


class _FakeResponse:
    """Minimal async-context-manager stand-in for an aiohttp response."""

    def __init__(self, text: str = "", enter_exc: Exception | None = None) -> None:
        self._text = text
        self._enter_exc = enter_exc

    def raise_for_status(self) -> None:
        return None

    async def text(self) -> str:
        return self._text

    async def __aenter__(self) -> _FakeResponse:
        if self._enter_exc is not None:
            raise self._enter_exc
        return self

    async def __aexit__(self, *args) -> bool:
        return False


def _session(text: str = "", enter_exc: Exception | None = None) -> MagicMock:
    session = MagicMock()
    session.get = MagicMock(return_value=_FakeResponse(text, enter_exc))
    return session


@pytest.mark.asyncio
async def test_get_status_success():
    api = PumpAPI("192.168.1.50", _session('{"CurrentSpeed": "1500", "RunningStatus": "1"}'))
    result = await api.get_status()
    assert result["CurrentSpeed"] == "1500"


@pytest.mark.asyncio
async def test_get_status_client_error_raises():
    api = PumpAPI("192.168.1.50", _session(enter_exc=ClientError("connection refused")))
    with pytest.raises(PumpError, match="Pump request failed: ClientError"):
        await api.get_status()


@pytest.mark.asyncio
async def test_get_status_timeout_raises():
    api = PumpAPI("192.168.1.50", _session(enter_exc=TimeoutError()), timeout=7)
    with pytest.raises(PumpError, match="timed out after 7s"):
        await api.get_status()


@pytest.mark.asyncio
async def test_get_status_invalid_json_raises():
    api = PumpAPI("192.168.1.50", _session("<html>500 error</html>"))
    with pytest.raises(PumpError, match="unreadable"):
        await api.get_status()


@pytest.mark.asyncio
async def test_get_status_oversized_number_raises():
    """Python refuses to read an integer of more than 4300 digits: a failure, not a crash of the poll."""
    api = PumpAPI("192.168.1.50", _session('{"CurrentSpeed": ' + "9" * 5000 + "}"))
    with pytest.raises(PumpError, match="unreadable"):
        await api.get_status()


@pytest.mark.asyncio
async def test_requests_are_sent_one_at_a_time():
    """The pump's small web server never gets a command while a status read is in progress."""
    in_progress = 0
    most_in_progress = 0

    class SlowResponse(_FakeResponse):
        async def text(self) -> str:
            nonlocal in_progress, most_in_progress
            in_progress += 1
            most_in_progress = max(most_in_progress, in_progress)
            await asyncio.sleep(0)
            in_progress -= 1
            return '{"CurrentSpeed": "1500", "SetCurrentSpeed": 1800}'

    session = MagicMock()
    session.get = MagicMock(side_effect=lambda *args, **kwargs: SlowResponse())
    api = PumpAPI("192.168.1.50", session)

    await asyncio.gather(api.get_status(), api.set_key("SetCurrentSpeed", 1800))

    assert session.get.call_count == 2
    assert most_in_progress == 1


@pytest.mark.asyncio
async def test_get_status_empty_object_raises():
    """An empty status carries no reading: it is a failure, not a pump with every value unknown."""
    api = PumpAPI("192.168.1.50", _session("{}"))
    with pytest.raises(PumpError, match="empty status"):
        await api.get_status()


@pytest.mark.asyncio
async def test_set_key_success():
    api = PumpAPI("192.168.1.50", _session('{"SetCurrentSpeed": 1800}'))
    assert await api.set_key("SetCurrentSpeed", 1800) == "1800"


@pytest.mark.asyncio
async def test_set_key_not_acknowledged_raises():
    api = PumpAPI("192.168.1.50", _session("{}"))
    with pytest.raises(PumpError, match="did not acknowledge"):
        await api.set_key("SetCurrentSpeed", 1800)


@pytest.mark.asyncio
async def test_set_key_url_is_encoded():
    session = _session('{"Weird&Key": 1}')
    api = PumpAPI("192.168.1.50", session)
    await api.set_key("Weird&Key", 1)
    called_url = session.get.call_args.args[0]
    # The raw "&" must be percent-encoded so it cannot inject extra params.
    assert "Weird&Key" not in called_url
    assert "Weird%26Key" in called_url


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", ["[1, 2]", "null", '"busy"'])
async def test_get_status_non_object_json_raises(payload):
    """Valid JSON that is not an object is a failure, not a crash of the poll."""
    api = PumpAPI("192.168.1.50", _session(payload))
    with pytest.raises(PumpError, match="not an object"):
        await api.get_status()


@pytest.mark.asyncio
async def test_get_status_undecodable_body_raises():
    """A body that is not valid text is a failure, not a crash of the poll."""
    response = _FakeResponse()
    response.text = MagicMock(side_effect=UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"))
    session = MagicMock()
    session.get = MagicMock(return_value=response)
    api = PumpAPI("192.168.1.50", session)
    with pytest.raises(PumpError, match="unreadable"):
        await api.get_status()


def _connector_error() -> ClientConnectorError:
    key = ConnectionKey("192.168.1.50", 80, False, True, None, None, None)
    return ClientConnectorError(key, OSError(113, "No route to host"))


def _http_error() -> ClientResponseError:
    url = URL("http://192.168.1.50/cgi-bin/EpvCgi")
    request = RequestInfo(url, "GET", CIMultiDictProxy(CIMultiDict()), url)
    return ClientResponseError(request, (), status=500, message="Internal Server Error")


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [_connector_error(), _http_error()], ids=["connect", "http"])
async def test_errors_never_carry_the_pump_address(error):
    """aiohttp messages contain host:port; the error shown in the UI and logs must not reveal the LAN layout."""
    api = PumpAPI("192.168.1.50", _session(enter_exc=error))

    with pytest.raises(PumpError) as exc_info:
        await api.get_status()

    assert "192.168.1.50" not in str(exc_info.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("host", "base_url"),
    [
        ("192.168.1.50", "http://192.168.1.50/cgi-bin/"),
        ("pump.local", "http://pump.local/cgi-bin/"),
        ("2001:db8::50", "http://[2001:db8::50]/cgi-bin/"),
    ],
)
async def test_requests_are_sent_to_the_host(host, base_url):
    """An IPv6 address is written in brackets in the URL; an IPv4 address or a hostname as is."""
    session = _session('{"CurrentSpeed": "1500", "SetCurrentSpeed": 1800}')
    api = PumpAPI(host, session)

    await api.get_status()
    await api.set_key("SetCurrentSpeed", 1800)

    status_call, command_call = session.get.call_args_list
    assert status_call.args[0].startswith(base_url)
    assert command_call.args[0].startswith(base_url)
