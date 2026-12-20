@echo off
setlocal
pushd "%~dp0"
where python.exe >nul 2>&1
if errorlevel 1 (
  echo Please open this folder in the project's Python 3.12 environment.
  pause
  exit /b 1
)
python.exe -B -X utf8 -m scripts.launch
if errorlevel 1 pause
popd
endlocal
