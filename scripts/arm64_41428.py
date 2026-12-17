# SPDX-License-Identifier: GPL-3.0-or-later
# CrossOver Preview 27.0.0.41428 only. See THIRD_PARTY_NOTICES.md.
"""Reproduce the tested ARM64EC Wine library in memory. No filesystem access."""

from hashlib import sha256
import struct

BUILD = "27.0.0.41428"
LIBRARY = "lib/wine/aarch64-windows/ntdll.dll"
STOCK = "391bf63aeda97627849edc9df06e53cd569180370d45985f66ceb57668e5f44d"
BASE = "135b88020ed9e2d71a5a20827ebd21ec3dd49f5320b50ef1d17c4606d45e126f"
FIXED = "3fce802cc5d294c6e76cb5c96d768feb8392f12edee73fddc9c00b7fe405beb2"

# Adapted from stoicswe's FineWine ArmNtdllFix. The offsets are specific
# to this build. Preserve the 47 user address bits in EcCodeBitMap lookups.
_BITMAP = (
    (0xC85B4, 0xD352FD71), (0xCD074, 0xD352FE69), (0xCD5E4, 0xD352FC09),
    (0xCD66C, 0xD352FD0A), (0xCD7F8, 0xD352FD0A), (0xCDA54, 0xD352FD0A),
    (0xCDDDC, 0xD352FC29), (0xCE3FC, 0xD352FD0A), (0xCE664, 0xD352FEC9),
)


def _expect(data, offset, *words):
    if struct.unpack_from(f"<{len(words)}I", data, offset) != words:
        raise ValueError(f"Unexpected Wine instructions at {offset:#x}")


def _base(data):
    for offset, word in _BITMAP:
        _expect(data, offset, word)
        struct.pack_into("<I", data, offset, (word & ~(63 << 10)) | (46 << 10))

    # RtlWalkFrameChain: stop when RtlLookupFunctionEntry returns NULL.
    # Otherwise perform the original load and continue at the next instruction.
    _expect(data, 0xCE694, 0x94004212, 0xF9428BE1, 0xAA0003E3)
    _expect(data, 0xCE734, 0x2A1303E0)
    _expect(data, 0x101DC0, *([0xCCCCCCCC] * 3))
    struct.pack_into("<I", data, 0xCE698, 0x1400CDCA)
    struct.pack_into("<III", data, 0x101DC0, 0xB4E64BA0, 0xF9428BE1, 0x17FF3235)


def _world_load(data):
    # The fault was in RtlVirtualUnwind2's UWOP_SAVE_NONVOL read.
    # If the save slot is outside the 47-bit user range, take Wine's
    # STATUS_BAD_FUNCTION_TABLE return. This is not a page accessibility test.
    _expect(data, 0xDE230, 0xD344FD29, 0x8B080DE8, 0xF940010A, 0xF8297A2A)
    _expect(data, 0xDE6E8, 0x320227E0, 0x1400001A)
    _expect(data, 0x101DD0, *([0xCCCCCCCC] * 4))
    struct.pack_into("<I", data, 0xDE238, 0x14008EE6)
    struct.pack_into("<IIII", data, 0x101DD0,
                     0xD36FFD0A,  # lsr x10, x8, #47
                     0xB5EE48AA,  # cbnz x10, error return
                     0xF940010A,  # ldr x10, [x8] (original)
                     0x17FF7118)  # return to the original store


def repaired(stock):
    """Accept only the original file. Validate both stages before returning."""
    if sha256(stock).hexdigest() != STOCK:
        raise ValueError(f"Unsupported ARM64EC ntdll.dll. Expected Preview {BUILD} ({STOCK}).")
    data = bytearray(stock)
    _base(data)
    if sha256(data).hexdigest() != BASE:
        raise ValueError("Wine stack-walk repair did not match the reference hash")
    _world_load(data)
    if sha256(data).hexdigest() != FIXED:
        raise ValueError("World-loading repair did not match the reference hash")
    return bytes(data)
