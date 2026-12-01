import glob
import os

import freetype
import pytest

test_folder = os.path.realpath(os.path.dirname(__file__))


def test_load_ft_face():
    """A smoke test."""
    p = os.path.join(test_folder, "..", "examples", "Vera.ttf")
    assert freetype.Face(p)


def test_load_ft_face_from_memory():
    """Another smoke test."""
    p = os.path.join(test_folder, "..", "examples", "Vera.ttf")
    with open(p, mode="rb") as f:
        assert freetype.Face(f)

    with open(p, mode="rb") as f:
        byte_stream = f.read()
    assert freetype.Face.from_bytes(byte_stream)


def test_bundle_version():
    module_dir = os.path.dirname(freetype.__file__)
    shared_object = glob.glob(os.path.join(module_dir, "libfreetype*"))
    if shared_object:
        import re
        p = os.path.join(test_folder, "..", "setup-build-freetype.py")
        with open(p) as f:
            m = re.findall(r"freetype-(\d+)\.(\d+)\.?(\d+)?\.tar", f.read())
        version = m[0]
        if not version[2]:
            version = (int(version[0]), int(version[1]), 0)
        else:
            version = (int(version[0]), int(version[1]), int(version[2]))
        assert freetype.version() == version
    else:
        pytest.skip("Not using a bundled FreeType library.")


def test_get_ft_face_properties():
    p = os.path.join(test_folder, "..", "examples", "Vera.ttf")
    f = freetype.Face(p)
    assert f.family_name == b"Bitstream Vera Sans"
    assert f.get_format() == b"TrueType"
    assert f.get_glyph_name(20) == b"one"
    assert f.get_fstype() == ("FT_FSTYPE_PREVIEW_AND_PRINT_EMBEDDING", 4)
    assert f.get_first_char() == (32, 3)
    assert f.is_sfnt
    assert f.ascender == 1901
    assert f.descender == -483
    assert f.num_glyphs == 268
    assert f.style_name == b"Roman"


def test_library_name_fallbacks(monkeypatch, tmp_path):
    """Verify platform FreeType shared library name fallbacks."""
    import ctypes
    import ctypes.util
    import platform
    from unittest.mock import MagicMock

    import freetype.raw as ft_raw

    pkg_dir = tmp_path / "pkg"
    pkg_dir.mkdir()
    work_dir = tmp_path / "cwd"
    work_dir.mkdir()

    def load_lib(system_name, available_libs, find_map=None):
        find_map = find_map or {}
        monkeypatch.setattr(freetype, "__file__", str(pkg_dir / "__init__.py"))
        monkeypatch.setattr(platform, "system", lambda: system_name)
        monkeypatch.setattr(
            ctypes.util, "find_library", lambda name: find_map.get(name)
        )
        monkeypatch.chdir(work_dir)

        def fake_cdll(name):
            if name in available_libs:
                return MagicMock()
            raise OSError("cannot load {}".format(name))

        monkeypatch.setattr(ctypes, "CDLL", fake_cdll)
        return ft_raw._load_freetype_library()[0]

    bundled_so = pkg_dir / "libfreetype.so"
    bundled_so.write_bytes(b"")
    assert (
        load_lib(
            "Linux",
            {str(bundled_so), "libfreetype.so.6"},
            find_map={"freetype": "libfreetype.so.6"},
        )
        == str(bundled_so)
    )
    bundled_so.unlink()

    assert (
        load_lib(
            "Windows", {"freetype6.dll"}, find_map={"freetype6": "freetype6.dll"}
        )
        == "freetype6.dll"
    )

    cwd_dll = work_dir / "libfreetype-6.dll"
    cwd_dll.write_bytes(b"")
    assert load_lib("Windows", {str(cwd_dll)}) == str(cwd_dll)

    assert (
        load_lib("Darwin", {"libfreetype.6.dylib", "libfreetype.dylib"})
        == "libfreetype.6.dylib"
    )
    assert load_lib("Darwin", {"libfreetype.dylib"}) == "libfreetype.dylib"

    assert load_lib("Linux", {"libfreetype.so.6"}) == "libfreetype.so.6"

    with pytest.raises(RuntimeError, match="Freetype library not found"):
        load_lib("Linux", set())
