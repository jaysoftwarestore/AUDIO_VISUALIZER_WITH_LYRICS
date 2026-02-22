@echo off
echo Starting Audio-to-Visual Studio v2...

:: Start Backend
start "AVS Backend" cmd /k "python backend/server.py"

:: Start Frontend
start "AVS Frontend" cmd /k "cd web_ui && npm run dev"

echo Services started!
echo Frontend: http://localhost:5173
echo Backend: http://localhost:8000/docs
