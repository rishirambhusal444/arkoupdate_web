@echo off
setlocal
pushd "%~dp0backend"
".venv\Scripts\python.exe" -B -m news_api.email_codes
popd
pause
