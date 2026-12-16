import os
import subprocess
import sys

import pytest

from ..conftest import get_test_db_url

PREAMBLE = """
import asyncio, atexit, os, sys, time
url = sys.argv[1]
"""


def run_script(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", PREAMBLE + script, get_test_db_url()],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def assert_clean_exit(result: subprocess.CompletedProcess[str], stdout: str) -> None:
    assert (result.returncode, result.stdout) == (0, stdout), result.stderr
    assert "Fatal Python error" not in result.stderr
    assert "panicked" not in result.stderr


def test_exit_with_open_connection():
    result = run_script("""
from pyro_postgres.async_ import Conn

async def main():
    global conn
    conn = await Conn.new(url)
    print(await conn.query("SELECT 1"))
    print(await conn.query("SELECT 2"))

asyncio.run(main())
""")
    assert_clean_exit(result, "[(1,)]\n[(2,)]\n")


def test_exit_while_query_is_pending():
    result = run_script("""
from pyro_postgres.async_ import Conn

async def main():
    conn = await Conn.new(url)
    async with conn.pipeline():
        try:
            await asyncio.wait_for(conn.query("SELECT 1"), 0.1)
        except asyncio.TimeoutError:
            print("timeout", flush=True)

asyncio.run(main())
""")
    assert_clean_exit(result, "timeout\n")


def test_exit_while_exec_iter_callback_is_running():
    result = run_script("""
from pyro_postgres.async_ import Conn

class SlowTeardown:
    def __del__(self, sleep=time.sleep):
        sleep(1)

slow_teardown = SlowTeardown()

def callback(portal):
    time.sleep(0.5)
    print("callback finished", flush=True)

async def main():
    global conn
    conn = await Conn.new(url)
    try:
        await asyncio.wait_for(conn.exec_iter("SELECT 1", (), callback), 0.1)
    except asyncio.TimeoutError:
        print("timeout", flush=True)

asyncio.run(main())
""")
    assert_clean_exit(result, "timeout\ncallback finished\n")


def test_exit_while_exec_iter_callback_is_fetching():
    result = run_script("""
from pyro_postgres.async_ import Conn
from pyro_postgres.error import ConnectionClosedError

def callback(portal):
    try:
        while True:
            portal.fetch(1)
    except ConnectionClosedError:
        print("closed", flush=True)

async def main():
    global conn
    conn = await Conn.new(url)
    try:
        await asyncio.wait_for(
            conn.exec_iter("SELECT pg_sleep(0.01) FROM generate_series(1, 100000)", (), callback),
            0.1,
        )
    except asyncio.TimeoutError:
        print("timeout", flush=True)

asyncio.run(main())
""")
    assert_clean_exit(result, "timeout\nclosed\n")


def test_new_future_after_shutdown_raises():
    result = run_script("""
async def connect():
    try:
        await Conn.new(url)
    except RuntimeError as e:
        print(e)

atexit.register(lambda: asyncio.run(connect()))
from pyro_postgres.async_ import Conn
""")
    assert_clean_exit(result, "cannot schedule new futures after shutdown\n")


@pytest.mark.skipif(not hasattr(os, "fork"), reason="requires os.fork")
def test_forked_child_exits():
    result = run_script("""
import pyro_postgres

pid = os.fork()
if pid == 0:
    sys.exit(0)
print(os.waitpid(pid, 0)[1], flush=True)
""")
    assert_clean_exit(result, "0\n")
