#!/usr/bin/env python3
"""Nur lesend: sendet die GizWits-Suchanfrage per UDP und zeigt alle Antworten.

Aufruf: python3 tools/discover.py [IP-der-Pumpe]
"""
import socket
import sys
import time

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.10.170"
ANFRAGE = bytes.fromhex("0000000303000003")

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
s.bind(("", 0))
s.settimeout(1)
for ziel in (("255.255.255.255", 12414), (HOST, 12414)):
    s.sendto(ANFRAGE, ziel)
    print("gesendet an", ziel)
ende = time.time() + 6
while time.time() < ende:
    try:
        data, von = s.recvfrom(2048)
    except socket.timeout:
        continue
    text = "".join(chr(b) if 32 <= b < 127 else "." for b in data)
    print("Antwort von", von, len(data), "Bytes")
    print("hex:", data.hex(" "))
    print("text:", text)
