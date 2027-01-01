<#
.SYNOPSIS
Installs a Kartograd map into the map editor folder of Workers & Resources: Soviet Republic.

.DESCRIPTION
The package holds only files made by this project. Everything else is copied from the empty
map that ships with your own copy of the game. Existing files are never overwritten.

.PARAMETER GamePath
The game folder. Found through Steam when omitted.
#>
param([string]$GamePath)

$ErrorActionPreference = 'Stop'
$package = $PSScriptRoot

function Find-Game {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if (-not $steam) { return }
    $libraries = @($steam)
    $list = Join-Path $steam 'steamapps/libraryfolders.vdf'
    if (Test-Path -LiteralPath $list) {
        $libraries += [regex]::Matches([IO.File]::ReadAllText($list), '"path"\s+"([^"]+)"') |
            ForEach-Object { $_.Groups[1].Value.Replace('\\', '\') }
    }
    $libraries | ForEach-Object { Join-Path $_ 'steamapps/common/SovietRepublic' } |
        Where-Object { Test-Path -LiteralPath (Join-Path $_ 'media_soviet') } | Select-Object -First 1
}

if (-not $GamePath) { $GamePath = Find-Game }
if (-not $GamePath) { throw 'Game not found. Run again with -GamePath "...\steamapps\common\SovietRepublic"' }
$media = Join-Path $GamePath 'media_soviet'
$template = Join-Path $media 'terrainblank'
foreach ($name in 'script.ini', 'headerE.bin', 'heightmap.dds') {
    if (-not (Test-Path -LiteralPath (Join-Path $template $name))) { throw "Missing game file: $(Join-Path $template $name)" }
}

$map = [IO.File]::ReadAllText((Join-Path $package 'map.json')) | ConvertFrom-Json
$maps = Join-Path $media 'save_terraineditor'
$null = New-Item -ItemType Directory -Force -Path $maps
$folders = @(Get-ChildItem -LiteralPath $maps -Directory)
$same = $folders | Where-Object { $_.Name -match "^\d+ - $([regex]::Escape($map.title))$" } | Select-Object -First 1
if ($same) { throw "This map is already installed: $($same.FullName). Move or delete that folder first." }
$number = 1001
while ($folders | Where-Object { $_.Name -like "$number - *" }) { $number++ }
$target = Join-Path $maps "$number - $($map.title)"

# Map name. A map finished in the editor brings its own header.
$source = Join-Path $package 'files/headerE.bin'
if (-not (Test-Path -LiteralPath $source)) { $source = Join-Path $template 'headerE.bin' }
$header = [IO.File]::ReadAllBytes($source)
$title = [Text.Encoding]::Unicode.GetBytes($map.title)
if ($title.Length -gt 48) { throw 'The map title is too long.' }
[Array]::Clear($header, 4, 50)
[Array]::Copy($title, 0, $header, 4, $title.Length)

# Height range, location and border
$latin = [Text.Encoding]::GetEncoding(28591)
$script = $latin.GetString([IO.File]::ReadAllBytes((Join-Path $template 'script.ini')))
foreach ($token in '$WORLDPOSITION ', '$HEIGHTSCALE ', '$SUNHEIGHTOVERRIDE') {
    if (-not $script.Contains($token)) { throw "This game version is not supported: $token is missing in terrainblank." }
}
if ($script.Contains('$BORDER_POLYGON')) { throw 'This game version is not supported: terrainblank already has a border.' }
$line = if ($script.Contains("`r`n")) { "`r`n" } else { "`n" }
$position = '$WORLDPOSITION 0.000000 ' + $map.worldY + ' 0.000000' + $line + $line + '$GPS ' + $map.gps
$border = '$BORDER_POLYGON ' + $map.border.Count + $line + ($map.border -join $line) + $line + $line
$script = [regex]::Replace($script, '\$WORLDPOSITION [^\r\n]*', $position.Replace('$', '$$'))
$script = [regex]::Replace($script, '\$HEIGHTSCALE [^\r\n]*', ('$HEIGHTSCALE ' + $map.heightScale).Replace('$', '$$'))
$script = $script.Insert($script.IndexOf('$SUNHEIGHTOVERRIDE'), $border)

# Build next to the target and rename, so that a failed copy never looks like a finished map
$partial = Join-Path $maps "kartograd-partial-$PID"
try {
    Copy-Item -LiteralPath $template -Destination $partial -Recurse
    Get-ChildItem -LiteralPath (Join-Path $package 'files') -File | Copy-Item -Destination $partial -Force
    [IO.File]::WriteAllBytes((Join-Path $partial 'headerE.bin'), $header)
    [IO.File]::WriteAllBytes((Join-Path $partial 'script.ini'), $latin.GetBytes($script))
    Move-Item -LiteralPath $partial -Destination $target
}
finally {
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial -Recurse -Force }
}
Write-Output "Installed: $target"
