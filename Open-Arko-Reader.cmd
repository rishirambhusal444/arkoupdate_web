@echo off
setlocal
pushd "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
    echo Create the local environment using README.md first.
    popd
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -B open_control.py --reader
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" pause
exit /b %RESULT%
