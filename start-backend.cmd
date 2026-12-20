@echo off
setlocal
pushd "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
    echo Create the backend virtual environment first. See README.md.
    popd
    exit /b 1
)
".venv\Scripts\python.exe" -m uvicorn news_api.main:create_app --factory --host 127.0.0.1 --port 8000
set "API_RESULT=%ERRORLEVEL%"
popd
exit /b %API_RESULT%
