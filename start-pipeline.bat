@echo off
setlocal
rem ===== SETTINGS (PLACE is optional) =====
set "PROJECT=C:\Users\carol\Downloads\pipeline"
rem Leave PLACE empty if Studio is already open with your test place.
set "PLACE="
set "LMMODEL=qwen2.5-coder-7b-instruct"
rem ==================================

set "PATH=%USERPROFILE%\.rokit\bin;%PATH%"
cd /d "%PROJECT%" || (echo Project folder not found: %PROJECT% & pause & exit /b 1)

where python >nul 2>&1 && (set "PY=python") || (set "PY=py")

echo.
echo [1/4] LM Studio server and model
where lms >nul 2>&1
if %errorlevel%==0 (
    lms server start
    lms load "%LMMODEL%" --yes
) else (
    echo lms command not found. Start the LM Studio server and load the model by hand.
)

echo.
echo [2/4] Rojo server in its own window
start "Rojo" cmd /k "set PATH=%USERPROFILE%\.rokit\bin;%PATH% && cd /d %PROJECT% && rojo serve"

echo.
echo [3/4] Studio
set "STUDIO_UP="
tasklist /fi "imagename eq RobloxStudioBeta.exe" 2>nul | find /i "RobloxStudioBeta.exe" >nul && set "STUDIO_UP=1"
if defined STUDIO_UP (
    echo Studio is already running. Leaving it as is.
) else if defined PLACE (
    if exist "%PLACE%" (
        start "" "%PLACE%"
    ) else (
        echo Place file not found: %PLACE%
        echo Open your TEST copy in Studio by hand.
    )
) else (
    echo Studio is not running and PLACE is empty. Open your TEST copy in Studio by hand.
)

echo.
echo In Studio: press Connect in the Rojo plugin (and check Manage MCP Servers if you use the MCP).
echo Then press any key here to dry-run the pipeline.
pause >nul

echo.
echo [4/4] Pipeline dry run
%PY% orchestrate.py --list
%PY% orchestrate.py --dry-run

echo.
choice /m "Run the pipeline for real (writes files into src)"
if errorlevel 2 goto done
%PY% orchestrate.py
if exist "reports\latest.md" notepad "reports\latest.md"

:done
echo.
echo Done. Rojo keeps running in its own window; close it when finished.
endlocal
cmd /k
