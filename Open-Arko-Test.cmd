@echo off
setlocal
pushd "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
    echo Set up the backend first. See README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -B -c "from urllib.request import urlopen; assert b'Local test only' in urlopen('http://127.0.0.1:8035/',timeout=2).read()" 2>nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:8035/#login"
    exit /b 0
)
echo Keep this window open for test accounts. Use dummy data only.
start "" /b ".venv\Scripts\python.exe" -B -c "import time,webbrowser;from urllib.request import urlopen; time.sleep(4); assert b'Local test only' in urlopen('http://127.0.0.1:8035/',timeout=10).read(); webbrowser.open('http://127.0.0.1:8035/#login')"
".venv\Scripts\python.exe" -B test_portal.py
if errorlevel 1 pause
popd
