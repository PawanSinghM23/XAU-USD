[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Source,
    [Parameter(Mandatory=$true)][string]$Directory
)
$ErrorActionPreference = 'Stop'
$journal = Get-Item -LiteralPath $Source
$folder = Get-Item -LiteralPath $Directory
if (!$folder.PSIsContainer -or $journal.PSIsContainer) { throw 'Select a journal file and an existing private backup directory.' }
if ($folder.PSDrive.Free -lt ([Math]::Max(104857600, 2 * $journal.Length))) { throw 'Insufficient free space for verified backup.' }
$name = $journal.BaseName + '-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ') + '.db'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    & .\.venv\Scripts\python.exe -m tools.database_backup backup $journal.FullName (Join-Path $folder.FullName $name)
    if ($LASTEXITCODE -ne 0) { throw 'Journal backup failed.' }
} finally { Pop-Location }
