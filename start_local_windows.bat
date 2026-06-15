@echo off
setlocal enabledelayedexpansion

echo ===================================================
echo   Portfolio Tracker - Local Development Server
echo ===================================================
echo.

:: Detect python command (fallback to 'py' launcher if 'python' isn't in PATH)
set "PYTHON_CMD=python"
where %PYTHON_CMD% >nul 2>nul
if %errorlevel% neq 0 (
    where py >nul 2>nul
    if %errorlevel% eq 0 (
        set "PYTHON_CMD=py"
        echo [INFO] Using 'py' launcher as python command.
    ) else (
        echo [ERROR] Python was not found in your system's PATH.
        echo Please download and install Python from https://www.python.org/
        echo **IMPORTANT**: During installation, make sure to check the box that says:
        echo               "Add Python to PATH" or "Add python.exe to PATH".
        echo.
        pause
        exit /b 1
    )
)

:: Detect virtual environment
set "VENV_DIR="
if exist ".venv\Scripts\activate.bat" (
    set "VENV_DIR=.venv"
) else if exist "venv\Scripts\activate.bat" (
    set "VENV_DIR=venv"
)

if not "%VENV_DIR%"=="" (
    echo [INFO] Activating virtual environment from %VENV_DIR%...
    call "%VENV_DIR%\Scripts\activate.bat"
) else (
    echo [WARNING] No virtual environment (.venv or venv) detected.
    echo.
    set /p create_venv="Would you like to create a new virtual environment (.venv) and install requirements? (Y/N): "
    if /i "!create_venv!"=="Y" (
        echo [INFO] Creating virtual environment (.venv)...
        %PYTHON_CMD% -m venv .venv
        if exist ".venv\Scripts\activate.bat" (
            set "VENV_DIR=.venv"
            call ".venv\Scripts\activate.bat"
            echo [INFO] Upgrading pip and installing requirements...
            python -m pip install --upgrade pip
            python -m pip install -r requirements.txt
        ) else (
            echo [ERROR] Failed to create or locate virtual environment script.
        )
    ) else (
        echo [INFO] Continuing using system python. If imports fail, please install requirements.
    )
    echo.
)

:: Double check if packages are installed (in case of system python or skipped venv install)
%PYTHON_CMD% -c "import fastapi" 2>nul
if %errorlevel% neq 0 (
    echo [WARNING] fastapi is not installed in the active python environment.
    set /p install_req="Would you like to install packages from requirements.txt now? (Y/N): "
    if /i "!install_req!"=="Y" (
        echo [INFO] Installing requirements...
        %PYTHON_CMD% -m pip install -r requirements.txt
    ) else (
        echo [WARNING] Skipping package installation. Startup might fail.
    )
    echo.
)

echo [INFO] Starting Portfolio Tracker...
echo [INFO] Open http://localhost:8100 in your browser
echo.

:: Run the app using detected python executable
%PYTHON_CMD% main.py

pause
