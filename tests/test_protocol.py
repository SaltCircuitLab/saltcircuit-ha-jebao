import asyncio
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components"))

from jebao import client as cl  # noqa: E402
from jebao import protocol as pr  # noqa: E402

# Gemessene Statusdaten einer MDP-5000: 70 %, Pumpe läuft, kein Futtermodus
HEAD = bytes.fromhex("04 11 46 0a 64 00 14 1a 0c 0b 00 16 01 1c 00 00 00 00 01 64")


def status_payload(flags=0x11, percent=0x46):
    return bytes([0x04, flags, percent]) + HEAD[3:] + b"\xee" * 282 + b"\x00"


class ProtocolTest(unittest.TestCase):
    def test_varint_roundtrip(self):
        for value in (0, 3, 127, 128, 306, 16383):
            data = pr.encode_varint(value)
            self.assertEqual(pr.decode_varint(data, 0), (value, len(data)))

    def test_varint_incomplete(self):
        self.assertIsNone(pr.decode_varint(b"\xb2", 0))

    def test_short_packet_from_device(self):
        frames, rest = pr.split_frames(bytes.fromhex("00 00 00 03 04 00 00 09 00"))
        self.assertEqual(frames, [pr.Frame(0x09, b"\x00")])
        self.assertEqual(rest, b"")

    def test_long_status_packet_has_two_byte_length(self):
        data = pr.build_packet(pr.MSG_STATUS, status_payload())
        self.assertEqual(data[4:6], bytes.fromhex("b2 02"))  # 306 wie bei der echten Pumpe
        frames, rest = pr.split_frames(data)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].msg_type, pr.MSG_STATUS)
        self.assertEqual(rest, b"")

    def test_split_waits_for_more_data(self):
        data = pr.build_packet(pr.MSG_STATUS, status_payload())
        frames, rest = pr.split_frames(data[:100])
        self.assertEqual(frames, [])
        frames, rest = pr.split_frames(rest + data[100:])
        self.assertEqual(len(frames), 1)

    def test_two_packets_in_one_read(self):
        data = pr.build_packet(pr.MSG_PONG) + pr.build_packet(pr.MSG_STATUS, status_payload())
        frames, rest = pr.split_frames(data)
        self.assertEqual([f.msg_type for f in frames], [pr.MSG_PONG, pr.MSG_STATUS])

    def test_garbage_is_rejected(self):
        with self.assertRaises(pr.ProtocolError):
            pr.split_frames(b"\x01\x02\x03\x04\x05\x06")

    def test_status_values(self):
        self.assertEqual(pr.parse_status(status_payload()), pr.PumpState(True, False, 70))
        self.assertEqual(pr.parse_status(status_payload(0x15, 0x3C)), pr.PumpState(True, True, 60))
        self.assertEqual(pr.parse_status(status_payload(0x10)), pr.PumpState(False, False, 70))

    def test_status_invalid(self):
        self.assertIsNone(pr.parse_status(b"\x04\x11"))
        self.assertIsNone(pr.parse_status(status_payload(percent=200)))


class FakePump:
    """Spielt den Ablauf einer echten Pumpe nach: Login, Statusabfrage, Pong, Statuspakete."""

    def __init__(self, updates):
        self.updates = updates
        self.received = []
        self.passcode = b"\x00\x0aABCDEFGHIJ"

    async def handle(self, reader, writer):
        buf = b""
        logged_in = False
        while True:
            data = await reader.read(2048)
            if not data:
                break
            frames, buf = pr.split_frames(buf + data)
            for frame in frames:
                self.received.append(frame.msg_type)
                if frame.msg_type == pr.MSG_PASSCODE_REQUEST:
                    writer.write(pr.build_packet(pr.MSG_PASSCODE_REPLY, self.passcode))
                elif frame.msg_type == pr.MSG_LOGIN:
                    logged_in = frame.payload == self.passcode
                    writer.write(pr.build_packet(pr.MSG_LOGIN_REPLY, b"\x00" if logged_in else b"\x01"))
                elif frame.msg_type == pr.MSG_STATUS_REQUEST and logged_in:
                    for payload in self.updates:
                        writer.write(pr.build_packet(pr.MSG_STATUS, payload))
                elif frame.msg_type == pr.MSG_PING:
                    writer.write(pr.build_packet(pr.MSG_PONG))
            await writer.drain()
        writer.close()


class ClientTest(unittest.TestCase):
    def test_login_and_states(self):
        async def run():
            pump = FakePump([status_payload(), status_payload(0x15, 0x3C)])
            server = await asyncio.start_server(pump.handle, "127.0.0.1", 0)
            port = server.sockets[0].getsockname()[1]
            session = await cl.JebaoSession.connect("127.0.0.1", port)
            await session.login()
            await session.request_status()
            seen = []

            def on_state(state):
                seen.append(state)
                if len(seen) == 2:
                    raise asyncio.CancelledError

            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(session.listen(on_state), 5)
            await session.close()
            server.close()
            await server.wait_closed()
            return seen, pump.received

        seen, received = asyncio.run(run())
        self.assertEqual(seen, [pr.PumpState(True, False, 70), pr.PumpState(True, True, 60)])
        self.assertEqual(received[:3], [pr.MSG_PASSCODE_REQUEST, pr.MSG_LOGIN, pr.MSG_STATUS_REQUEST])
        # Es werden nur lesende Nachrichten gesendet
        self.assertTrue(set(received) <= {0x06, 0x08, 0x90, 0x15})

    def test_login_refused(self):
        async def run():
            pump = FakePump([])
            pump.passcode = b"\x00\x0aABCDEFGHIJ"

            async def handle(reader, writer):
                await reader.read(2048)
                writer.write(pr.build_packet(pr.MSG_PASSCODE_REPLY, pump.passcode))
                await reader.read(2048)
                writer.write(pr.build_packet(pr.MSG_LOGIN_REPLY, b"\x01"))
                await writer.drain()
                writer.close()

            server = await asyncio.start_server(handle, "127.0.0.1", 0)
            port = server.sockets[0].getsockname()[1]
            session = await cl.JebaoSession.connect("127.0.0.1", port)
            try:
                await session.login()
            finally:
                await session.close()
                server.close()

        with self.assertRaises(cl.LoginFailed):
            asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
