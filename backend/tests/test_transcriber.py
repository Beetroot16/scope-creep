"""The live speech-to-text socket, against a local TLS server that can go silent in the middle of a TLS record.

The two hangs only happen on Linux: elsewhere, closing a socket wakes the thread that is reading from it."""
import json
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from websockets.sync.server import serve

import turns


class Peer:
    """Passes TLS through to a local websocket server. stall() then sends the client part of a record, and nothing more."""

    def __init__(self, port):
        self.port, self.client = port, None
        self.stalled = threading.Event()
        self.listener = socket.create_server(("127.0.0.1", 0))
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            server = socket.create_connection(("127.0.0.1", self.port))
            self.client = client
            threading.Thread(target=self._copy, args=(client, server, False), daemon=True).start()
            threading.Thread(target=self._copy, args=(server, client, True), daemon=True).start()

    def _copy(self, source, target, down):
        try:
            while data := source.recv(65536):
                if not (down and self.stalled.is_set()):
                    target.sendall(data)
        except OSError:
            pass

    def stall(self):
        self.stalled.set()
        self.client.sendall(b"\x17\x03\x03\x01\x00" + bytes(20))      # a record of 256 bytes, of which 20 arrive
        time.sleep(.2)


class Socket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        key, cert = Path(folder.name) / "key.pem", Path(folder.name) / "cert.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "2",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"], check=True, capture_output=True)
        cls.inside, cls.trust = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER), ssl.create_default_context(cafile=cert)
        cls.inside.load_cert_chain(cert, key)

    def setUp(self):
        def answer(ws):
            fed = 0
            for message in ws:
                if isinstance(message, bytes):
                    fed += len(message)
                elif json.loads(message)["event"] == "speech_end":
                    ws.send(json.dumps({"event": "transcript.final", "text": "I need two more days", "speech_end_s": fed / turns.BYTES_PER_S}))

        web = serve(answer, "127.0.0.1", 0, ssl=self.inside)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.peer = Peer(web.socket.getsockname()[1])
        self.addCleanup(self.peer.listener.close)
        connect = turns.ws_client.connect
        self.options = {}
        for patcher in (patch.dict("os.environ", SARVAM_API_KEY="test"),
                        patch.object(turns.ws_client, "connect", lambda *a, **k: connect(*a, **k, **self.options, ssl=self.trust))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.ear = turns.LiveTranscriber(lambda pcm: "from the fallback")
        self.ear.url = f"wss://localhost:{self.peer.listener.getsockname()[1]}/"

    def within(self, seconds, job):
        """Run it on another thread, so that a hang fails the test and does not stop it."""
        got = []
        thread = threading.Thread(target=lambda: got.append(job()), daemon=True)
        thread.start()
        thread.join(seconds)
        self.assertFalse(thread.is_alive(), f"still waiting after {seconds} s")
        return got[0]

    def test_an_ordinary_connection_transcribes_every_turn_and_closes(self):
        for _ in range(2):
            self.ear.begin([bytes(960)] * 10)
            self.ear.feed(bytes(960))
            self.assertEqual(self.within(2, self.ear.finish()), "I need two more days")
        self.assertIsNotNone(self.ear.ws)
        self.within(2, self.ear.close)
        self.assertIsNone(self.ear.ws)

    def test_close_returns_when_the_peer_stops_inside_a_record(self):
        self.ear.begin([bytes(960)])
        reader = self.ear.ws.recv_events_thread
        self.peer.stall()
        self.within(2, self.ear.close)
        reader.join(1)
        self.assertFalse(reader.is_alive())      # and its thread is not left behind

    def test_a_connection_the_library_gave_up_on_falls_back_and_closes(self):
        self.options = {"ping_interval": .3, "ping_timeout": .3}
        self.ear.begin([bytes(960)])
        ws = self.ear.ws
        self.peer.stall()
        time.sleep(1.5)      # its keepalive has closed the socket by now, under the blocked reader
        self.assertIsNot(ws.state, turns.State.OPEN)
        self.within(2, lambda: self.ear.feed(bytes(960)))
        self.assertIsNone(self.ear.ws)
        self.assertEqual(self.within(2, self.ear.finish()), "from the fallback")
        ws.recv_events_thread.join(1)
        self.assertFalse(ws.recv_events_thread.is_alive())


if __name__ == "__main__":
    unittest.main()
