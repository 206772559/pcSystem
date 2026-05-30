@echo off
chcp 65001 >nul
cd /d E:\trae\pcCode\backend
C:\Users\weixi\AppData\Local\Python\pythoncore-3.12-64\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000 --reload
pause
