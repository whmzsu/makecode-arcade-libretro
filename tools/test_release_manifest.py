#!/usr/bin/env python3
"""release_manifest 的离线回归：不需要真实二进制或 binutils。"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_manifest as rm


class ReleaseManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.release = self.root / "release"
        self.platform = self.root / "platform"
        self.release.mkdir()
        self.platform.mkdir()
        self.core_cpp = self.root / "libretro_core.cpp"
        self.core_cpp.write_text('const char *kCoreVersion = "0.3.11";', encoding="utf8")
        self.info = ('display_version = "0.3.11"\n'
                     'supported_extensions = "pxt64"\n')
        self.make_assets()

    def tearDown(self):
        self.tmp.cleanup()

    def write_zip(self, path, files):
        with zipfile.ZipFile(path, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)

    def make_assets(self):
        for plat, core in rm.MAIN.items():
            self.write_zip(self.release / f"makecode_arcade_{plat}.zip",
                           {core: b"core", rm.INFO: self.info})
        for name, (suffix, _) in rm.PLATFORM.items():
            self.write_zip(self.platform / name,
                           {"core" + suffix: b"platform-core", rm.INFO: self.info})

    def manifest(self):
        return rm.build_manifest(self.release, self.platform, rm.version_of(self.core_cpp))

    def test_exact_manifest_and_hashes(self):
        m = self.manifest()
        self.assertEqual(m["counts"], {"main": 14, "platform": 3})
        self.assertEqual(len(m["assets"]), 17)
        self.assertEqual(len({a["path"] for a in m["assets"]}), 17)
        for a in m["assets"]:
            self.assertRegex(a["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(a["size"], 0)

    def test_missing_asset_fails(self):
        (self.release / "makecode_arcade_linux-x86.zip").unlink()
        with self.assertRaisesRegex(ValueError, "缺少"):
            self.manifest()

    def test_extra_asset_fails(self):
        (self.release / "unexpected.zip").write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "多余"):
            self.manifest()

    def test_debuginfo_in_release_fails(self):
        # 2026-12-19 起符号包不进 Release；若误放进 release 目录须被挡下。
        self.write_zip(self.release / "makecode_arcade_linux-x64-debuginfo.zip",
                       {rm.MAIN["linux-x64"]: b"core", "BUILD.txt": "build"})
        with self.assertRaisesRegex(ValueError, "多余"):
            self.manifest()

    def test_wrong_info_version_fails(self):
        p = self.release / "makecode_arcade_linux-x64.zip"
        self.write_zip(p, {rm.MAIN["linux-x64"]: b"core",
                           rm.INFO: self.info.replace("0.3.11", "0.3.10")})
        with self.assertRaisesRegex(ValueError, "版本"):
            self.manifest()

    def test_manifest_detects_tampering(self):
        m = self.manifest()
        m["assets"][0]["sha256"] = "0" * 64
        p = self.root / "MANIFEST.json"
        p.write_text(json.dumps(m), encoding="utf8")
        proc = subprocess.run(
            [sys.executable, str(Path(rm.__file__)), str(self.release),
             str(self.platform), str(self.core_cpp), "--manifest", str(p)],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("不一致", proc.stderr)


if __name__ == "__main__":
    unittest.main()
