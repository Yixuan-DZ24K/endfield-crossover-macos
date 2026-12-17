# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic tests. Do not read the user's CrossOver app, bottles or registry."""

from hashlib import sha256
from pathlib import Path
import plistlib
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import arm64_41428 as repair
import endfield as ef


def branch_target(data, pc, bits=26, shift=0):
    word, = struct.unpack_from("<I", data, pc)
    signed = (word >> shift) & ((1 << bits) - 1)
    if signed & (1 << (bits - 1)):
        signed -= 1 << bits
    return pc + 4 * signed


class LibraryTests(unittest.TestCase):
    def test_reject_unrecognized_library(self):
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            repair.repaired(b"unrecognized file")

    def test_synthetic_instruction_sites(self):
        data = bytearray([0xcc]) * 0x101de0
        for offset, word in repair._BITMAP:
            struct.pack_into("<I", data, offset, word)
        struct.pack_into("<III", data, 0xce694, 0x94004212, 0xf9428be1, 0xaa0003e3)
        struct.pack_into("<I", data, 0xce734, 0x2a1303e0)
        struct.pack_into("<IIII", data, 0xde230, 0xd344fd29, 0x8b080de8, 0xf940010a, 0xf8297a2a)
        struct.pack_into("<II", data, 0xde6e8, 0x320227e0, 0x1400001a)
        repair._base(data)
        for offset, word in repair._BITMAP:
            result, = struct.unpack_from("<I", data, offset)
            self.assertEqual((result >> 10) & 63, 46)
            self.assertEqual((result ^ word) & ~(63 << 10), 0)
        self.assertEqual(branch_target(data, 0xce698), 0x101dc0)
        self.assertEqual(branch_target(data, 0x101dc0, 19, 5), 0xce734)
        self.assertEqual(branch_target(data, 0x101dc8), 0xce69c)
        bad = data.copy()
        bad[0x101dd0] = 0
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            repair._world_load(bad)
        repair._world_load(data)
        self.assertEqual(branch_target(data, 0xde238), 0x101dd0)
        self.assertEqual(branch_target(data, 0x101dd4, 19, 5), 0xde6e8)
        self.assertEqual(branch_target(data, 0x101ddc), 0xde23c)
        self.assertEqual(struct.unpack_from("<I", data, 0x101dd8)[0], 0xf940010a)


class ReinstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        parent = Path(temp.name).resolve()
        self.b = parent / "Bottle with spaces"
        self.root = self.b / ef.PRIVATE
        self.vendor = parent / "Stock"
        self.dll = self.vendor / repair.LIBRARY
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b"stock")
        wine = self.vendor / "bin/wine"
        wine.parent.mkdir()
        wine.touch(mode=0o755)
        self.b.mkdir()
        (self.b / "cxbottle.conf").write_text(
            '[Bottle]\n"Version" = "27.0.0.41428"\n"WineArch" = "arm64"\n'
            '"BottleID" = "LOCAL-ID"\n"Template" = "win11_64"\n"Preview" = "1"\n'
            '[EnvironmentVariables]\n"CX_GRAPHICS_BACKEND" = "dxmt"\n'
            '"CUSTOM" = "preserve"\n"WINED3DMETAL" = "0"\n[Other]\n"Test" = "1"\n')
        menu = "".join(f'[{n}]\n"Type" = "Windows"\n' for n in ef.LINKS)
        (self.b / "cxmenu.conf").write_text(menu + '[Uninstall]\n"Type" = "Windows"\n')
        for path in ("system.reg", "user.reg", "drive_c/windows/system32/ntdll.dll",
                     "drive_c/users/Public/Desktop/GRYPHLINK.lnk",
                     "drive_c/users/Public/Desktop/Arknights Endfield.lnk",
                     "drive_c/Program Files/GRYPHLINK/Launcher.exe",
                     "drive_c/Program Files/GRYPHLINK/games/Arknights Endfield/Endfield.exe"):
            dest = self.b / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"stock")
        self.original = ef.read_configs(self.b)
        for mock in (patch.object(ef, "STOCK", sha256(b"stock").hexdigest()),
                     patch.object(ef, "FIXED", sha256(b"fixed").hexdigest()),
                     patch.object(ef, "quiet"), patch.object(ef, "refresh", self.export),
                     patch.object(ef.subprocess, "run", side_effect=self.copy_runtime)):
            mock.start()
            self.addCleanup(mock.stop)

    def copy_runtime(self, args, check):
        self.assertEqual(args[0], "/usr/bin/ditto")
        shutil.copytree(*args[1:])

    def export(self, runtime, bottle):
        menu = ef.sections((bottle / "cxmenu.conf").read_text())
        commands = {}
        for key, section in menu.items():
            cmd = ef.value(section, "Command")
            if cmd:
                commands[key] = {"Command": cmd.replace(chr(92) + '"', '"')}
        path = bottle / ef.MENU
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(plistlib.dumps(commands))

    def install(self):
        ef.install(self.b, self.vendor, b"fixed", False)

    def test_install_twice_and_restore(self):
        self.install()
        after = ef.read_configs(self.b)
        self.assertIn(b'"CUSTOM" = "preserve"', after["cxbottle.conf"])
        self.assertNotIn(b'WINED3DMETAL', after["cxbottle.conf"])
        self.assertEqual(after["cxbottle.conf"].count(b'"CX_GRAPHICS_BACKEND"'), 1)
        self.assertIn(b'[Uninstall]\n"Type" = "Windows"', after["cxmenu.conf"])
        self.assertEqual(after["cxmenu.conf"].count(b'"Raw"'), 3)
        self.install()
        self.assertEqual(ef.read_configs(self.b), after)
        self.assertEqual(ef.read_configs(self.root / "backup"), self.original)
        self.assertEqual(self.dll.read_bytes(), b"stock")
        (self.b / "user.reg").write_bytes(b"new game preferences")
        ef.restore(self.b, self.vendor)
        self.assertEqual(ef.read_configs(self.b), self.original)
        self.assertEqual((self.b / "user.reg").read_bytes(), b"new game preferences")
        self.assertFalse(self.root.exists())

    def test_refuse_changed_config_and_wrong_build(self):
        cfg = self.b / "cxbottle.conf"
        cfg.write_bytes(cfg.read_bytes().replace(b"41428", b"41303"))
        with self.assertRaisesRegex(ValueError, "Version"):
            self.install()
        self.assertFalse(self.root.exists())
        cfg.write_bytes(self.original[cfg.name])
        self.install()
        cfg.write_bytes(cfg.read_bytes() + b"; changed\n")
        with self.assertRaisesRegex(ValueError, "newer settings"):
            ef.restore(self.b, self.vendor)
        self.assertTrue(cfg.read_bytes().endswith(b"; changed\n"))

    def test_reject_changed_backup_and_linked_input(self):
        cfg = self.b / "cxbottle.conf"
        target = self.b / "elsewhere"
        cfg.rename(target)
        cfg.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "linked"):
            self.install()
        cfg.unlink()
        target.rename(cfg)
        self.install()
        current = ef.read_configs(self.b)
        (self.root / "backup/cxmenu.conf").write_text("damaged backup")
        with self.assertRaisesRegex(ValueError, "backup changed"):
            ef.restore(self.b, self.vendor)
        self.assertEqual(ef.read_configs(self.b), current)

    def test_menu_failure_restores_originals(self):
        with patch.object(ef, "refresh", side_effect=[OSError("export error"), None]):
            with self.assertRaisesRegex(OSError, "export error"):
                self.install()
        self.assertEqual(ef.read_configs(self.b), self.original)
        self.assertFalse(self.root.exists())

    def test_refuse_custom_runtime_and_malformed_bottle(self):
        (self.b / "system.reg").unlink()
        with self.assertRaisesRegex(ValueError, "system.reg"):
            self.install()
        (self.b / "system.reg").touch()
        self.root.mkdir()
        (self.root / "sentinel").touch()
        with self.assertRaises(ValueError):
            self.install()
        self.assertTrue((self.root / "sentinel").exists())
        self.assertEqual(ef.read_configs(self.b), self.original)


if __name__ == "__main__":
    unittest.main()
