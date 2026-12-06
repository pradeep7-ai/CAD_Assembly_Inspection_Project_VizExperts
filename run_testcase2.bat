@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
python run_inspection.py --dataset TestCase2 --image reference
pause
