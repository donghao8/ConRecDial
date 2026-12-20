@echo off
setlocal
pushd "%~dp0" || exit /b 1
python.exe -B -X utf8 server.py --open --port 0
if errorlevel 1 pause
popd
endlocal
