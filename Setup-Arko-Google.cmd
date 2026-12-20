@echo off
setlocal
pushd "%~dp0backend"
".venv\Scripts\python.exe" -B -m news_api.google_signin
popd
pause
