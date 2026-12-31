"""Build the Studio CPU cloth DLL outside this checkout with VS Community's LLVM."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
EXPORTS = ('ashen_cloth', 'ashen_cloth_angles', 'ashen_cloth_forget', 'ashen_fall', 'ashen_failed')


def build(directory):
    if sys.platform != 'win32' or sys.maxsize <= 2**32:
        raise RuntimeError('Use 64-bit Python on Windows x64')
    directory = Path(directory).resolve()
    source = HERE.parents[1] if HERE.parent.name == 'contrib' else HERE
    if directory.is_relative_to(source):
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
                        '/nologo', '/std:c++17', '/EHsc', '/O2', '/MT', '/LD',
                        '/D_USE_MATH_DEFINES', '/I', native, native/'Cloth.cpp', native/'Fall.cpp',
                        '/Fe:' + target.name, '/link', '/NOIMPLIB', '/INCREMENTAL:NO',
                        *('/EXPORT:' + name for name in EXPORTS)], cwd=work, check=True)
        (Path(work) / target.name).rename(target)
    return target


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python -I -B build.py OUTPUT_DIRECTORY')
    print(build(sys.argv[1]))
