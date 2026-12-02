# build-msix.ps1 — stage a PyInstaller exe + manifest and pack an UNSIGNED .msix
# with MakeAppx from the Windows SDK. Runs on windows-latest GitHub runners
# (Windows SDK is preinstalled) or any Windows machine with the SDK.
# Usage:
#   .\build-msix.ps1 -StageDir .\stage -AppId BlueTran.EtsyListingQAChecker `
#     -Publisher "CN=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" `
#     -DisplayName "Etsy Listing QA Checker" -ExeName "EtsyListingQAChecker.exe" `
#     -Description "Offline Etsy listing checker — 36 checks before you publish." `
#     -PublisherDisplay "Chung Tran" -Version "1.0.2.0" -OutFile .\EtsyListingQAChecker.msix
param(
  [string]$StageDir = ".\stage",
  [string]$AppId,
  [string]$Publisher,
  [string]$DisplayName,
  [string]$ExeName,
  [string]$Description,
  [string]$PublisherDisplay = "Chung Tran",
  [string]$Version = "1.0.2.0",
  [string]$OutFile
)
$ErrorActionPreference = "Stop"

# XML-escape the free-text fields before they are substituted into the
# manifest: a display name like "CSV Splitter & Cleaner" contains a raw
# "&", which is illegal in XML and made MakeAppx fail (run #9, 02/12).
# SecurityElement.Escape handles &, <, >, " and '.
$DisplayName = [System.Security.SecurityElement]::Escape($DisplayName)
$Description = [System.Security.SecurityElement]::Escape($Description)
$PublisherDisplay = [System.Security.SecurityElement]::Escape($PublisherDisplay)

# Placeholder Publisher when the real Partner Center Publisher ID is not
# set yet (repo variable STORE_PUBLISHER). The pipeline still builds and
# validates end to end; re-run with the real Publisher before submission,
# because the manifest Publisher must match the Partner Center account.
if (-not $Publisher) { $Publisher = "CN=BlueTran-Placeholder" }

# 1. Locate makeappx.exe (newest Windows SDK on the machine)
$makeappx = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\makeappx.exe" -ErrorAction SilentlyContinue |
  Sort-Object FullName -Descending | Select-Object -First 1
if (-not $makeappx) { throw "makeappx.exe not found — install the Windows 10/11 SDK." }
Write-Host "Using MakeAppx: $($makeappx.FullName)"

# 2. Fill the manifest template
$template = Get-Content "$PSScriptRoot\AppxManifest.xml.template" -Raw
$manifest = $template.Replace("__APP_ID__", $AppId).
  Replace("__PUBLISHER__", $Publisher).
  Replace("__DISPLAY_NAME__", $DisplayName).
  Replace("__DESCRIPTION__", $Description).
  Replace("__PUBLISHER_DISPLAY__", $PublisherDisplay).
  Replace("__VERSION__", $Version).
  Replace("__EXE_NAME__", $ExeName)
New-Item -ItemType Directory -Force -Path "$StageDir\Assets" | Out-Null
Set-Content -Path "$StageDir\AppxManifest.xml" -Value $manifest -Encoding UTF8

# 3. Placeholder logos if the app did not supply real ones (replace with real
#    150x150 / 44x44 PNGs before Store submission for a proper listing)
if (-not (Test-Path "$StageDir\Assets\Square150x150Logo.png")) {
  python -c "from PIL import Image; Image.new('RGB',(150,150),(212,160,23)).save(r'$StageDir\Assets\Square150x150Logo.png'); Image.new('RGB',(44,44),(212,160,23)).save(r'$StageDir\Assets\Square44x44Logo.png'); Image.new('RGB',(50,50),(212,160,23)).save(r'$StageDir\Assets\StoreLogo.png')"
}

# 4. Pack (unsigned — the Store signs on submission)
& $makeappx.FullName pack /d $StageDir /p $OutFile /o
Write-Host "Packed: $OutFile"
