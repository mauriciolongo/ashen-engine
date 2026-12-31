@echo off
rem Run from an x64 VS Developer Command Prompt. Use an out-of-tree output directory.
setlocal
if "%~1"=="" goto usage
if /i not "%VSCMD_ARG_TGT_ARCH%"=="x64" goto usage
if not "%~3"=="" goto usage
set "compiler=cl.exe"
if /i "%~2"=="clang-cl" set "compiler=%VCINSTALLDIR%Tools\Llvm\x64\bin\clang-cl.exe"
if not "%~2"=="" if /i not "%~2"=="clang-cl" goto usage
if not exist "%~1\." mkdir "%~1" || exit /b 1
pushd "%~1" || exit /b 1
set "flags=/nologo /std:c++17 /EHsc /O2 /fp:precise /MT /W3 /utf-8"
"%compiler%" %flags% /c "%~dp0picture.cpp" /Fopicture.obj || goto fail
link.exe /nologo /DLL /OUT:studio-pictures.dll picture.obj || goto fail
"%compiler%" %flags% "%~dp0flow.cpp" studio-pictures.lib ole32.lib windowscodecs.lib /Fe:studio-flow.exe || goto fail
rem Same solver object, test-only allocator; no fault injection in the DLL or CLI.
"%compiler%" %flags% "%~dp0test_memory.cpp" picture.obj /Fe:test-memory.exe || goto fail
popd
exit /b 0
:fail
popd
exit /b 1
:usage
echo Usage in an x64 VS Developer Command Prompt: build.cmd OUTPUT_DIR [clang-cl] 1>&2
exit /b 2
