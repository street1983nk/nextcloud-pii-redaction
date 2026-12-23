<#
.SYNOPSIS
    Builds pdf_named_dests.pdf (Z04): a PDF whose only copy of the canary is a key of the name tree.

.DESCRIPTION
    Runs on the producer machine only, never in CI. Adobe Acrobat turns a web page into a PDF
    and writes every anchor of the page into /Names /Dests of the catalog, the name tree of
    ISO 32000-1, 12.3.2.3. Word, LibreOffice and Chromium do not (measured 23.12.2026,
    recipes/acrobat.md, section Z04).

    The page is written to a neutral folder and nowhere else, because Acrobat writes the full
    path of its source into the PDF three times. The marker comes out of ci/zoo/classes.json
    and never stands in this file (T-04-04). Byte equality is not asked for: Acrobat writes new
    timestamps and new ids on every run, so the file is frozen with its sha256.

    Acrobat is driven in a child process under a time limit. A dialog cannot be answered from
    here and must not be: the run is ended and says so.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File ci/zoo/build_acrobat_dests.ps1 -Out <folder>
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)] [string] $Out,
    [string] $Work = 'C:\Users\Public\Documents\zoo-z04',
    [int] $TimeoutSeconds = 90,
    [switch] $Child
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$name = 'pdf_named_dests'
$page = Join-Path $Work 'vermerk.html'
$made = Join-Path $Work "$name.pdf"

if ($Child) {
    $app = New-Object -ComObject AcroExch.App
    [void] $app.Hide()
    $view = New-Object -ComObject AcroExch.AVDoc
    # The conversion to [string] is not decoration: see the note on Join-Path in build_windows.ps1.
    if (-not $view.Open([string] $page, 'Vermerk')) { throw 'Acrobat did not open the page' }
    # 1 is PDSaveFull: one whole file and no revision behind it.
    if (-not $view.GetPDDoc().Save(1, [string] $made)) { throw 'Acrobat did not save the file' }
    [void] $view.Close($true)
    [void] $app.Exit()
    exit 0
}

if (Get-Process -Name Acrobat -ErrorAction SilentlyContinue) { throw 'Acrobat is running already; close it first' }
if (Test-Path -LiteralPath $Work) { throw "$Work exists already; it would be deleted at the end" }
$table = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'classes.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$anchor = ($table.entries | Where-Object { $_.key -eq $name }).markers.dest_name

# No link points at the anchor, so its name stands in the name tree and in no other place.
$html = @(
    '<!DOCTYPE html>', '<html lang="de"><head><meta charset="utf-8"><title>Vermerk</title></head><body>',
    '<p>Vermerk der Bauaufsicht.</p>', "<h2 id=""$anchor"">Ergebnis</h2>",
    '<p>Der Vorgang ist abgeschlossen.</p></body></html>', ''
) -join "`n"

$started = Get-Date
New-Item -ItemType Directory -Path $Work | Out-Null
try {
    [System.IO.File]::WriteAllText($page, $html, (New-Object System.Text.UTF8Encoding $false))
    $line = "-NoProfile -ExecutionPolicy Bypass -File ""$PSCommandPath"" -Out ""$Out"" -Work ""$Work"" -Child"
    $run = Start-Process -FilePath 'powershell.exe' -ArgumentList $line -PassThru -NoNewWindow
    # The handle has to be read while the process lives, or ExitCode stays empty (Windows PowerShell 5.1).
    $null = $run.Handle
    if (-not $run.WaitForExit($TimeoutSeconds * 1000)) {
        Stop-Process -Id $run.Id -Force
        throw "no answer from Acrobat within $TimeoutSeconds seconds, probably a dialog"
    }
    if ($run.ExitCode -ne 0) { throw "the child process ended with $($run.ExitCode)" }
    Copy-Item -LiteralPath $made -Destination (Join-Path $Out "$name.pdf") -Force
    $program = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Acrobat.exe').'(default)'
    @{
        key = $name; file = "$name.pdf"; status = 'built'; tool = 'Adobe Acrobat'
        version = (Get-Item -LiteralPath $program).VersionInfo.FileVersion
        os = (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + [Environment]::OSVersion.Version.ToString()
        built = $started.ToString('yyyy-MM-dd')
    } | ConvertTo-Json -Compress
}
finally {
    # Acrobat outlives App.Exit. Only what this run started is ended, never an older instance.
    Get-Process -Name Acrobat -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt $started } |
        ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
    Remove-Item -LiteralPath $Work -Recurse -Force
}
