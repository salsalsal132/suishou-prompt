$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$bin = & $python -c "import sys; print(sys.base_prefix)"
if (Test-Path -LiteralPath "$bin\Library\bin") {
    $env:Path = "$bin\Library\bin;$env:Path"
}
$entry = (Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.pyw' | Select-Object -First 1).FullName
& $python -c "import doubao_desktop; doubao_desktop.client()"
if ($LASTEXITCODE -ne 0) { throw 'Cannot load UI Automation' }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --log-level WARN --name SuishouPrompt-Windows-x64 --add-data 'arrow.svg:.' --copy-metadata PySide6-Essentials --copy-metadata shiboken6 --copy-metadata pywin32 --hidden-import PySide6.QtSvg --hidden-import comtypes.gen.UIAutomationClient --hidden-import comtypes.gen.stdole $entry
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$exe = Join-Path $PSScriptRoot 'dist\SuishouPrompt-Windows-x64.exe'
$env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
$test = Start-Process -FilePath $exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru
if (-not $test.WaitForExit(60000) -or $test.ExitCode -ne 0) { throw 'EXE self-test failed' }
Get-FileHash -LiteralPath $exe -Algorithm SHA256
