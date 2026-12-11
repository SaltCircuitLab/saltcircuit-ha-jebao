import asyncio
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

from jebao import discovery  # noqa: E402
from jebao import protocol as pr  # noqa: E402


def field(data: bytes) -> bytes:
    return len(data).to_bytes(2, "big") + data


def reply(did=b"AbCdEfGhIjKlMnOpQrStUv", mac=bytes.fromhex("A1B2C3D4E5F6")) -> bytes:
    """Aufbau wie bei der echten MDP-5000, aber mit erfundenen Kennungen."""
    payload = (
        field(did) + field(mac) + field(b"01X02Y03") + field(b"0123456789abcdef0123456789abcdef")
        + bytes(7) + b"\x02" + b"euapi.gizwits.com:80" + b"\x00" + b"4.1.4" + b"\x00" + b"03030000"
    )
    return pr.build_packet(pr.MSG_DISCOVERY_REPLY, payload)


class ParseTest(unittest.TestCase):
    def test_request_matches_real_one(self):
        self.assertEqual(pr.build_packet(pr.MSG_DISCOVERY_REQUEST), bytes.fromhex("0000000303000003"))

    def test_reply(self):
        info = pr.parse_discovery(reply())
        self.assertEqual(info, pr.Discovery("AbCdEfGhIjKlMnOpQrStUv", "A1B2C3D4E5F6", "4.1.4"))

    def test_reply_without_version(self):
        data = pr.build_packet(
            pr.MSG_DISCOVERY_REPLY, field(b"x" * 22) + field(bytes(6)) + field(b"a") + field(b"b")
        )
        self.assertEqual(pr.parse_discovery(data).firmware, None)

    def test_broken_replies(self):
        self.assertIsNone(pr.parse_discovery(b""))
        self.assertIsNone(pr.parse_discovery(b"hallo"))
        self.assertIsNone(pr.parse_discovery(pr.build_packet(pr.MSG_DISCOVERY_REPLY, b"\x00\x16abc")))
        wrong_mac = pr.build_packet(pr.MSG_DISCOVERY_REPLY, field(b"x" * 22) + field(b"123") + field(b"a") + field(b"b"))
        self.assertIsNone(pr.parse_discovery(wrong_mac))


class UdpProbeTest(unittest.TestCase):
    def test_probe_answers(self):
        async def run(answer):
            loop = asyncio.get_running_loop()
            requests = []

            class Server(asyncio.DatagramProtocol):
                def connection_made(self, transport):
                    self.transport = transport

                def datagram_received(self, data, addr):
                    requests.append(data)
                    if answer:
                        self.transport.sendto(answer, addr)

            transport, _ = await loop.create_datagram_endpoint(Server, local_addr=("127.0.0.1", 0))
            port = transport.get_extra_info("sockname")[1]
            try:
                return await discovery.udp_probe("127.0.0.1", port=port, timeout=0.3), requests
            finally:
                transport.close()

        info, requests = asyncio.run(run(reply()))
        self.assertEqual(info["mac"], "A1B2C3D4E5F6")
        self.assertEqual(info["did"], "AbCdEfGhIjKlMnOpQrStUv")
        self.assertEqual(requests, [bytes.fromhex("0000000303000003")])
        info, requests = asyncio.run(run(None))
        self.assertIsNone(info)
        self.assertEqual(len(requests), 2)  # zweiter Versuch


if __name__ == "__main__":
    unittest.main()
