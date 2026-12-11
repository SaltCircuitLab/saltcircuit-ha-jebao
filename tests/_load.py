"""Lädt das Paket jebao ohne dessen __init__ (die importiert Home Assistant, das hier nicht installiert ist)."""
import os
import sys
import types

_PATH = os.path.join(os.path.dirname(__file__), "..", "custom_components", "jebao")

if "jebao" not in sys.modules:
    package = types.ModuleType("jebao")
    package.__path__ = [os.path.abspath(_PATH)]
    sys.modules["jebao"] = package
