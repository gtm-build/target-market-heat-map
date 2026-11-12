"""Shared test setup: paths, and a guard that makes any network call or process start fail while a
test runs. No test reaches a tile server, a publisher or any other address."""
import os
import socket
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(REPO, "tests", "fixtures")
FIXTURE_PRESET = os.path.join(FIXTURES, "fixture-preset.json")
ACCOUNTS = os.path.join(REPO, "examples", "accounts-example.csv")
EXAMPLE = os.path.join(REPO, "examples", "software-it-example.html")


class Blocked(RuntimeError):
    pass


def _blocked(*a, **k):
    raise Blocked("network and process starts are blocked during tests")


class GuardedTestCase(unittest.TestCase):
    def setUp(self):
        self._saved = (socket.socket.connect, socket.getaddrinfo, socket.create_connection, subprocess.Popen.__init__)
        socket.socket.connect = _blocked
        socket.getaddrinfo = _blocked
        socket.create_connection = _blocked
        subprocess.Popen.__init__ = _blocked

    def tearDown(self):
        socket.socket.connect, socket.getaddrinfo, socket.create_connection, subprocess.Popen.__init__ = self._saved
