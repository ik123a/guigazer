@echo off
echo ===================================================
echo   Starting GuiGazer Dashboard
echo ===================================================
echo.
echo Launching FastAPI server...
echo Go to http://localhost:8001 in your browser!
echo.

pushd "%~dp0"
uvicorn main:app --host 127.0.0.1 --port 8001 --reload
popd
