@echo off
setlocal

if "%~1"=="" goto :usage
if "%~2"=="" goto :usage

set MODE=%~1
set PID=%~2

python ui_test_app.py --mode %MODE% --participant-id %PID%
goto :eof

:usage
echo Usage: run_test_windows.bat ^<minimal^|guided^|tutorial^> ^<participant-id^>
echo Example: run_test_windows.bat minimal P01
exit /b 1
