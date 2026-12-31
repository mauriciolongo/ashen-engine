"""Build or load the optional serial Windows sculpting DLL.

Build explicitly: python -I -B windows/sculpt_native.py OUTPUT_DIRECTORY
Set ASHEN_SCULPT_DLL to the resulting absolute path before launching Studio.
"""
import ctypes as ct
from functools import cache
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ENV = "ASHEN_SCULPT_DLL"
# The Studio City 2.2 C ABI in mac/metal/Clay.cpp and linux/native/bend.cpp.
VERSION = 1
P, I, U, N, F, D = ct.c_void_p, ct.c_int32, ct.c_uint32, ct.c_int64, ct.c_float, ct.c_double
ABI = {
    "ashen_stitches": (None, (I, P, P, P, P, P, P, P, P)),
    "ashen_pose_normals": (None, (I, P, I, P, P)),
    "ashen_clay": (None, (P, I, P, I, I, P, P, P, P)),
    "ashen_clay_take": (None, (P, P, P, P)),
    "ashen_clay_field": (None, (P, I, P, I, I, P, N, F, P)),
    "ashen_clay_wear": (None, (P, N, P, P, P, N, P, P, P, P, F, F, F, F, I)),
    "ashen_clay_spread": (None, (P, P, P, I)),
    "ashen_limb_near": (None, (P, I, F, P, N, P, P, P)),
    "ashen_path_near": (None, (P, I, P, N, I, P, P)),
    "ashen_clay_seen": (None, (P, P, P, D, P, P, N, P, I, P, I, P)),
    "ashen_kept": (N, ()),
    "ashen_near": (I, (P, N, P, P, P, P, P, N, P, N, D, P, N)),
    "ashen_bend": (None, (P, P, P, P, N, P, N, P, N, P, P, P, P)),
    "ashen_print": (ct.c_uint64, (P, N)),
    "ashen_sideless": (ct.c_uint64, (P, N)),
    "ashen_share": (None, (P, N, P, N, I, U, P, P, P, P)),
    "ashen_spread": (None, (P, P, P, P, P, P, N, P, P, P, N, P, P, I, P)),
}


def _windows():
    if sys.platform != "win32" or sys.maxsize <= 2**32 or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Studio sculpting needs Windows x64 Python")


@cache
def library():
    """Load a deliberately selected DLL; never compile or search PATH."""
    _windows()
    path = Path(os.environ.get(ENV, ""))
    if not path.is_absolute() or path.suffix.lower() != ".dll" or not path.is_file():
        raise RuntimeError(f"Build with windows/sculpt_native.py, then set {ENV} to the absolute path of the sculpting DLL")
    try:
        lib = ct.CDLL(str(path.resolve()))
        version, failed = lib.ashen_sculpt_abi, lib.ashen_failed
        version.restype = failed.restype = I
        version.argtypes = failed.argtypes = ()
        if version() != VERSION:
            raise ValueError("its ABI version differs; rebuild with this copy of Studio")

        def check(result, function, arguments):
            if failed():
                raise MemoryError(f"Native sculpting ran out of memory in {function.__name__}")
            return result

        for name, (result, arguments) in ABI.items():
            call = getattr(lib, name)
            call.restype, call.argtypes, call.errcheck = result, arguments, check
    except (OSError, AttributeError, ValueError) as problem:
        raise RuntimeError(f"{ENV} does not name a usable Windows Studio sculpting DLL: {path} ({problem})") from problem
    return lib


def build(directory):
    """Build the original kernels, with no dispatch workers or native runtime install."""
    _windows()
    directory = Path(directory).resolve()
    if directory.is_relative_to(ROOT):
        raise ValueError("Choose a build directory outside the Studio checkout")
    target = directory / "studio_sculpt.dll"
    if target.exists():
        raise FileExistsError(f"Choose a fresh directory; not replacing {target}")
    drive = Path(os.environ["SystemRoot"]).anchor
    vc = Path(os.environ.get("ProgramFiles", drive + "Program Files")) / "Microsoft Visual Studio/18/Community/VC"
    sdk = Path(os.environ.get("ProgramFiles(x86)", drive + "Program Files (x86)")) / "Windows Kits/10"
    compiler = vc / "Tools/Llvm/x64/bin/clang-cl.exe"
    version = vc / "Auxiliary/Build/Microsoft.VCToolsVersion.default.txt"
    if not compiler.is_file() or not version.is_file() or not sdk.is_dir():
        raise RuntimeError("Need VS 18 Community with x64 C++, LLVM and Windows SDK")
    tools = vc / "Tools/MSVC" / version.read_text(encoding="utf-8-sig").strip()
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as work:
        folder = Path(work)
        (folder / "dispatch").mkdir()
        # Both sources call this subset of dispatch. Keep native loops on the same thread
        # as ctypes, including the thread-local result consumed by ashen_clay_take.
        (folder / "dispatch/dispatch.h").write_text(
            "#pragma once\n#include <cstddef>\n#include <exception>\n#define DISPATCH_APPLY_AUTO nullptr\n"
            "namespace ashen_dispatch {\n"
            "inline bool &failed() { thread_local bool flag = false; return flag; }\n}\n"
            "inline void dispatch_apply_f(std::size_t n, void *, void *ctx, void (*fn)(void *, std::size_t)) {\n"
            "    for (std::size_t i = 0; i < n; ++i) fn(ctx, i);\n}\n", encoding="ascii")
        bridge = folder / "serial.cpp"
        bridge.write_text('#include <dispatch/dispatch.h>\n#include <utility>\n'
                          'extern "C" int ashen_failed() { return std::exchange(ashen_dispatch::failed(), false); }\n'
                          f'extern "C" int ashen_sculpt_abi() {{ return {VERSION}; }}\n', encoding="ascii")
        made = folder / target.name
        subprocess.run([compiler, "/vctoolsdir", tools, "/winsdkdir", sdk, "-fuse-ld=lld",
                        "/nologo", "/std:c++17", "/EHsc", "/O2", "/MT", "/LD", "/D_USE_MATH_DEFINES", "/I", folder,
                        "/I", ROOT / "linux/native", ROOT / "mac/metal/Clay.cpp", ROOT / "linux/native/bend.cpp", bridge,
                        "/Fe:" + made.name, "/link", "/NOIMPLIB", "/INCREMENTAL:NO",
                        *("/EXPORT:" + name for name in (*ABI, "ashen_failed", "ashen_sculpt_abi"))], cwd=folder, check=True)
        made.rename(target)
    return target


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -I -B windows/sculpt_native.py OUTPUT_DIRECTORY")
    print(build(sys.argv[1]))
