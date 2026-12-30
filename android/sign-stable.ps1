# Run only on a trusted Windows signing machine after reviewing and building the source.
[CmdletBinding()]
param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'app\build\stable'),
    [string]$KeyDirectory = (Join-Path $env:LOCALAPPDATA 'DeskTerminalSigning')
)
$ErrorActionPreference = 'Stop'
$apk = Join-Path $PSScriptRoot 'app\build\outputs\apk\release\app-release-unsigned.apk'
$pin = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'stable.sha256') -Raw).Trim()
$key = Join-Path $KeyDirectory 'stable.p12'
$secret = Join-Path $KeyDirectory 'stable.dpapi'
$package = 'io.github.mattore51.deskterminal.stable'
if ($pin -cnotmatch '^[a-f0-9]{64}$' -or !(Test-Path -LiteralPath $key) -or !(Test-Path -LiteralPath $secret)) {
    throw 'The stable signing identity is unavailable. Restore it. Never generate a replacement.'
}
$details = aapt dump badging $apk
if ($LASTEXITCODE -or $details[0] -notmatch "^package: name='$([regex]::Escape($package))' versionCode='([1-9][0-9]{0,8})'" -or
    !($details -contains "native-code: 'arm64-v8a'") -or $details -contains 'application-debuggable') {
    throw 'Expected a stable, nondebuggable ARM64 APK.'
}
$code = $Matches[1]
$null = New-Item -ItemType Directory -Force -Path $OutputDirectory
$name = "DeskTerminal-android-$code-arm64.apk"
$out = Join-Path $OutputDirectory $name
if ((Test-Path -LiteralPath $out) -or (Test-Path -LiteralPath "$out.sha256")) {
    throw 'Choose a new output directory. Existing files will not be replaced.'
}
zipalign -c -P 16 4 $apk
if ($LASTEXITCODE) {throw 'APK alignment failed'}
$stage = Join-Path $OutputDirectory ("sign-" + [guid]::NewGuid() + ".apk")
try {
    $env:DESK_LOCAL_SIGN_SECRET = [System.Net.NetworkCredential]::new('', ((Get-Content -LiteralPath $secret) | ConvertTo-SecureString)).Password
    $encoded = (keytool -exportcert -alias desk -keystore $key -storepass:env DESK_LOCAL_SIGN_SECRET -rfc | Where-Object {$_ -notlike '-----*'}) -join ''
    if ($LASTEXITCODE) {throw 'Cannot open stable identity'}
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $fingerprint = [BitConverter]::ToString($sha.ComputeHash([Convert]::FromBase64String($encoded))).Replace('-', '').ToLowerInvariant()
    if ($fingerprint -cne $pin) {throw 'Stable certificate mismatch'}
    apksigner sign --ks $key --ks-key-alias desk --ks-pass env:DESK_LOCAL_SIGN_SECRET --v4-signing-enabled false --out $stage $apk
    if ($LASTEXITCODE) {throw 'Signing failed'}
} finally {
    Remove-Item Env:DESK_LOCAL_SIGN_SECRET -ErrorAction SilentlyContinue
}
$result = apksigner verify --verbose --print-certs $stage
if ($LASTEXITCODE -or !($result -contains 'Number of signers: 1') -or !($result -contains "Signer #1 certificate SHA-256 digest: $pin")) {
    throw 'APK signature check failed'
}
Move-Item -LiteralPath $stage -Destination $out
$hash = (Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $name" | Out-File -FilePath "$out.sha256" -Encoding ascii -NoClobber
Write-Output "Verified $package, build $code, tag android-stable-$code"
Write-Output "$hash  $name"
