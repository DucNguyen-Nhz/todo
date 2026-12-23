@echo off
rem Checks this computer, then starts the app on Windows.
rem   start.bat            check and start
rem   start.bat --check    only check; installs nothing
rem Other options go to serve.py: --port 8001, --no-browser
setlocal
cd /d "%~dp0backend"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set PROBLEMS=0
echo Checking this computer:

set MAJOR=0
for /f "tokens=4 delims=.[] " %%m in ('ver') do set MAJOR=%%m
if %MAJOR% GEQ 10 echo   ok    Windows 10 or later
if %MAJOR%==0 echo   note  could not read the Windows version. Windows 10 or later is needed.
if %MAJOR% GTR 0 if %MAJOR% LSS 10 call :stop "Windows 10 or later is needed."

set ARCH=%PROCESSOR_ARCHITECTURE%
if defined PROCESSOR_ARCHITEW6432 set ARCH=%PROCESSOR_ARCHITEW6432%
set ARCH_OK=
if /i "%ARCH%"=="AMD64" set ARCH_OK=1
if /i "%ARCH%"=="ARM64" set ARCH_OK=1
if defined ARCH_OK (echo   ok    processor %ARCH%) else call :stop "Processor %ARCH% is not supported. It must be 64-bit."

if exist "..\web\dist\index.html" (echo   ok    web page is included) else call :stop "The web page is missing. Unzip all of todo-app.zip first."

copy /y nul write-test.tmp >nul 2>nul
if exist write-test.tmp (echo   ok    app folder is writable) else call :stop "Cannot write to the app folder. Move it to your user folder."
del write-test.tmp >nul 2>nul

call :find_uv
if defined HAS_UV (echo   ok    uv is installed) else echo   note  uv is not installed yet. Starting the app offers to install it.

if not %PROBLEMS%==0 goto cannot_start
if /i "%~1"=="--check" goto check_done
if defined HAS_UV goto run

echo.
echo This app needs uv, a free tool that downloads Python and the app's packages.
echo Its official installer is at https://astral.sh/uv/install.ps1
echo It puts uv in %USERPROFILE%\.local\bin and adds that folder to your PATH.
set ANSWER=
set /p "ANSWER=Install uv now? [y/N] "
if /i "%ANSWER%"=="y" goto install
if /i "%ANSWER%"=="yes" goto install
echo Nothing was installed.
goto failed

:install
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
call :find_uv
if defined HAS_UV goto run
echo uv was not installed. See https://docs.astral.sh/uv/getting-started/installation
goto failed

:run
echo.
uv run --frozen --no-default-groups serve.py %*
if errorlevel 1 goto failed
exit /b 0

:check_done
echo This computer can run the app.
pause
exit /b 0

:cannot_start
echo The app cannot start yet. Fix the lines marked STOP, then try again.

:failed
pause
exit /b 1

:stop
echo   STOP  %~1
set /a PROBLEMS+=1
exit /b 0

:find_uv
set HAS_UV=
for %%i in (uv.exe) do if not "%%~$PATH:i"=="" set HAS_UV=1
exit /b 0
