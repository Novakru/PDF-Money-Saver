@echo off
setlocal

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --windowed ^
  --name PDFColorSplitter ^
  pdf_splitter_gui.py

echo.
echo EXE created at: dist\PDFColorSplitter.exe
pause
