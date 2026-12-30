#!/usr/bin/env python3
"""Generate PASETO v4.public PASERK keys for .env."""
from __future__ import annotations
import sys
from pathlib import Path
# allow running without install
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from redline_room.auth.paseto import generate_keypair
pub, sec = generate_keypair()
print(f"PASETO_PUBLIC_KEY={pub}")
print(f"PASETO_SECRET_KEY={sec}")
