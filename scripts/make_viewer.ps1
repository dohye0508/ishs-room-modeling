# Builds modeling/viewer/assets and modeling/viewer/data.js from the current renders.
# Re-runnable. ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
#   powershell -ExecutionPolicy Bypass -File modeling\make_viewer.ps1
# 3D models come from modeling\out_3d (baked textures) when present, else from the plain exports.
param(
    [string]$RefDir = '',
    [string]$Lobby360 = '',
    [string]$Logo = '',
    [string]$Blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = $PSScriptRoot
$viewer = Join-Path $root 'viewer'
$assets = Join-Path $viewer 'assets'
$objOut = Join-Path $root 'out_objects'
$refPrefix = 'KakaoTalk_20261223_131416536'
if (-not $RefDir) {
    $hit = Get-ChildItem (Join-Path $env:USERPROFILE 'Downloads') -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "$refPrefix.jpg") } | Select-Object -First 1
    if ($hit) { $RefDir = $hit.FullName }
}

foreach ($d in 'obj', '3d', 'scene', 'ref') { New-Item -ItemType Directory -Force (Join-Path $assets $d) | Out-Null }
# Generated folders are rebuilt from scratch so a removed render never lingers in the published page.
foreach ($d in 'obj', '3d', 'scene') { Get-ChildItem (Join-Path $assets $d) -File | Remove-Item -Force }
$oldSpin = Join-Path $assets 'spin'
if (Test-Path -LiteralPath $oldSpin) { Remove-Item -LiteralPath $oldSpin -Recurse -Force }
if ($Logo -and (Test-Path -LiteralPath $Logo)) { Copy-Item -LiteralPath $Logo (Join-Path $assets 'logo.png') -Force }

$jpegCodec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
function Save-Jpeg($bitmap, [string]$path, [int]$quality) {
    $p = New-Object System.Drawing.Imaging.EncoderParameters 1
    $p.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), ([long]$quality)
    $bitmap.Save($path, $jpegCodec, $p)
}

# Loads through memory so a file another process is rewriting is never held open; applies EXIF rotation.
function Read-Bitmap([string]$path) {
    $bytes = [System.IO.File]::ReadAllBytes($path)
    $ms = New-Object System.IO.MemoryStream (, $bytes)
    $img = [System.Drawing.Image]::FromStream($ms)
    try {
        if ($img.PropertyIdList -contains 274) {
            switch ($img.GetPropertyItem(274).Value[0]) {
                3 { $img.RotateFlip('Rotate180FlipNone') }
                6 { $img.RotateFlip('Rotate90FlipNone') }
                8 { $img.RotateFlip('Rotate270FlipNone') }
            }
        }
        return New-Object System.Drawing.Bitmap $img
    } finally { $img.Dispose(); $ms.Dispose() }
}

# $crop = fractions x0,y0,x1,y1 of the oriented source; $long = longest output side in pixels.
function Convert-Picture([string]$src, [string]$dst, [int]$long, [int]$quality, [double[]]$crop = @(0, 0, 1, 1)) {
    $bmp = Read-Bitmap $src
    try {
        $sx = [int]($bmp.Width * $crop[0]); $sy = [int]($bmp.Height * $crop[1])
        $sw = [int]($bmp.Width * ($crop[2] - $crop[0])); $sh = [int]($bmp.Height * ($crop[3] - $crop[1]))
        $scale = [math]::Min(1.0, $long / [math]::Max($sw, $sh))
        $w = [math]::Max(1, [int]($sw * $scale)); $h = [math]::Max(1, [int]($sh * $scale))
        $out = New-Object System.Drawing.Bitmap $w, $h
        $g = [System.Drawing.Graphics]::FromImage($out)
        $g.InterpolationMode = 'HighQualityBicubic'
        $g.DrawImage($bmp, (New-Object System.Drawing.Rectangle 0, 0, $w, $h), (New-Object System.Drawing.Rectangle $sx, $sy, $sw, $sh), 'Pixel')
        $g.Dispose()
        Save-Jpeg $out $dst $quality
        $out.Dispose()
    } finally { $bmp.Dispose() }
}

# ---- reference photos -------------------------------------------------------------------------
# object number -> file suffix of the photo it was modelled from
$refSuffix = @{ '01' = ''; '02' = ''; '03' = ''; '05' = ''; '04' = '_02'; '06' = '_01'; '07' = '_06 (1)'; '08' = '_05'
    '09' = '_11'; '10' = '_13'; '11' = '_09'; '12' = '_03'; '13' = '_17'; '14' = '_07'; '15' = '_15'; '16' = '_12'
    '17' = '_16'; '18' = '_13'; '19' = '_04'; '20' = '_14'; '21' = '_14'; '22' = '_08'; '23' = '_10' }
function Get-RefName([string]$suffix) {
    if ($suffix -eq '') { return 'ref_00.jpg' }
    return 'ref' + ($suffix -replace ' \(1\)', 'b') + '.jpg'
}
$refDone = @{}
if ($RefDir) {
    foreach ($suffix in ($refSuffix.Values | Sort-Object -Unique)) {
        $src = Join-Path $RefDir "$refPrefix$suffix.jpg"
        $name = Get-RefName $suffix
        if (-not (Test-Path -LiteralPath $src)) { Write-Warning "missing reference photo $src"; continue }
        # _05 shows staff names on the cards: keep only the header band.
        # _05 shows staff names: use the masked, rectified copy when it exists, else only the header band.
        $masked = Join-Path $root 'tex\dept_board.png'
        if ($suffix -eq '_05' -and (Test-Path -LiteralPath $masked)) { Convert-Picture $masked (Join-Path $assets "ref\$name") 1100 85 }
        else {
            $crop = if ($suffix -eq '_05') { @(0, 0, 1, 0.24) } else { @(0, 0, 1, 1) }
            Convert-Picture $src (Join-Path $assets "ref\$name") 1100 82 $crop
        }
        $refDone[$suffix] = "assets/ref/$name"
    }
} else { Write-Warning 'reference photo folder not found; pass -RefDir' }

# Lobby 360 photo (webp; System.Drawing cannot read it, Blender can). Bottom 20% shows the photographer and is cut.
$lobbyPhoto = Join-Path $assets 'ref\lobby360.jpg'
if (-not (Test-Path -LiteralPath $lobbyPhoto)) {
    $tmp360 = Join-Path $env:TEMP 'viewer_lobby360.webp'
    Remove-Item -LiteralPath $tmp360 -Force -ErrorAction SilentlyContinue
    if (-not $Lobby360) {
        # The saved attachment sits under a path longer than 260 characters, so search and copy it with the \\?\ prefix.
        try {
            $long = '\\?\' + (Join-Path $env:USERPROFILE '.claude\projects')
            $hit = [System.IO.Directory]::EnumerateFiles($long, 'image-5070184f*.webp', 'AllDirectories') | Select-Object -First 1
            if ($hit) { [System.IO.File]::Copy($hit, $tmp360, $true); $Lobby360 = $tmp360 }
        } catch { Write-Warning "lobby 360 search failed: $($_.Exception.Message)" }
    }
    if ($Lobby360 -and (Test-Path -LiteralPath $Lobby360) -and (Test-Path -LiteralPath $Blender)) {
        $py = Join-Path $env:TEMP 'viewer_lobby360.py'
        @'
import sys
import bpy
import numpy as np
src, dst = sys.argv[-2:]
im = bpy.data.images.load(src)
w, h = im.size
a = np.empty(w * h * 4, np.float32)
im.pixels.foreach_get(a)
a = a.reshape(h, w, 4)
cut = int(h * 0.2)
out = bpy.data.images.new("lobby360", w, h - cut)
out.pixels.foreach_set(a[cut:].ravel())
out.filepath_raw = dst
out.file_format = "JPEG"
out.save()
'@ | Set-Content -LiteralPath $py -Encoding ASCII
        & $Blender -b --factory-startup --python-exit-code 1 --python $py -- $Lobby360 $lobbyPhoto | Out-Null
        Remove-Item -LiteralPath $py -Force
    }
}
if (-not (Test-Path -LiteralPath $lobbyPhoto)) { Write-Warning 'lobby 360 photo not converted' }

# ---- objects -------------------------------------------------------------------------------------
# First existing candidate is copied to assets\3d; returns the page-relative path or $null.
function Copy-Model([string[]]$candidates, [string]$name) {
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c) { Copy-Item -LiteralPath $c (Join-Path $assets "3d\$name") -Force; return "assets/3d/$name" }
    }
    return $null
}
# Wall-mounted objects have an open back, ceiling fixtures are looked at from below.
$wall = '01', '02', '03', '04', '05', '06', '07', '08', '10', '11'
$ceil = '22', '23'
$baked = 0
$objects = @()
foreach ($png in (Get-ChildItem -LiteralPath $objOut -Filter '*.png' | Where-Object { $_.Name -match '^\d\d_' } | Sort-Object Name)) {
    $id = $png.BaseName
    $num = $id.Substring(0, 2)
    try { Convert-Picture $png.FullName (Join-Path $assets "obj\$id.jpg") 900 85 }
    catch { Write-Warning "skipped $($png.Name): $($_.Exception.Message)"; continue }
    $bakedGlb = Join-Path $root "out_3d\objects\$id.glb"
    if (Test-Path -LiteralPath $bakedGlb) { $baked++ }
    $glb = Copy-Model @($bakedGlb, (Join-Path $objOut "glb\$id.glb")) "$id.glb"
    if (-not $glb) { Write-Warning "no 3D model for $id" }
    $kind = if ($wall -contains $num) { 'wall' } elseif ($ceil -contains $num) { 'ceil' } else { 'free' }
    $entry = [ordered]@{ id = $id; num = $num; hero = "assets/obj/$id.jpg"; glb = $glb; kind = $kind; ref = $null }
    if ($refSuffix.ContainsKey($num) -and $refDone.ContainsKey($refSuffix[$num])) { $entry.ref = $refDone[$refSuffix[$num]] }
    $objects += $entry
}

# ---- scene renders -------------------------------------------------------------------------------
function Convert-Scenes([string]$dir, [string]$prefix) {
    $list = @()
    if (Test-Path -LiteralPath $dir) {
        foreach ($png in (Get-ChildItem -LiteralPath $dir -Filter 'render_*.png' | Sort-Object { $_.Name -notmatch 'Overview' }, Name)) {
            $name = $png.BaseName -replace '^render_', ''
            try {
                Convert-Picture $png.FullName (Join-Path $assets "scene\${prefix}_$name.jpg") 1600 84
                $list += [ordered]@{ name = $name; src = "assets/scene/${prefix}_$name.jpg" }
            } catch { Write-Warning "skipped $($png.Name): $($_.Exception.Message)" }
        }
    }
    return , $list
}
$lobbyRenders = Convert-Scenes (Join-Path $root 'out_lobby') 'lobby'
$lobbyBaked = Join-Path $root 'out_3d\lobby.glb'
$lobbyGlb = Copy-Model @($lobbyBaked, (Join-Path $root 'out_lobby\lobby.glb')) 'lobby.glb'
$poster = @($lobbyRenders | Where-Object { $_.name -eq 'Cam_Lounge' })[0]
if (-not $poster -and $lobbyRenders.Count) { $poster = $lobbyRenders[0] }

# ---- data.js -------------------------------------------------------------------------------------
$data = [ordered]@{
    objects   = $objects
    lobby     = [ordered]@{
        photo   = $(if (Test-Path -LiteralPath $lobbyPhoto) { 'assets/ref/lobby360.jpg' } else { $null })
        glb     = $lobbyGlb
        poster  = $(if ($poster) { $poster.src } else { $null })
        renders = $lobbyRenders
    }
}
$json = $data | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText((Join-Path $viewer 'data.js'), "// Generated by make_viewer.ps1. Do not edit by hand.`r`nwindow.VIEWER_DATA = $json;`r`n", (New-Object System.Text.UTF8Encoding $false))

$files = Get-ChildItem -LiteralPath $viewer -Recurse -File
$with3d = @($objects | Where-Object { $_.glb }).Count
'viewer: {0} files, {1:N1} MiB | objects {2} (3D {3}, baked {4}) | lobby renders {5} | lobby 3D {6}' -f `
    $files.Count, (($files | Measure-Object Length -Sum).Sum / 1MB), $objects.Count, $with3d, $baked, $lobbyRenders.Count,
    $(if (-not $lobbyGlb) { 'no' } elseif (Test-Path -LiteralPath $lobbyBaked) { 'baked' } else { 'plain' })
