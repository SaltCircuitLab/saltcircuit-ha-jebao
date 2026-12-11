#!/usr/bin/env python3
"""Nur lesender Test: GizWits-LAN-Login, danach Statuspakete einer Jebao-Pumpe.

Gibt nur Pakete aus, die sich gegenüber dem letzten gleichen Typ geändert haben.
Die Länge im Kopf ist ein Varint (mehrere Bytes möglich).
"""
import socket
import sys
import time

H = sys.argv[1] if len(sys.argv) > 1 else "192.168.10.170"
P = 12416
DAUER = 90


def pkt(t, d=b""):
    b = b"\x00\x00" + bytes([t]) + d
    return b"\x00\x00\x00\x03" + bytes([len(b)]) + b


def rx(s, buf):
    while True:
        if len(buf) >= 5:
            i, n, sh = 4, 0, 0
            while i < len(buf):
                c = buf[i]
                n |= (c & 127) << sh
                i += 1
                sh += 7
                if not c & 128:
                    break
            if not buf[i - 1] & 128 and len(buf) >= i + n:
                return buf[i:i + n], buf[i + n:]
        buf += s.recv(2048)


s = socket.create_connection((H, P), 5)
s.settimeout(1)
buf = b""
s.sendall(pkt(6))
b, buf = rx(s, buf)
s.sendall(pkt(8, b"\x00\x0a" + b[-10:]))
b, buf = rx(s, buf)
print("login", b.hex(" "))
s.sendall(pkt(0x90, b"\x02"))
last, end, lp = {}, time.time() + DAUER, 0
while time.time() < end:
    if time.time() - lp > 4:
        s.sendall(pkt(0x15))
        lp = time.time()
    try:
        b, buf = rx(s, buf)
    except socket.timeout:
        continue
    t, d = b[2], b[3:]
    if last.get(t) != d:
        x = d.rstrip(b"\xee")
        print(time.strftime("%H:%M:%S"), hex(t), len(d), "Bytes, 0xee-Fuellung:", len(d) - len(x))
        print(x.hex(" "))
        last[t] = d
