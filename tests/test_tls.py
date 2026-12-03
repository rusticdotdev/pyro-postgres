import json
import os
import subprocess
import sys
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pytest

from pyro_postgres import Opts
from pyro_postgres.async_ import Conn as AsyncConn
from pyro_postgres.error import IncorrectApiUsageError, PostgresError
from pyro_postgres.sync import Conn

from .conftest import get_test_db_url

SSL_QUERY = "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"


def with_query(url: str, **params: str) -> str:
    parts = urlsplit(url)
    query = {
        "upgrade_to_unix_socket": "false",
        **dict(parse_qsl(parts.query)),
        **params,
    }
    return urlunsplit(parts._replace(query=urlencode(query)))


def with_netloc(url: str, host: str | None = None, password: str | None = None) -> str:
    parts = urlsplit(url)
    netloc = f"{parts.username}:{password or parts.password}@{host or parts.hostname}"
    if parts.port is not None:
        netloc += f":{parts.port}"
    return urlunsplit(parts._replace(netloc=netloc))


@dataclass
class Server:
    base_url: str
    certificate_authority: str | None = None

    def url(self, **params: str) -> str:
        return with_query(self.base_url, **params)

    def opts(self, mode: str) -> Opts:
        return Opts(self.url()).tls_mode(mode)


@pytest.fixture(scope="session")
def tls_server():
    url = os.environ.get("TLS_DATABASE_URL")
    certificate_authority = os.environ.get("TLS_CA_FILE")
    if not url or not certificate_authority:
        pytest.skip("TLS_DATABASE_URL and TLS_CA_FILE are not set")
    return Server(url, certificate_authority)


@pytest.fixture(scope="session")
def plain_server():
    server = Server(get_test_db_url())
    conn = Conn(Opts(server.url()).tls_mode("insecure"))
    try:
        ssl = conn.query_first("SHOW ssl")[0]
    finally:
        conn.close()
    if ssl == "on":
        pytest.skip("the server at DATABASE_URL has ssl enabled")
    return server


def sync_ssl(target) -> bool | None:
    conn = Conn(target)
    try:
        first = conn.query_first(SSL_QUERY)
        second = conn.query_first("SELECT 1 + 1")
        assert second[0] == 2
        conn.ping()
        assert conn.query_first(SSL_QUERY) == first
        return first[0]
    finally:
        conn.close()


async def async_ssl(target) -> bool | None:
    conn = await AsyncConn.new(target)
    try:
        first = await conn.query_first(SSL_QUERY)
        second = await conn.query_first("SELECT 1 + 1")
        assert second[0] == 2
        await conn.ping()
        assert await conn.query_first(SSL_QUERY) == first
        return first[0]
    finally:
        await conn.close()


class TestTlsModeOpts:
    def test_valid_modes_return_opts(self):
        for mode in ["insecure", "pki", "channel-binding", "hardened"]:
            assert isinstance(Opts(get_test_db_url()).tls_mode(mode), Opts)

    def test_invalid_modes_raise(self):
        for mode in [
            "",
            "INSECURE",
            "Pki",
            "channel_binding",
            "disable",
            "require",
            "verify-full",
            "hardened ",
            "pki\x00",
            "인증",
        ]:
            with pytest.raises(IncorrectApiUsageError):
                Opts(get_test_db_url()).tls_mode(mode)

    def test_non_string_modes_raise(self):
        for mode in [None, 1, True, b"pki", ["pki"]]:
            with pytest.raises(TypeError):
                Opts(get_test_db_url()).tls_mode(mode)

    def test_invalid_mode_in_url_raises(self):
        with pytest.raises(PostgresError, match="Invalid tls_mode"):
            Opts(with_query(get_test_db_url(), tls_mode="bogus"))


class TestTlsServerSync:
    def test_insecure_uses_tls(self, tls_server):
        assert sync_ssl(tls_server.opts("insecure")) is True

    def test_channel_binding_uses_tls(self, tls_server):
        assert sync_ssl(tls_server.opts("channel-binding")) is True

    def test_pki_untrusted_raises(self, tls_server):
        with pytest.raises(PostgresError):
            Conn(tls_server.opts("pki"))

    def test_hardened_untrusted_raises(self, tls_server):
        with pytest.raises(PostgresError):
            Conn(tls_server.opts("hardened"))

    def test_tls_mode_url_param(self, tls_server):
        assert sync_ssl(tls_server.url(tls_mode="insecure")) is True
        assert sync_ssl(tls_server.url(tls_mode="channel-binding")) is True
        with pytest.raises(PostgresError):
            Conn(tls_server.url(tls_mode="pki"))
        with pytest.raises(PostgresError):
            Conn(tls_server.url(tls_mode="hardened"))

    def test_failed_pki_does_not_affect_later_connections(self, tls_server):
        with pytest.raises(PostgresError):
            Conn(tls_server.opts("pki"))
        assert sync_ssl(tls_server.opts("insecure")) is True
        with pytest.raises(PostgresError):
            Conn(tls_server.opts("pki"))

    def test_wrong_password_over_tls_raises(self, tls_server):
        url = with_netloc(tls_server.url(), password="wrong")
        for mode in ["insecure", "channel-binding"]:
            with pytest.raises(PostgresError):
                Conn(Opts(url).tls_mode(mode))


class TestTlsServerAsync:
    async def test_insecure_uses_tls(self, tls_server):
        assert await async_ssl(tls_server.opts("insecure")) is True

    async def test_channel_binding_uses_tls(self, tls_server):
        assert await async_ssl(tls_server.opts("channel-binding")) is True

    async def test_pki_untrusted_raises(self, tls_server):
        with pytest.raises(PostgresError):
            await AsyncConn.new(tls_server.opts("pki"))

    async def test_hardened_untrusted_raises(self, tls_server):
        with pytest.raises(PostgresError):
            await AsyncConn.new(tls_server.opts("hardened"))

    async def test_tls_mode_url_param(self, tls_server):
        assert await async_ssl(tls_server.url(tls_mode="insecure")) is True
        assert await async_ssl(tls_server.url(tls_mode="channel-binding")) is True
        with pytest.raises(PostgresError):
            await AsyncConn.new(tls_server.url(tls_mode="pki"))

    async def test_wrong_password_over_tls_raises(self, tls_server):
        url = with_netloc(tls_server.url(), password="wrong")
        for mode in ["insecure", "channel-binding"]:
            with pytest.raises(PostgresError):
                await AsyncConn.new(Opts(url).tls_mode(mode))


TRUSTED_SCRIPT = """
import asyncio, json, sys
from pyro_postgres import Opts
from pyro_postgres.sync import Conn
from pyro_postgres.async_ import Conn as AsyncConn

QUERY = "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"
url, host_ip_url, pki_url, hardened_url = sys.argv[1:5]

def sync_ssl(target):
    conn = Conn(target)
    first = conn.query_first(QUERY)[0]
    assert conn.query_first("SELECT 1 + 1")[0] == 2
    conn.close()
    return first

async def async_ssl(target):
    conn = await AsyncConn.new(target)
    first = (await conn.query_first(QUERY))[0]
    assert (await conn.query_first("SELECT 1 + 1"))[0] == 2
    await conn.close()
    return first

results = {}
for mode in ["pki", "hardened", "insecure", "channel-binding"]:
    results["sync-" + mode] = sync_ssl(Opts(url).tls_mode(mode))
    results["async-" + mode] = asyncio.run(async_ssl(Opts(url).tls_mode(mode)))
results["url-pki"] = sync_ssl(pki_url)
results["url-hardened"] = asyncio.run(async_ssl(hardened_url))
results["ip-pki"] = sync_ssl(Opts(host_ip_url).tls_mode("pki"))
print(json.dumps(results))
"""


class TestTlsServerTrustedCertificateAuthority:
    def test_pki_and_hardened_succeed_with_ssl_cert_file(self, tls_server):
        env = dict(os.environ)
        env["SSL_CERT_FILE"] = tls_server.certificate_authority
        output = subprocess.run(
            [
                sys.executable,
                "-c",
                TRUSTED_SCRIPT,
                tls_server.url(),
                with_netloc(tls_server.url(), host="127.0.0.1"),
                tls_server.url(tls_mode="pki"),
                tls_server.url(tls_mode="hardened"),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert output.returncode == 0, output.stderr
        results = json.loads(output.stdout.strip().splitlines()[-1])
        assert results == {
            "sync-pki": True,
            "async-pki": True,
            "sync-hardened": True,
            "async-hardened": True,
            "sync-insecure": True,
            "async-insecure": True,
            "sync-channel-binding": True,
            "async-channel-binding": True,
            "url-pki": True,
            "url-hardened": True,
            "ip-pki": True,
        }


class TestPlainServer:
    def test_insecure_falls_back_to_plaintext(self, plain_server):
        assert sync_ssl(plain_server.opts("insecure")) is False
        assert sync_ssl(plain_server.url()) is False

    def test_tls_requiring_modes_raise(self, plain_server):
        for mode in ["pki", "channel-binding", "hardened"]:
            with pytest.raises(PostgresError):
                Conn(plain_server.opts(mode))
