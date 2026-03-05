@echo off
echo Starting RepoAnalyzer...
echo.

REM Change to script directory
cd /d "%~dp0"

REM Install dependencies if needed
echo Checking dependencies...
pip install -q -r requirements.txt

REM Start FastAPI backend in new window
echo Starting FastAPI backend on port 8000...
start "Backend" cmd /k "uvicorn main:app --port 8000 --reload"

REM Wait a moment for backend to start
timeout /t 3 /nobreak > nul

REM Start Vite frontend in current window
echo Starting Vite frontend on port 5173...
cd frontend
npm run dev

pause
