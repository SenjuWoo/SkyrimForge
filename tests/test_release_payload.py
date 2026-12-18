"""Prove runtime-only mod ZIPs, stable input bytes and safe output boundaries with real files."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from skyrim_forge.errors import SafetyError, ValidationError
from skyrim_forge.release import build_release, validate_release_tree

class RuntimePayloadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.workspace=Path(self.temp.name);self.root=self.workspace/'payload';self.root.mkdir()
        (self.root/'MyMod_english.txt').write_text('runtime translation')
        (self.root/'LICENSE.MyMod.txt').write_text('required licence')
    def test_runtime_text_and_licence_survive_without_developer_metadata(self):
        output=self.workspace/'product.zip'
        report=build_release(self.root,output,self.workspace,approved=True)
        self.assertEqual(report['result'],'PASS')
        with zipfile.ZipFile(output) as z:
            self.assertEqual(set(z.namelist()),{'MyMod_english.txt','LICENSE.MyMod.txt'})
            self.assertEqual(z.read('MyMod_english.txt'),b'runtime translation')
    def test_source_notes_and_changelogs_are_refused_including_nested_case_variants(self):
        for name in ('CHANGELOG.txt','Changelog.md','STATE.md','WORKSPACE_OWNERSHIP.md','README.txt','RIGHTS-MANIFEST.json'):
            with self.subTest(name=name):
                path=self.root/name;path.write_text('source metadata')
                self.assertEqual(validate_release_tree(self.root)['result'],'FAIL')
                path.unlink()
        folder=self.root/'TeStS';folder.mkdir();(folder/'private.txt').write_text('not read')
        self.assertEqual(validate_release_tree(self.root)['result'],'FAIL')
    def test_empty_payload_and_output_inside_payload_fail_before_creating_output(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(validate_release_tree(Path(td))['result'],'FAIL')
        output=self.root/'mod.zip'
        with self.assertRaisesRegex(SafetyError,'outside'):
            build_release(self.root,output,self.workspace,approved=True)
        self.assertFalse(output.exists())
        self.assertFalse(list(self.root.glob('*.tmp')))
    def test_pex_header_identity_fails_release_validation_until_scrubbed(self):
        import struct
        def wstr(text):
            raw = text.encode("cp1252")
            return struct.pack(">H", len(raw)) + raw
        scripts = self.root / "Scripts"; scripts.mkdir()
        pex = scripts / "Mod.pex"
        pex.write_bytes(struct.pack(">I", 0xFA57C0DE) + bytes([3, 0]) + struct.pack(">H", 1)
                        + struct.pack(">Q", 99) + wstr("C:\\build\\Mod.psc") + wstr("alice") + wstr("PC-1")
                        + struct.pack(">H", 0) + bytes([0]) + struct.pack(">H", 0) + struct.pack(">H", 0))
        report = validate_release_tree(self.root)
        self.assertEqual(report["result"], "FAIL")
        self.assertTrue(any("PEX header carries compiler identity" in item for item in report["errors"]), report["errors"])
        from skyrim_forge.pex import normalize_header
        normalized, _ = normalize_header(pex.read_bytes())
        pex.write_bytes(normalized)
        self.assertEqual(validate_release_tree(self.root)["result"], "PASS")

    def test_binary_with_user_profile_build_paths_fails_and_other_build_paths_warn(self):
        # An SKSE DLL built from a source CommonLib keeps __FILE__/source_location strings.
        plugins = self.root / "SKSE" / "Plugins"; plugins.mkdir(parents=True)
        dll = plugins / "Mod.dll"
        profile = b"C:\\Users\\" + b"builder\\source\\Mod\\src\\main.cpp"
        wide = ("C:\\Users\\" + "builder\\x.h").encode("utf-16-le")
        dll.write_bytes(b"MZ\x90\x00" + b"\x00" * 60 + profile + b"\x00" + wide + b"\x00\x00")
        report = validate_release_tree(self.root)
        self.assertEqual(report["result"], "FAIL")
        self.assertTrue(any("private Windows user path in release binary: SKSE/Plugins/Mod.dll (2 occurrence" in item
                            for item in report["errors"]), report["errors"])
        self.assertTrue(any("/d1trimfile" in item for item in report["errors"]))
        dll.write_bytes(b"MZ\x90\x00" + b"\x00" * 60 + b"C:\\" + b"Build\\CommonLibSSE-NG\\include\\REL\\Relocation.h\x00")
        report = validate_release_tree(self.root)
        self.assertEqual(report["result"], "PASS", report["errors"])
        self.assertTrue(any("absolute build path in release binary: SKSE/Plugins/Mod.dll (1 source path" in item
                            for item in report["warnings"]), report["warnings"])
        dll.write_bytes(b"MZ\x90\x00" + b"\x00" * 60 + b"main.cpp\x00Relocation.h\x00")
        report = validate_release_tree(self.root)
        self.assertEqual((report["result"], report["warnings"]), ("PASS", []))

    def test_changed_validated_input_never_becomes_a_release_or_leaves_temp(self):
        original=validate_release_tree
        def change(root):
            report=original(root)
            (root/'MyMod_english.txt').write_text('changed after validation')
            return report
        output=self.workspace/'mod.zip'
        with patch('skyrim_forge.release.validate_release_tree',side_effect=change):
            with self.assertRaisesRegex(ValidationError,'changed after validation'):
                build_release(self.root,output,self.workspace,approved=True)
        self.assertFalse(output.exists())
        self.assertFalse(list(self.workspace.glob('*.forge.tmp')))
    def test_concurrent_output_is_preserved(self):
        import skyrim_forge.release as release
        original=release.validate_release_tree
        output=self.workspace/'mod.zip'
        def create(root):
            report=original(root);output.write_bytes(b'other owner');return report
        with patch('skyrim_forge.release.validate_release_tree',side_effect=create):
            with self.assertRaises(SafetyError):
                build_release(self.root,output,self.workspace,approved=True)
        self.assertEqual(output.read_bytes(),b'other owner')

if __name__=='__main__':unittest.main()
