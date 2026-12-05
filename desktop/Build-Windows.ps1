param(
    [string]$AuditRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) 'Zw 229-15 a 3C 273 - Studio.exe')
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $AuditRoot).Path
$report = Join-Path $root 'VERIFICATION.md'
$provenance = Join-Path $root 'data/provenance.json'
$primaryCatalogue = Get-Content -Raw -Encoding UTF8 -LiteralPath $provenance | ConvertFrom-Json
$entries = $primaryCatalogue.products
$reportLines = Get-Content -Encoding UTF8 -LiteralPath $report
$segmentsPath = Join-Path $root 'data/prepared/segments.json'
$segments = Get-Content -Raw -Encoding UTF8 -LiteralPath $segmentsPath | ConvertFrom-Json
$fourierPath = Join-Path $root 'data/fourier/fourier.json'
# Parentheses unroll the JSON array, so Windows PowerShell 5.1 filters item by item like PowerShell 7.
$fourier = @((Get-Content -Raw -Encoding UTF8 -LiteralPath $fourierPath | ConvertFrom-Json) |
    Where-Object { $_.hann -eq $false })
$releasePath = Join-Path $root 'data/release-audit.json'
$release = Get-Content -Raw -Encoding UTF8 -LiteralPath $releasePath | ConvertFrom-Json
$mathPath = Join-Path $root 'data/mathematics/mathematics.json'
$math = Get-Content -Raw -Encoding UTF8 -LiteralPath $mathPath | ConvertFrom-Json
$quarters = @{}
$pass = [char]0x2705
$resources = @("/resource:$provenance,provenance.json", "/resource:$segmentsPath,segments.json",
               "/resource:$releasePath,release-audit.json",
               "/resource:$mathPath,mathematics.json")
if (-not $entries) { throw 'No audited Kepler products were found.' }
if ($segments.Count -ne $entries.Count) { throw 'Run the stage-two preparation first.' }
if ($fourier.Count -ne $entries.Count) { throw 'Run the stage-three verification first.' }
if (-not $math.topics) { throw 'Run the stage-four preparation first.' }
if ($release.passes -lt 10 -or $release.files -ne $entries.Count -or
    $release.fresh_archive_matches -ne $entries.Count) {
    throw 'The real-data release audit is incomplete.'
}
foreach ($asset in $release.assets) {
    $relative = [string]$asset.path
    if ($relative -notmatch '^(data/[A-Za-z0-9_./-]+|MATH\.md|VERIFICATION\.md)$' -or
        $relative.Split('/') -contains '..') { throw "Invalid release asset path: $relative" }
    if ((Get-FileHash -LiteralPath (Join-Path $root $relative) -Algorithm SHA256).Hash -ne $asset.sha256) {
        throw "Release asset has changed: $relative"
    }
}
if ((Get-FileHash -LiteralPath (Join-Path $root 'MATH.md') -Algorithm SHA256).Hash -ne $math.source_sha256) {
    throw 'MATH.md changed. Regenerate the Mathematics view.'
}

function Get-GraphResource($result, [string]$directory, [string]$prefix) {
    $name = [string]$result.graph_name
    if ($name -notmatch '^[A-Za-z0-9_]+\.png$') { throw "Invalid graph name: $name" }
    $file = (Resolve-Path -LiteralPath (Join-Path $directory $name)).Path
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $result.png_sha256) {
        throw "FFT graph hash mismatch: $name"
    }
    "/resource:$file,$prefix$name"
}

foreach ($topic in $math.topics) {
    $image = [pscustomobject]@{ graph_name = $topic.image; png_sha256 = $topic.sha256 }
    $resources += Get-GraphResource $image (Join-Path $root 'data/mathematics') 'M_'
}

foreach ($entry in $entries) {
    $quarter = [int]$entry.quarter
    $product = [string]$entry.product
    $prefix = $entry.sha256.Substring(0, 8)
    $row = @($reportLines | Where-Object { $_.StartsWith("| $product |") })
    if ($row.Count -ne 1 -or $quarters.ContainsKey($quarter)) {
        throw "Missing or duplicate audit record for $product."
    }
    $columns = $row[0].Split('|')
    if (-not $columns[2].Contains($prefix) -or
        @($columns[2..6] | Where-Object { -not $_.Trim().StartsWith([string]$pass) }).Count) {
        throw "Checks 1 to 5 must pass before packaging $product."
    }
    $fits = Join-Path $root "data/fits/$product"
    if ((Get-FileHash -LiteralPath $fits -Algorithm SHA256).Hash -ne $entry.sha256) {
        throw "FITS SHA-256 mismatch: $product."
    }
    $plot = (Resolve-Path -LiteralPath (Join-Path $root ('data/audit/Q{0:00}_SAP.png' -f $quarter))).Path
    $segment = @($segments | Where-Object { $_.quarter -eq $quarter })
    if ($segment.Count -ne 1 -or $segment[0].fits_sha256 -ne $entry.sha256 -or $segment[0].segment_count -lt 2) {
        throw "The prepared curve for Q$quarter does not match the verified FITS file."
    }
    $preparedPlot = (Resolve-Path -LiteralPath (Join-Path $root ('data/prepared/Q{0:00}_prepared.png' -f $quarter))).Path
    if ((Get-FileHash -LiteralPath $preparedPlot -Algorithm SHA256).Hash -ne $segment[0].png_sha256) {
        throw "The prepared graph for Q$quarter has changed. Regenerate stage two."
    }
    $resources += "/resource:$plot,Q$quarter.png"
    $resources += "/resource:$preparedPlot,PreparedQ$quarter.png"
    $transforms = @($fourier | Where-Object quarter -eq $quarter)
    if ($transforms.Count -ne 1) {
        throw "Expected one verified FFT for Q$quarter."
    }
    $result = $transforms[0]
    if ($result.fits_sha256 -ne $entry.sha256 -or $result.sample_count -ne $segment[0].segment_count) {
        throw "FFT metadata does not match the verified FITS and segment for Q$quarter."
    }
    $resources += Get-GraphResource $result (Join-Path $root 'data/fourier') 'F_'
    $quarters[$quarter] = $true
}


$tessRoot = Join-Path $root 'data/tess-3c273'
$tessPath = Join-Path $tessRoot 'comparison.json'
$tess = Get-Content -Raw -Encoding UTF8 -LiteralPath $tessPath | ConvertFrom-Json
$footprint = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $tessRoot 'coverage.json') | ConvertFrom-Json
$covered = @($footprint.results | ForEach-Object { [int]$_.sector } | Sort-Object)
$calculated = @($tess.records | ForEach-Object { [int]$_.sector } | Sort-Object)
if ($tess.passes -lt 10 -or -not $covered.Count -or (Compare-Object $covered $calculated)) {
    throw 'The verified TESS products do not match the TESScut footprints.'
}
foreach ($record in $tess.records) {
    $source = @($entries | Where-Object quarter -eq $record.kepler_quarter)
    if ($source.Count -ne 1 -or $source[0].sha256 -ne $record.kepler_sha256 -or
        $record.match_seconds -gt $record.tess_matched.cadence_days * 86400 / 2) {
        throw "The Kepler source or matched duration does not match S$($record.sector)."
    }
    foreach ($item in @(@{name=$record.tess_file; sha=$record.tess_sha256},
                        @{name=$record.repeat_file; sha=$record.repeat_sha256})) {
        if ($item.name -notmatch '^[A-Za-z0-9_]+\.fits$' -or
            (Get-FileHash -LiteralPath (Join-Path $tessRoot $item.name) -Algorithm SHA256).Hash -ne $item.sha) {
            throw "TESS FITS hash mismatch for S$($record.sector): $($item.name)."
        }
    }
    foreach ($mode in @('full', 'matched')) {
        $fit = $record.log_fits.$mode
        $kepler = $record."kepler_$mode"
        $tessSpectrum = $record."tess_$mode"
        if ($null -eq $fit -or $fit.minimum_frequency -ne [Math]::Max($kepler.resolution, $tessSpectrum.resolution) -or
            $fit.maximum_frequency -ne [Math]::Min($kepler.nyquist, $tessSpectrum.nyquist) -or
            $fit.minimum_frequency -ge $fit.maximum_frequency) {
            throw "Incorrect log power band for S$($record.sector) ($mode). Run prepare_tess_comparison.py."
        }
        foreach ($line in @($fit.kepler, $fit.tess)) {
            if ($line.points -lt 3 -or $null -eq $line.slope -or $null -eq $line.intercept -or
                [double]::IsInfinity($line.slope) -or [double]::IsNaN($line.slope) -or
                [double]::IsInfinity($line.intercept) -or [double]::IsNaN($line.intercept) -or
                $null -eq $line.slope_stderr -or $line.slope_stderr -lt 0 -or
                [double]::IsInfinity($line.slope_stderr) -or [double]::IsNaN($line.slope_stderr)) {
                throw "Incorrect log power fit for S$($record.sector) ($mode)."
            }
        }
    }
    foreach ($key in @('full','matched','curve','log_full','log_matched')) {
        $resources += Get-GraphResource $record.images.$key $tessRoot 'Pair_'
    }
}
function Test-FiniteNumber($value) {
    $null -ne $value -and -not [double]::IsInfinity($value) -and -not [double]::IsNaN($value)
}

$averaged = $tess.averaged
if ($null -eq $averaged -or $averaged.passes -ne 10 -or
    $averaged.bootstrap_replicates -ne 1000 -or $averaged.bootstrap_seed -ne 6932990 -or
    $averaged.numeric_sha256 -notmatch '^[a-f0-9]{64}$') {
    throw 'The Bartlett comparison is missing an audited 1,000-draw bootstrap.'
}
$group = $averaged.rectangular
if ($null -eq $group -or $group.minimum_frequency -le 0 -or
    $group.minimum_frequency -ge $group.maximum_frequency -or
    $group.datasets.kepler.n -ne 49) {
    throw 'Invalid averaged comparison band.'
}
foreach ($key in @('kepler','s46','s91')) {
    $dataset = $group.datasets.$key
    $fit = $dataset.fit
    $bins = [Math]::Floor($dataset.n / 2) + 1
    if ($dataset.m -lt 2 -or $dataset.delta_f -le 0 -or $dataset.duration_days -le 0 -or
        $dataset.intervals.Count -ne $dataset.m -or $dataset.frequency.Count -ne $bins -or
        $dataset.mean.Count -ne $bins -or $dataset.sem.Count -ne $bins -or $dataset.std.Count -ne $bins -or
        $dataset.audit.max_parseval_relative -ge 1e-10 -or
        $dataset.audit.max_dft_error -gt 1e-8 -or $dataset.audit.max_scipy_error -gt 1e-8 -or
        $null -eq $fit.c_identified -or $fit.c -le 0 -or $fit.sigma_boot -le 0 -or
        -not (Test-FiniteNumber $fit.a) -or -not (Test-FiniteNumber $fit.log_n) -or
        -not (Test-FiniteNumber $fit.log_c) -or -not (Test-FiniteNumber $fit.p16) -or
        -not (Test-FiniteNumber $fit.median) -or -not (Test-FiniteNumber $fit.p84) -or
        $fit.p16 -gt $fit.median -or $fit.median -gt $fit.p84) {
        throw "Invalid averaged PSD or fit: $key."
    }
    if ($key -ne 'kepler') {
        $difference = $group.contrasts.$key
        if ($null -eq $difference.interpretable -or
            -not (Test-FiniteNumber $difference.separation_sigma) -or $difference.separation_sigma -lt 0 -or
            [Math]::Abs($dataset.duration_days - $group.datasets.kepler.duration_days) -gt $dataset.step_days / 2) {
            throw "Invalid averaged spectrum comparison: $key."
        }
        $resources += Get-GraphResource $group.images.$key $tessRoot 'Pair_'
    }
}

$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$manifest = Join-Path $PSScriptRoot 'Studio.manifest'
$sources = @('QuasarPulse.cs','MathematicsPanel.cs','StudioTheme.cs') |
    ForEach-Object { Join-Path $PSScriptRoot $_ }
$outputDirectory = Split-Path -Parent ([IO.Path]::GetFullPath($OutputPath))
$packagedFourier = Join-Path $outputDirectory ([IO.Path]::GetRandomFileName())
$packagedComparison = Join-Path $outputDirectory ([IO.Path]::GetRandomFileName())
try {
    # Keep the optional research calculation in the audited workspace only.
    $averaged.PSObject.Properties.Remove('hann')
    [IO.File]::WriteAllText($packagedComparison, (ConvertTo-Json -InputObject $tess -Depth 20 -Compress))
    [IO.File]::WriteAllText($packagedFourier, (ConvertTo-Json -InputObject $fourier -Depth 10 -Compress))
    $resources += "/resource:$packagedComparison,comparison.json", "/resource:$packagedFourier,fourier.json"
    & $compiler /nologo /target:winexe /optimize+ /codepage:65001 "/win32manifest:$manifest" "/out:$OutputPath" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll $resources $sources
    if ($LASTEXITCODE -ne 0) { throw "C# compilation failed ($LASTEXITCODE)." }
} finally {
    [IO.File]::Delete($packagedFourier)
    [IO.File]::Delete($packagedComparison)
}
