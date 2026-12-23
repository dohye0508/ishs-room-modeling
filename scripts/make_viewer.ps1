# Builds modeling/viewer/assets and modeling/viewer/data.js from the current renders.
# Re-runnable. ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
#   powershell -ExecutionPolicy Bypass -File modeling\make_viewer.ps1
# Optional: -ObjSpinDir / -LobbySpinDir point at other turntable folders (used for testing).
param(
    [string]$ObjSpinDir = '',
    [string]$LobbySpinDir = '',
    [string]$RefDir = '',
    [string]$Lobby360 = '',
    [string]$Logo = '',
    [int]$Cell = 640,
    [double]$BudgetMiB = 80,
    [string]$Blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = $PSScriptRoot
$viewer = Join-Path $root 'viewer'
$assets = Join-Path $viewer 'assets'
$objOut = Join-Path $root 'out_objects'
if (-not $ObjSpinDir) { $ObjSpinDir = Join-Path $objOut 'spin' }
if (-not $LobbySpinDir) { $LobbySpinDir = Join-Path $root 'out_lobby\spin' }
$refPrefix = 'KakaoTalk_20261223_131416536'
if (-not $RefDir) {
    $hit = Get-ChildItem (Join-Path $env:USERPROFILE 'Downloads') -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "$refPrefix.jpg") } | Select-Object -First 1
    if ($hit) { $RefDir = $hit.FullName }
}

foreach ($d in 'obj', 'spin', 'scene', 'ref') { New-Item -ItemType Directory -Force (Join-Path $assets $d) | Out-Null }
# Generated folders are rebuilt from scratch so a removed render never lingers in the published page.
foreach ($d in 'obj', 'spin', 'scene') { Get-ChildItem (Join-Path $assets $d) -File | Remove-Item -Force }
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

# Packs the given frame files into one sheet of $cw x $ch cells, $cols per row.
function New-Sheet($files, [string]$dst, [int]$cw, [int]$ch, [int]$cols, [int]$quality) {
    $rows = [int][math]::Ceiling($files.Count / $cols)
    $sheet = New-Object System.Drawing.Bitmap ($cw * $cols), ($ch * $rows)
    $g = [System.Drawing.Graphics]::FromImage($sheet)
    $g.InterpolationMode = 'HighQualityBicubic'
    $g.Clear([System.Drawing.Color]::FromArgb(150, 152, 156))
    for ($i = 0; $i -lt $files.Count; $i++) {
        $f = Read-Bitmap $files[$i].FullName
        $g.DrawImage($f, ($i % $cols) * $cw, [int][math]::Floor($i / $cols) * $ch, $cw, $ch)
        $f.Dispose()
    }
    $g.Dispose()
    Save-Jpeg $sheet $dst $quality
    $sheet.Dispose()
}

# Turntable of one folder -> one sheet per elevation. Frames are e{E}_a{AA}.jpg (E = 0 lowest view), or the
# older single-row f00.jpg ... Returns $null when there are no frames.
function New-Spin([string]$dir, [string]$name, [int]$cw, [int]$ch, [bool]$loopDefault) {
    if (-not (Test-Path -LiteralPath $dir)) { return $null }
    $all = @(Get-ChildItem -LiteralPath $dir -File)
    $levels = @()
    $grid = @($all | Where-Object { $_.Name -match '^e\d+_a\d+\.(jpg|jpeg|png)$' })
    if ($grid.Count -ge 2) {
        foreach ($grp in ($grid | Group-Object { [int]($_.Name -replace '^e(\d+)_.*$', '$1') } | Sort-Object { [int]$_.Name })) {
            $levels += , @($grp.Group | Sort-Object Name)
        }
    } else {
        $flat = @($all | Where-Object { $_.Name -match '^f\d+\.(jpg|jpeg|png)$' } | Sort-Object Name)
        if ($flat.Count -lt 2) { return $null }
        $levels += , $flat
    }
    $az = ($levels | ForEach-Object { $_.Count } | Measure-Object -Minimum).Minimum
    if ($az -lt 2) { return $null }
    $loop = $loopDefault
    $meta = Join-Path $dir 'meta.json'
    if (Test-Path -LiteralPath $meta) {
        try { $m = Get-Content -LiteralPath $meta -Raw | ConvertFrom-Json; if ($null -ne $m.loop) { $loop = [bool]$m.loop } } catch { }
    }
    $cols = [int][math]::Ceiling([math]::Sqrt($az))
    $sheets = @()
    for ($e = 0; $e -lt $levels.Count; $e++) {
        $files = @($levels[$e] | Select-Object -First $az)
        New-Sheet $files (Join-Path $assets "spin\${name}_e$e.jpg") $cw $ch $cols 80
        $sheets += "assets/spin/${name}_e$e.jpg"
    }
    return [ordered]@{ sheets = $sheets; az = [int]$az; el = $levels.Count; loop = $loop; cw = $cw; ch = $ch; cols = $cols }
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
# Wall-mounted objects are swept through a partial arc, so their turntable must not wrap around.
$noLoop = '01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11'
function Build-Objects([int]$cw) {
    $ch = [int]($cw * 3 / 4)
    Get-ChildItem (Join-Path $assets 'spin') -File | Remove-Item -Force
    $list = @()
    foreach ($png in (Get-ChildItem -LiteralPath $objOut -Filter '*.png' | Where-Object { $_.Name -match '^\d\d_' } | Sort-Object Name)) {
        $id = $png.BaseName
        $num = $id.Substring(0, 2)
        try { Convert-Picture $png.FullName (Join-Path $assets "obj\$id.jpg") 900 85 }
        catch { Write-Warning "skipped $($png.Name): $($_.Exception.Message)"; continue }
        $spin = $null
        try { $spin = New-Spin (Join-Path $ObjSpinDir $id) $id $cw $ch ($noLoop -notcontains $num) }
        catch { Write-Warning "no turntable for ${id}: $($_.Exception.Message)" }
        $entry = [ordered]@{ id = $id; num = $num; hero = "assets/obj/$id.jpg"; spin = $spin; ref = $null }
        if ($refSuffix.ContainsKey($num) -and $refDone.ContainsKey($refSuffix[$num])) { $entry.ref = $refDone[$refSuffix[$num]] }
        $list += $entry
    }
    return , $list
}
function Get-ViewerMiB { return ((Get-ChildItem -LiteralPath $viewer -Recurse -File | Measure-Object Length -Sum).Sum / 1MB) }
$objects = Build-Objects $Cell
# Over budget: rebuild the turntables with smaller cells (lobby sheet and scenes add roughly 8 MiB on top).
foreach ($smaller in 512, 448) {
    if ((Get-ViewerMiB) + 8 -le $BudgetMiB -or $smaller -ge $Cell) { continue }
    $Cell = $smaller
    $objects = Build-Objects $Cell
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
$lobbySpin = $null
try { $lobbySpin = New-Spin $LobbySpinDir 'lobby' 800 600 $true } catch { Write-Warning "no lobby turntable: $($_.Exception.Message)" }

# ---- data.js -------------------------------------------------------------------------------------
$data = [ordered]@{
    objects   = $objects
    lobby     = [ordered]@{
        photo   = $(if (Test-Path -LiteralPath $lobbyPhoto) { 'assets/ref/lobby360.jpg' } else { $null })
        spin    = $lobbySpin
        renders = $lobbyRenders
    }
}
$json = $data | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText((Join-Path $viewer 'data.js'), "// Generated by make_viewer.ps1. Do not edit by hand.`r`nwindow.VIEWER_DATA = $json;`r`n", (New-Object System.Text.UTF8Encoding $false))

$files = Get-ChildItem -LiteralPath $viewer -Recurse -File
$spun = @($objects | Where-Object { $_.spin }).Count
$full = @($objects | Where-Object { $_.spin -and $_.spin.el -ge 2 }).Count
'viewer: {0} files, {1:N1} MiB | objects {2} (turntables {3}, with up/down {4}, cell {5}) | lobby renders {6} | lobby look-around {7}' -f `
    $files.Count, (($files | Measure-Object Length -Sum).Sum / 1MB), $objects.Count, $spun, $full, $Cell, $lobbyRenders.Count,
    $(if ($lobbySpin) { "$($lobbySpin.az) frames" } else { 'no' })
