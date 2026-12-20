@echo off
setlocal
set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if defined ANDROID_HOME set "ADB=%ANDROID_HOME%\platform-tools\adb.exe"
if not exist "%ADB%" (
    echo Install Android SDK Platform Tools first.
    pause
    exit /b 1
)
echo Connect one trusted Android phone by USB and allow USB debugging.
echo Start Open-Arko-Reader.cmd and Open-Arko-Test.cmd on this laptop.
"%ADB%" reverse tcp:8031 tcp:8031
if errorlevel 1 goto fail
"%ADB%" reverse tcp:8035 tcp:8035
if errorlevel 1 goto fail
echo In Arko Update, open Profile. Choose Sign in for your account or Test accounts for the lab.
echo Disconnect the cable when finished to end USB forwarding.
pause
exit /b 0
:fail
echo Check the USB authorization prompt on the phone and retry.
pause
exit /b 1
