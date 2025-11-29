@echo off

:: Check if virtual environment exists
if not exist "venv" (
    echo Virtual environment not found. Please run: python -m venv venv
    pause
    exit /b 1
)

:: Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate

:: Start the application
echo Starting DaiP Chat Room...
python app.py

:: Keep window open if application exits unexpectedly
pause