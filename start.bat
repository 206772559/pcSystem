@echo off
chcp 65001 >nul
echo ========================================
echo   Schedule System - Starting...
echo ========================================
echo.
echo [1/2] Starting Backend API (FastAPI)...
start "Schedule-Backend" cmd /c "cd /d E:\trae\pcCode\backend && C:\Users\weixi\AppData\Local\Python\pythoncore-3.12-64\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000 --reload"
echo.
echo [2/2] Starting Frontend Server (Vite)...
start "Schedule-Frontend" cmd /c "cd /d E:\trae\pcCode\frontend && npx vite --host 0.0.0.0 --port 5173"
echo.
echo ========================================
echo   Startup Complete!
echo   Frontend: http://127.0.0.1:5173
echo   Backend:  http://127.0.0.1:8000
echo   API Docs: http://127.0.0.1:8000/docs
echo   Login:    admin / admin123
echo ========================================
pause
