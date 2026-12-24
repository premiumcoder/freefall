@echo off
setlocal
rem Requires the official full CPython 3.13 x64 distribution with Tcl/Tk.
rem No installation, downloads, elevation, API keys or global PATH changes.
pushd "%~dp0"
where.exe py.exe >nul 2>nul
if errorlevel 1 (
  echo LINN Beta requires the Python Launcher and full CPython 3.13 x64 with Tcl/Tk.
  echo See gui\DESKTOP_GUI.md for setup instructions.
  popd
  pause
  exit /b 1
)
py -3.13 -I -B "%~dp0gui\linn_bootstrap.py"
set "LINN_EXIT=%ERRORLEVEL%"
popd
if not "%LINN_EXIT%"=="0" (
  echo LINN Beta could not start. Confirm Python 3.13 x64 with Tcl/Tk is installed.
  pause
)
exit /b %LINN_EXIT%
