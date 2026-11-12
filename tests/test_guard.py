import socket
import subprocess
import sys
import urllib.request

from tests.base import Blocked, GuardedTestCase


class GuardFires(GuardedTestCase):
    def test_socket_connect_is_blocked(self):
        s = socket.socket()
        try:
            with self.assertRaises(Blocked):
                s.connect(("127.0.0.1", 9))
        finally:
            s.close()

    def test_name_lookup_is_blocked(self):
        with self.assertRaises(Blocked):
            socket.getaddrinfo("example.com", 443)

    def test_url_open_is_blocked(self):
        with self.assertRaises(Exception) as cm:
            urllib.request.urlopen("https://example.com/", timeout=5)
        self.assertIn("blocked", str(cm.exception))

    def test_process_start_is_blocked(self):
        with self.assertRaises(Blocked):
            subprocess.run([sys.executable, "-c", "print(1)"])
