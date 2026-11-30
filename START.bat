@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "NONIMAKE_LAUNCH_MODE="
if /I "%~1"=="--demo" set "NONIMAKE_LAUNCH_MODE=--demo"
if "%~1"=="" (
    echo NONIMAKE BUILDING OS
    echo [1] Dữ liệu vận hành    [2] Dữ liệu DEMO độc lập
    choice /c 12 /n /m "Chọn 1 hoặc 2: "
    if errorlevel 255 goto error
    if not errorlevel 1 exit /b 0
    if errorlevel 2 set "NONIMAKE_LAUNCH_MODE=--demo"
)
if exist ".venv\Scripts\python.exe" goto check_env
where py >nul 2>&1
if errorlevel 1 goto python_name
py -3.12 -c "import sysconfig; exit(sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto python_name
py -3.12 -m venv ".venv"
if errorlevel 1 goto error
goto check_env

:python_name
where python >nul 2>&1
if errorlevel 1 goto missing_python
python -c "import sys, sysconfig; exit(sys.version_info[:2] != (3,12) or sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto missing_python
python -m venv ".venv"
if errorlevel 1 goto error

:check_env
set "NONIMAKE_PYTHON=.venv\Scripts\python.exe"
"%NONIMAKE_PYTHON%" -c "import sys, sysconfig; exit(sys.version_info[:2] != (3,12) or sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto invalid_env
if exist "wheelhouse\windows\*.whl" goto wheelhouse
"%NONIMAKE_PYTHON%" -m pip --disable-pip-version-check install -r "backend\requirements.txt"
if errorlevel 1 goto error
goto assets

:wheelhouse
"%NONIMAKE_PYTHON%" -m pip --disable-pip-version-check install --no-index --find-links "wheelhouse\windows" -r "backend\requirements.txt"
if errorlevel 1 goto error

:assets
if exist "frontend\dist\index.html" goto start_app
where npm >nul 2>&1
if errorlevel 1 goto missing_node
pushd frontend
call npm ci --no-fund
if errorlevel 1 goto build_error
call npm run build
if errorlevel 1 goto build_error
popd

:start_app
"%NONIMAKE_PYTHON%" "backend\launch.py" %NONIMAKE_LAUNCH_MODE%
if errorlevel 1 goto error
exit /b 0

:build_error
popd
goto error

:missing_python
echo Cần cài Python 3.12 bản Windows x64. Xem README.md.
goto error

:invalid_env
echo Thư mục .venv hiện tại không dùng được với Python 3.12 Windows x64.
echo Hãy giải nén gói vào thư mục mới hoặc đổi tên .venv trước khi chạy lại.
goto error

:missing_node
echo Chưa có giao diện biên dịch. Dùng gói phát hành hoặc cài Node.js 22.12+ rồi chạy lại.
goto error

:error
echo Không thể khởi động NONIMAKE BUILDING OS. Hãy xem lỗi ở trên và README.md.
pause
exit /b 1
