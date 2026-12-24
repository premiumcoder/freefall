@echo off
setlocal
rem Use only this package's runtime, including when PATH has no Python.
pushd "%~dp0" || exit /b 1
if /i "%~1"=="--self-test" goto selftest
start "" "%~dp0brain\python\pythonw.exe" -I -B "%~dp0gui\linn_bootstrap.py"
set "LINN_EXIT=%ERRORLEVEL%"
popd
if not "%LINN_EXIT%"=="0" (
  echo LINN Beta could not start. Repair the installation or consult gui\DESKTOP_GUI.md.
  pause
)
exit /b %LINN_EXIT%

:selftest
"%~dp0brain\python\python.exe" -I -B "%~dp0gui\linn_bootstrap.py" --self-test
set "LINN_EXIT=%ERRORLEVEL%"
popd
exit /b %LINN_EXIT%
