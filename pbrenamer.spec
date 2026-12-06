# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for PBRenamer.

The output name embeds the version and the target platform so that builds
for different systems can coexist in the same directory:

  Linux   → dist/pbrenamer-<version>-linux-x86_64
  Windows → dist/pbrenamer-<version>-windows-x86_64.exe
  macOS   → dist/pbrenamer-<version>-macos-arm64.app

Build with:  make dist
"""

import platform
import sys
import tomllib
from pathlib import Path

# ---------------------------------------------------------------------------
# Version — from PBRENAMER_VERSION env var (set by `make dist` via
# tools/git_version.sh), falling back to pyproject.toml for direct
# `pyinstaller pbrenamer.spec` invocations.
# ---------------------------------------------------------------------------

import os

_version = os.environ.get("PBRENAMER_VERSION")
if not _version:
    with open("pyproject.toml", "rb") as _f:
        _version = tomllib.load(_f)["project"]["version"]

# ---------------------------------------------------------------------------
# Platform tag  (OS-arch, e.g. linux-x86_64, windows-x86_64, macos-arm64)
# ---------------------------------------------------------------------------

_machine = platform.machine().lower()
_arch = {
    "x86_64": "x86_64",
    "amd64":  "x86_64",   # Windows reports AMD64
    "arm64":  "arm64",    # macOS Apple Silicon
    "aarch64":"arm64",    # Linux ARM 64-bit
}.get(_machine, _machine)

if sys.platform == "linux":
    _os = "linux"
elif sys.platform == "win32":
    _os = "windows"
elif sys.platform == "darwin":
    _os = "macos"
else:
    _os = sys.platform

_artifact_name = f"pbrenamer-{_version}-{_os}-{_arch}"

# ---------------------------------------------------------------------------
# Data files to bundle
# ---------------------------------------------------------------------------

# Compiled gettext catalogues (.mo).  Source layout:
#   src/pbrenamer/locale/<lang>/LC_MESSAGES/pbrenamer.mo
# Destination inside the frozen app (mirrors the installed package layout):
#   pbrenamer/locale/<lang>/LC_MESSAGES/pbrenamer.mo
_locale_root = Path("src/pbrenamer/locale")
_datas = [
    (str(mo), f"pbrenamer/locale/{mo.parts[-3]}/LC_MESSAGES")
    for mo in sorted(_locale_root.glob("*/LC_MESSAGES/pbrenamer.mo"))
]

# Bundled resources (icons, …).
_datas += [("src/pbrenamer/resources", "pbrenamer/resources")]

# ---------------------------------------------------------------------------
# Image tools (optional [images] extra): jpegtran and pyexiv2's native libs
# ---------------------------------------------------------------------------

import importlib.util as _importlib_util
import shutil as _shutil

# jpegtran (libjpeg-turbo, pulled in by Pillow) does the lossless JPEG
# rotations; image_ops looks for it next to the executable first.
_jpegtran = _shutil.which("jpegtran")
_binaries = [(_jpegtran, ".")] if _jpegtran else []

# pyexiv2 loads its native libs via ctypes.CDLL() with a dynamically built
# path, so PyInstaller's import analysis never finds them.  find_spec()
# locates the package without importing it (importing pyexiv2.lib would
# load the libraries on the build machine).
_pyexiv2_spec = _importlib_util.find_spec("pyexiv2")
if _pyexiv2_spec is not None:
    _pyexiv2_lib_dir = Path(_pyexiv2_spec.origin).parent / "lib"
    _binaries += [
        (str(f), "pyexiv2/lib")
        for f in sorted(_pyexiv2_lib_dir.iterdir())
        if f.suffix in (".so", ".dylib", ".dll", ".pyd")
    ]

# Native per-platform icon (synced from PBIcons via tools/update_icons.py).
_icons = {
    "win32": "src/pbrenamer/resources/pbrenamer.ico",
    "darwin": "src/pbrenamer/resources/pbrenamer.icns",
}
icon = _icons.get(sys.platform)

# Conda fonts: bundled to guarantee identical rendering across machines.
# On Linux, fontconfig resolves fonts via absolute paths written into fonts.conf
# at build time; those paths do not exist on the target machine.
# The runtime hook hooks/pyi_rth_fonts.py generates a portable fonts.conf at startup.
_conda_fonts = Path(sys.prefix) / "fonts"
if _conda_fonts.is_dir():
    _datas += [(str(_conda_fonts), "fonts")]

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

a = Analysis(
    ["src/pbrenamer/__main__.py"],
    # Needed so that `import pbrenamer` resolves against the src tree even
    # without an editable install in the build environment.
    pathex=["src"],
    binaries=_binaries,
    datas=_datas,
    # The platform sub-package is discovered dynamically; list it explicitly
    # so PyInstaller does not miss any module.
    hiddenimports=[
        "pbrenamer.platform",
        "pbrenamer.platform.dirs",
        "pbrenamer.platform.fs",
        "pbrenamer.platform.locale",
        "pbrenamer.platform.open_with",
        "pbrenamer.platform._open_linux",
        "pbrenamer.platform._open_macos",
        "pbrenamer.platform._open_windows",
        # email.utils is used by about_dialog.py — do not add to excludes
        "email.utils",
        # urllib.request (used by --auto-update) imports ssl lazily inside a
        # try/except, so PyInstaller's static analysis misses it and the
        # frozen build fails HTTPS requests with "unknown url type: https"
        "ssl",
        # CA bundle for HTTPS: see platform/auto_update.py:_ssl_context()
        "certifi",
        # Optional dependency (shell completion), imported lazily
        "shtab",
    ],
    hookspath=[],
    runtime_hooks=["hooks/pyi_rth_env.py", "hooks/pyi_rth_fonts.py"],
    # Exclude heavy stdlib modules that PBRenamer never uses.
    # http is not excluded: urllib.request (used by --auto-update) imports
    # http.client at module load time.
    # xml is not excluded: pymediainfo imports xml.etree.ElementTree at
    # module load time ({vi:…} fields), and Pillow's getxmp() needs it.
    excludes=["tkinter", "unittest", "numpy", "matplotlib"],
    noarchive=False,
)

# ---------------------------------------------------------------------------
# OpenSSL binary resolution (Linux)
# ---------------------------------------------------------------------------

# PyInstaller's binary dependency scan can resolve libssl.so.3 / libcrypto.so.3
# to the system copy (found via the default ld.so.cache search path) instead
# of the conda env's own copy that _ssl/_hashlib were actually linked
# against, silently swapping in an older OpenSSL missing symbols the bundled
# extensions need — this breaks --auto-update's HTTPS request at runtime with
# "unknown url type: https". Force the env's own copies back in.
if sys.platform == "linux":
    _conda_lib = Path(sys.prefix) / "lib"
    for _lib_name in ("libssl.so.3", "libcrypto.so.3"):
        _lib_path = _conda_lib / _lib_name
        if _lib_path.is_file():
            a.binaries = [
                entry for entry in a.binaries if entry[0] != _lib_name
            ] + [(_lib_name, str(_lib_path), "BINARY")]

pyz = PYZ(a.pure)

# ---------------------------------------------------------------------------
# Platform-specific packaging
# ---------------------------------------------------------------------------

if sys.platform == "darwin":
    # macOS: directory-based .app bundle (Apple convention).
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=_artifact_name,
        console=False,
        icon=icon,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        name=_artifact_name,
    )
    BUNDLE(
        coll,
        name=f"{_artifact_name}.app",
        icon=icon,
        bundle_identifier="net.cardolan.pbrenamer",
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": _version,
            "CFBundleName": "PBRenamer",
            # Offer PBRenamer in the Finder's "Open With" menu, and accept a
            # drop on its Dock icon, for any folder or file. "Alternate" rank:
            # never made the default application of a type. The paths arrive
            # as QFileOpenEvent (platform/file_open.py), not on argv.
            "CFBundleDocumentTypes": [
                {
                    "CFBundleTypeName": "Folder",
                    "CFBundleTypeRole": "Viewer",
                    "LSHandlerRank": "Alternate",
                    "LSItemContentTypes": ["public.folder"],
                },
                {
                    "CFBundleTypeName": "File",
                    "CFBundleTypeRole": "Viewer",
                    "LSHandlerRank": "Alternate",
                    "LSItemContentTypes": ["public.item"],
                },
            ],
        },
    )

else:
    # Linux / Windows: single self-contained file.
    EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        name=_artifact_name,
        # No console window on Windows; harmless on Linux.
        console=False,
        icon=icon,
    )
