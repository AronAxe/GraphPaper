$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$version = python -c "from graphpaper import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0 -or $version -notmatch '^\d+\.\d+\.\d+$') { throw 'Could not read the application version.' }
$releaseNotes = "docs/RELEASE-$version.md"
if (-not (Test-Path -LiteralPath $releaseNotes -PathType Leaf)) { throw "Missing $releaseNotes." }
python -m pip install -q -r requirements-desktop.txt 'pyinstaller>=6.16,<7'
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
python scripts/bundle_codex.py
if ($LASTEXITCODE -ne 0) { throw 'Official Codex runtime verification failed.' }
python scripts/check_codex.py
if ($LASTEXITCODE -ne 0) { throw 'Codex runtime protocol check failed.' }
python scripts/prepare_graphify.py
if ($LASTEXITCODE -ne 0) { throw 'Public Graphify runtime verification failed.' }
python scripts/runtime_manifest.py
if ($LASTEXITCODE -ne 0) { throw 'Runtime manifest generation failed.' }
python -m PyInstaller --noconfirm --clean --noupx --windowed --onedir --name GraphPaper --paths . --additional-hooks-dir scripts/hooks --icon ui/graphpaper.ico --add-data 'ui;ui' --add-data 'vendor;vendor' --collect-data reportlab --collect-all webview --collect-all pythonnet --collect-all clr_loader scripts/desktop_entry.py
if ($LASTEXITCODE -ne 0) { throw 'Windows desktop build failed.' }
python scripts/runtime_manifest.py --verify dist/GraphPaper/_internal
if ($LASTEXITCODE -ne 0) { throw 'Frozen runtime checksum verification failed.' }
Copy-Item README.md, LICENSE, THIRD-PARTY-NOTICES.md -Destination dist/GraphPaper/
New-Item -ItemType Directory -Force -Path dist/GraphPaper/agent, dist/GraphPaper/docs | Out-Null
Copy-Item skills/graphpaper/scripts/gp.py, skills/graphpaper/scripts/graphpaper_mcp.py, skills/graphpaper/scripts/requirements-mcp.txt -Destination dist/GraphPaper/agent/
Copy-Item docs/AGENT-MCP.md, docs/EXPORTS-AND-APA.md, docs/IMPORT-ARTICLE.md -Destination dist/GraphPaper/docs/
Copy-Item ui/assets/CREDITS.md -Destination dist/GraphPaper/ASSET-CREDITS.md
Copy-Item $releaseNotes -Destination dist/GraphPaper/WHATS-NEW.md
python scripts/check_package.py dist/GraphPaper
if ($LASTEXITCODE -ne 0) { throw 'Compiled application self-test failed.' }
python scripts/check_graphify.py --executable dist/GraphPaper/GraphPaper.exe --out test-results/graphify-package.json
if ($LASTEXITCODE -ne 0) { throw 'Bundled public Graphify extraction check failed; do not publish.' }
$zip = "dist/GraphPaper-v$version-Windows-x64.zip"
python scripts/package_windows.py dist/GraphPaper $zip
if ($LASTEXITCODE -ne 0) { throw 'Streaming release packaging or verification failed.' }
Write-Host "Built $zip"
