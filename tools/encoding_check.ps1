<#
.SYNOPSIS
    Checks text files for UTF-8 without BOM and LF line endings.
.DESCRIPTION
    Scans the given path recursively and prints PASS/FAIL per file.
    Exits with code 1 if any file violates the encoding policy.
.PARAMETER Path
    Root path to scan. Defaults to the repository root.
.PARAMETER Extensions
    Text extensions to scan.
.PARAMETER ExcludeDirs
    Directory names excluded from the scan.
#>
param(
    [string]$Path = '.',
    [string[]]$Extensions = @('.md', '.yaml', '.yml', '.json', '.xml', '.txt', '.csv', '.py', '.ps1', '.bat', '.psm1'),
    [string[]]$ExcludeDirs = @('.git', '.venv', 'venv', 'build', 'third_party', 'node_modules')
)

$ErrorActionPreference = 'Stop'

$root = [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Path))
if (-not (Test-Path -LiteralPath $root -PathType Container)) {
    Write-Host "[ERROR] Path not found: $root"
    exit 2
}

$specialNames = @('.editorconfig', '.gitignore', '.gitattributes')
$utf8Strict = New-Object System.Text.UTF8Encoding($false, $true)

function Get-EncodingName {
    param([byte[]]$Bytes)

    if ($Bytes.Length -ge 3 -and $Bytes[0] -eq 0xEF -and $Bytes[1] -eq 0xBB -and $Bytes[2] -eq 0xBF) { return 'UTF-8 BOM' }
    if ($Bytes.Length -ge 4 -and $Bytes[0] -eq 0x00 -and $Bytes[1] -eq 0x00 -and $Bytes[2] -eq 0xFE -and $Bytes[3] -eq 0xFF) { return 'UTF-32 BE' }
    if ($Bytes.Length -ge 4 -and $Bytes[0] -eq 0xFF -and $Bytes[1] -eq 0xFE -and $Bytes[2] -eq 0x00 -and $Bytes[3] -eq 0x00) { return 'UTF-32 LE' }
    if ($Bytes.Length -ge 2 -and $Bytes[0] -eq 0xFE -and $Bytes[1] -eq 0xFF) { return 'UTF-16 BE' }
    if ($Bytes.Length -ge 2 -and $Bytes[0] -eq 0xFF -and $Bytes[1] -eq 0xFE) { return 'UTF-16 LE' }
    return $null
}

function Test-Utf8Strict {
    param([byte[]]$Bytes)
    try { [void]$utf8Strict.GetString($Bytes); return $true }
    catch { return $false }
}

function Test-RoundTrip {
    param([byte[]]$Bytes, [System.Text.Encoding]$Encoding)
    try {
        $text = $Encoding.GetString($Bytes)
        $round = $Encoding.GetBytes($text)
        if ($round.Length -ne $Bytes.Length) { return $false }
        for ($i = 0; $i -lt $Bytes.Length; $i++) {
            if ($round[$i] -ne $Bytes[$i]) { return $false }
        }
        return $true
    }
    catch { return $false }
}

function Get-EolStatus {
    param([byte[]]$Bytes)

    $lf = 0
    $crlf = 0
    for ($i = 0; $i -lt $Bytes.Length; $i++) {
        if ($Bytes[$i] -eq 0x0A) {
            $lf++
            if ($i -gt 0 -and $Bytes[$i - 1] -eq 0x0D) { $crlf++ }
        }
    }
    if ($lf -eq 0) { return 'NO-NEWLINE' }
    if ($crlf -eq 0) { return 'LF' }
    if ($crlf -eq $lf) { return 'CRLF' }
    return 'MIXED'
}

$files = @(Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
    $rel = $_.FullName.Substring($root.Length).TrimStart('\', '/')
    $excluded = $false
    foreach ($d in $ExcludeDirs) {
        if ($rel -match ("(?i)(^|[/\\])" + [regex]::Escape($d) + "([/\\]|$)")) { $excluded = $true; break }
    }
    if ($excluded) { return $false }
    if ($Extensions -contains $_.Extension.ToLower()) { return $true }
    return ($specialNames -contains $_.Name)
})

$passCount = 0
$failCount = 0

foreach ($f in $files) {
    $bytes = [System.IO.File]::ReadAllBytes($f.FullName)
    $rel = $f.FullName.Substring($root.Length).TrimStart('\', '/')
    $bom = Get-EncodingName -Bytes $bytes
    $encoding = 'UTF-8'
    $status = 'PASS'

    if ($bom) {
        $encoding = $bom
        $status = 'FAIL'
    }
    elseif ($bytes.Length -gt 0 -and -not (Test-Utf8Strict -Bytes $bytes)) {
        $gb18030 = [System.Text.Encoding]::GetEncoding(54936)
        $sjis = [System.Text.Encoding]::GetEncoding(932)
        if (Test-RoundTrip -Bytes $bytes -Encoding $gb18030) { $encoding = 'GBK/GB18030' }
        elseif (Test-RoundTrip -Bytes $bytes -Encoding $sjis) { $encoding = 'Shift-JIS' }
        else { $encoding = 'NON-UTF8' }
        $status = 'FAIL'
    }

    $eol = Get-EolStatus -Bytes $bytes
    if ($status -eq 'PASS' -and ($eol -eq 'CRLF' -or $eol -eq 'MIXED')) {
        $status = 'FAIL'
    }

    if ($status -eq 'PASS') { $passCount++ } else { $failCount++ }
    Write-Host ("[{0}] {1}  {2}  {3}" -f $status, $encoding, $eol, $rel)
}

Write-Host ''
Write-Host ("Summary: {0} pass, {1} fail" -f $passCount, $failCount)
if ($failCount -gt 0) { exit 1 } else { exit 0 }
