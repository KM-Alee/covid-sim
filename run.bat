@echo off
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Starting COVID-19 Network Simulation Server...
echo.
echo Server will be available at: http://localhost:8081
echo.

cd backend
python app.py
