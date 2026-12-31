"""Build the Studio CPU cloth DLL outside this checkout with VS Community's LLVM."""
import ctypes as ct
from functools import cache
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXPORTS = ('ashen_cloth', 'ashen_cloth_angles', 'ashen_cloth_forget', 'ashen_fall', 'ashen_failed', 'ashen_cloth_abi')


@cache
def library():
    path = Path(os.environ.get('ASHEN_CLOTH_DLL', ''))
    if not path.is_absolute() or path.suffix.lower() != '.dll' or not path.is_file():
        raise RuntimeError('Build with windows/cloth_native.py and set ASHEN_CLOTH_DLL to the absolute DLL path')
    try:
        lib = ct.CDLL(str(path.resolve()))
        for symbol in EXPORTS:
            getattr(lib, symbol)
        lib.ashen_cloth_abi.argtypes = lib.ashen_failed.argtypes = ()
        lib.ashen_cloth_abi.restype = lib.ashen_failed.restype = ct.c_int
        if lib.ashen_cloth_abi() != 2:
            raise ValueError('incompatible contact slot ABI')
    except (OSError, AttributeError, ValueError) as problem:
        raise RuntimeError(f'Rebuild the Windows City 2.2 cloth DLL: {problem}') from problem
    def check(result, function, args):
        if lib.ashen_failed():
            raise MemoryError('Native cloth step failed to allocate working storage')
        return result
    lib.ashen_cloth.errcheck = check
    p, i = ct.c_void_p, ct.c_int
    lib.ashen_fall.argtypes = (ct.c_char_p, ct.POINTER(p), ct.POINTER(ct.c_long), p, p, p, i, p, i)
    lib.ashen_fall.restype = i
    return lib


def build(directory):
    if sys.platform != 'win32' or sys.maxsize <= 2**32:
        raise RuntimeError('Use 64-bit Python on Windows x64')
    directory = Path(directory).resolve()
    if directory.is_relative_to(ROOT):
        raise ValueError('Choose an output folder outside the Ashen checkout')
    target = directory / 'studio_cloth.dll'
    if target.exists():
        raise FileExistsError(f'Choose a fresh folder; not replacing {target}')
    root = Path(os.environ['SystemRoot']).anchor
    vc = Path(os.getenv('ProgramFiles', root + 'Program Files')) / 'Microsoft Visual Studio/18/Community/VC'
    sdk = Path(os.getenv('ProgramFiles(x86)', root + 'Program Files (x86)')) / 'Windows Kits/10'
    compiler = vc / 'Tools/Llvm/x64/bin/clang-cl.exe'
    version = vc / 'Auxiliary/Build/Microsoft.VCToolsVersion.default.txt'
    if not compiler.is_file() or not version.is_file() or not sdk.is_dir():
        raise RuntimeError('Need VS 18 Community with x64 C++, LLVM and Windows SDK')
    directory.mkdir(parents=True, exist_ok=True)
    native = HERE / 'native'
    with TemporaryDirectory(dir=directory) as work:
        # Explicit SDK and C++ paths: a plain shell need not have vcvars set.
        tools = vc / 'Tools/MSVC' / version.read_text(encoding='utf-8-sig').strip()
        subprocess.run([compiler, '/vctoolsdir', tools, '/winsdkdir', sdk, '-fuse-ld=lld',
                        # /EHsc assumes our wrapped extern C solver cannot throw. It allocates.
                        '/nologo', '/std:c++17', '/EHs', '/O2', '/MT', '/LD',
                        '/D_USE_MATH_DEFINES', '/I', ROOT/'linux/native', '/I', ROOT/'mac/metal',
                        native/'ClothBridge.cpp', native/'Fall.cpp',
                        '/Fe:' + target.name, '/link', '/NOIMPLIB', '/INCREMENTAL:NO',
                        *('/EXPORT:' + name for name in EXPORTS)], cwd=work, check=True)
        (Path(work) / target.name).rename(target)
    return target


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python -I -B windows/cloth_native.py OUTPUT_DIRECTORY')
    print(build(sys.argv[1]))
