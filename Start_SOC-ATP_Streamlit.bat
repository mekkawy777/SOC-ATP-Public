@echo off
setlocal
pushd "%~dp0" || exit /b 1
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    py -3.12 scripts\windows_launch.py streamlit %*
) else (
    where python.exe >nul 2>&1
    if errorlevel 1 (
        echo Install 64-bit Python 3.12 and reopen this launcher.
        popd
        exit /b 1
    )
    python.exe scripts\windows_launch.py streamlit %*
)
set "result=%errorlevel%"
popd
if not "%result%"=="0" if not "%SOC_ATP_NO_PAUSE%"=="1" pause
exit /b %result%
