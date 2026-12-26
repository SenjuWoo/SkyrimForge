from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from skyrim_forge import native, source_pack
from skyrim_forge.errors import ApprovalError, SafetyError, ValidationError


HOMES = "Use" + "rs"  # built here: no tracked file may hold a personal path


class SourcePackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.project = self.root / "project"
        (self.project / "src").mkdir(parents=True)
        for name, text in {"CMakeLists.txt": "add_commonlibsse_plugin(X USE_ADDRESS_LIBRARY)\nset(FORGE_OUTPUT_ROOT)\nmessage(FATAL_ERROR)\n",
                           "src/plugin.cpp": "SKSEPluginLoad SKSE::Init GetMessagingInterface RegisterListener kDataLoaded\n", "src/PCH.h": "#pragma once\n",
                           "vcpkg.json": '{"name": "my-plugin", "version-string": "1.2.0"}', "LICENSE": "GPL-3.0\n",
                           "vcpkg-configuration.json": '{"default-registry": {"baseline": "' + "ab" * 20 + '"}}',
                           "README.md": f"(alandtse ng {native.COMMONLIB['tag']})\n"}.items():
            (self.project / name).write_text(text, encoding="utf-8")
        for name in ("build/plugin.obj", "out/x.txt", ".git/config", "src/old.pdb"):
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("built", encoding="utf-8")

    def pack(self, name="source.zip", **options):
        return source_pack.build_source_pack(self.project, self.root / name, self.root, approved=True, **options)

    def test_archive_holds_the_source_the_commit_and_the_dll(self):
        dll = self.root / "MyPlugin.dll"
        dll.write_bytes(b"MZ SKSEPlugin_Load")
        with mock.patch.object(source_pack, "audit_binary", return_value={"result": "PASS", "sha256": "cd" * 32, "size": 18}):
            report = self.pack(binary=dll)
            again = self.pack("again.zip", binary=dll)
        self.assertEqual((report["result"], report["warnings"], report["sha256"]), ("PASS", [], again["sha256"]))
        with zipfile.ZipFile(report["output"]) as archive:
            manifest = json.loads(archive.read("SOURCE-MANIFEST.json"))
            steps = archive.read("BUILD.md").decode("utf-8")
            sources = sorted(name for name in archive.namelist() if name.startswith("source/"))
        self.assertEqual(sources, sorted("source/" + name for name in ("CMakeLists.txt", "LICENSE", "README.md", "src/PCH.h", "src/plugin.cpp",
                                                                       "vcpkg-configuration.json", "vcpkg.json")))
        self.assertEqual((manifest["project"], manifest["version"], manifest["commonlib"]["commit"]), ("my-plugin", "1.2.0", native.COMMONLIB["commit"]))
        for text in (native.COMMONLIB["commit"], "cd" * 32, "ab" * 20, "-DCOMMONLIBSSE_NG_ROOT"):
            self.assertIn(text, steps)

    def test_an_older_scaffold_needs_the_commit_it_was_built_with(self):
        (self.project / "README.md").write_text("(alandtse ng v1.0.0)\n", encoding="utf-8")
        with self.assertRaisesRegex(ValidationError, "--commonlib-commit"):
            self.pack()
        report = self.pack(commonlib_commit="0" * 40)
        self.assertEqual(report["commonlib_commit"], "0" * 40)
        (self.project / "README.md").unlink()
        self.assertTrue(any("does not say" in item for item in self.pack("two.zip")["warnings"]))

    def test_folders_named_like_build_output_and_placeholders(self):
        placeholders = "\n".join("C:" + slash + "Users" + slash + name + slash + "x" for slash in ("\\", "\\\\", "/") for name in ("<name>", "YOU", "%USERNAME%"))
        for name, body in {"src/bin/d.cpp": "int d;", "src/obj/e.h": "", "cmake-build-debug/CMakeCache.txt": "x", "cmake-build-debug/a.cpp": "",
                           "dist/f.cpp": "", "src/tokenizer.cpp": "", "src/id_rsa_loader.cpp": "", "src/access_token.h": "", "src/token.cs": "", "data/design-tokens.css": "", "data/secret_room.json": "",
                 "doc/secrets.rst": "C:/Users/YOU. **C:/Users/YOU** [C:/Users/Public]", "src/base.cpp": 'auto root = "C:\\\\Users\\\\";', "docs/paths.md": placeholders, "extern/lib/.git": "gitdir: ../x"}.items():
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
        (self.project / "vcpkg-configuration.json").write_text('{"default-registry": null}', encoding="utf-8")
        report = self.pack()
        with zipfile.ZipFile(report["output"]) as archive:
            names = {name.removeprefix("source/") for name in archive.namelist()}
        self.assertLessEqual({"src/bin/d.cpp", "src/obj/e.h", "src/tokenizer.cpp", "src/id_rsa_loader.cpp", "src/access_token.h", "src/base.cpp", "src/token.cs",
                      "data/design-tokens.css", "data/secret_room.json", "doc/secrets.rst", "docs/paths.md"}, names)
        self.assertEqual(report["left_out"], [".git/", "build/", "cmake-build-debug/", "dist/", "extern/lib/.git", "out/", "src/old.pdb"])
        self.assertTrue(any(item.startswith("dist/ holds source files") for item in report["warnings"]))
        self.assertTrue(any("baseline" in item for item in report["warnings"]))

    def test_refusals(self):
        with self.assertRaises(ApprovalError):
            source_pack.build_source_pack(self.project, self.root / "source.zip", self.root, approved=False)
        with self.assertRaises(SafetyError):
            source_pack.build_source_pack(self.project, self.project / "source.zip", self.root, approved=True)
        with self.assertRaises(ValidationError):
            self.pack(commonlib_commit="v22.4.1")
        text = self.root / "notes.dll"
        text.write_text("not a dll", encoding="utf-8")
        with self.assertRaises(ValidationError):
            self.pack(binary=text)
        for name in ("vcpkg.json", "vcpkg-configuration.json"):
            saved = (self.project / name).read_text(encoding="utf-8")
            for body in ("{", "[]", '{"name": "\\ud800"}', "[" * 100_000):
                (self.project / name).write_text(body, encoding="utf-8")
                with self.subTest(name=name, body=body), self.assertRaisesRegex(ValidationError, name):
                    self.pack()
            (self.project / name).write_text(saved, encoding="utf-8")
        cmake = (self.project / "CMakeLists.txt").read_bytes()
        (self.project / "CMakeLists.txt").write_bytes(cmake + b"\xff\xfe")
        with self.assertRaisesRegex(ValidationError, "not UTF-8"):
            self.pack()
        (self.project / "CMakeLists.txt").write_bytes(cmake)
        wide = self.project / "wide.rc"
        wide.write_bytes(f"C:/{HOMES}/somebody/x".encode("utf-16"))
        with self.assertRaises(SafetyError):
            self.pack()
        wide.unlink()
        for name in ("id_ecdsa", ".npmrc", ".netrc", "token.txt", "client_secret.json", "signing.snk", "prod.env", "api_key.txt", "github_token.txt", "nexus_api_key.txt",
                     "api_key", "token", "service-account.json", "my-secrets.yaml", "id_ed25519_github",
                     "id_rsa-work", "id_rsa.backup", "id_rsa.pub", "Nexus API key.txt", "github token.txt", "nexusapikey.txt", "secrets.prod.json", "token2.txt"):
            path = self.project / name
            path.write_text("x", encoding="utf-8")
            with self.subTest(name=name), self.assertRaises(SafetyError):
                self.pack()
            path.unlink()
        users = f"{HOMES}/somebody"
        for name, body in {"i.txt": f"-I/c/{users}", "l.txt": f"-L/mnt/c/{users}", "f.txt": f"file:///c/{users}", "cyg.txt": f"/cygdrive/c/{users}",
                           "you.txt": f"C:/{HOMES}/You.Smith/x", "pub.txt": f"C:/{HOMES}/Public-x/y",
                           "unix.txt": f"/mnt/c/{users}/x", "msys.txt": f"cd /c/{users}", ".env": "TOKEN=x", "src/paths.h": f'auto p = "C:\\\\{HOMES}\\\\somebody\\\\x";', "notes.txt": f"C:/{users}/x"}.items():
            path = self.project / name
            path.write_text(body, encoding="utf-8")
            with self.subTest(name=name), self.assertRaises(SafetyError):
                self.pack()
            path.unlink()
        self.pack()
        with self.assertRaises(SafetyError):
            self.pack()


if __name__ == "__main__":
    unittest.main()
