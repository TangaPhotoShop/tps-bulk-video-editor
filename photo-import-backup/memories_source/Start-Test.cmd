@echo off
setlocal
title TPS Memories 0.8.8 - isolated guest editor test
echo This is an isolated development test. Existing Memories installation and orders will not be changed.
set "TPS_TEST_BASE=%LOCALAPPDATA%\TPS Memories\ServerProgram\0.8.5"
if not exist "%TPS_TEST_BASE%\runtime\node.exe" (
  echo Version 0.8.5 was not found in the usual location.
  set /p "TPS_TEST_BASE=Enter the full trusted existing Memories ServerProgram version folder: "
)
if not exist "%TPS_TEST_BASE%\runtime\node.exe" goto failed
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $p=Join-Path $env:TPS_TEST_BASE 'runtime\node.exe'; if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne '48d1892809ac34d21aed7b21b3fbf6d6a4273b34a6637215e02f2d8fcefcb38e'){throw 'The existing runtime does not match the verified Node 24 release.'}; if((Get-AuthenticodeSignature -LiteralPath $p).Status -ne 'Valid'){throw 'The runtime signature could not be verified.'}; Write-Host 'Verified Node runtime.'"
if errorlevel 1 goto failed
"%TPS_TEST_BASE%\runtime\node.exe" "%~dp0start-test.js" "%TPS_TEST_BASE%"
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Test stopped. Do not bypass any integrity or security checks.
pause
exit /b 1
