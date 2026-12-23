# gonder.ps1 - PetSimulator kaynagini GIT OLMADAN GitHub REST API ile yukler.
# Sifre bu dosyada YOK. NexVM sifre kasasi kullanilir:
#   nexVM-main\auth\verifier.txt (salt:hash) + auth\github.dat (AES sifreli token)
# Kullanim: gonder.bat
$ErrorActionPreference = "Stop"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
Add-Type -AssemblyName System.Net.Http

$SourceDir = $PSScriptRoot
$NexVmRoot = "C:\Users\ogrenci\Sandbox\nexVM-main\nexVM-main"
$AuthDir = Join-Path $NexVmRoot "auth"
$VerifierFile = Join-Path $AuthDir "verifier.txt"
$DataFile = Join-Path $AuthDir "github.dat"
$Owner = "anomalydevv"
$Repo = "PetSimulator"
$Api = "https://api.github.com"

function H256([string]$s) {
  $b = [System.Text.Encoding]::UTF8.GetBytes($s)
  $h = [System.Security.Cryptography.SHA256]::Create().ComputeHash($b)
  return -join ($h | ForEach-Object { $_.ToString("x2") })
}
function Read-Plain([string]$prompt) {
  $ss = Read-Host -AsSecureString $prompt
  $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss)
  try { return [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
  finally { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
function Key-Bytes([string]$pw, [string]$salt) {
  return [System.Security.Cryptography.SHA256]::Create().ComputeHash(
    [System.Text.Encoding]::UTF8.GetBytes($pw + $salt))
}
function Git-Blob-Sha([byte[]]$bytes) {
  $prefix = [System.Text.Encoding]::ASCII.GetBytes("blob " + $bytes.Length + "`0")
  $all = New-Object byte[] ($prefix.Length + $bytes.Length)
  [Array]::Copy($prefix, 0, $all, 0, $prefix.Length)
  [Array]::Copy($bytes, 0, $all, $prefix.Length, $bytes.Length)
  $h = [System.Security.Cryptography.SHA1]::Create().ComputeHash($all)
  return (-join ($h | ForEach-Object { $_.ToString("x2") }))
}

if (-not (Test-Path -LiteralPath $VerifierFile)) { Write-Host "Sifre kasasi yok: $VerifierFile"; exit 1 }
if (-not (Test-Path -LiteralPath $DataFile)) { Write-Host "github.dat yok: $DataFile"; exit 1 }

$vf = ((Get-Content -LiteralPath $VerifierFile -Raw).Trim()).Split(":")
$salt = $vf[0]; $vh = $vf[1]
$pw = $null
for ($i = 1; $i -le 3; $i++) {
  $pw = Read-Plain "Sifre"
  if ((H256($salt + $pw)) -cne $vh) {
    Write-Host ("Hatali sifre (" + $i + "/3).")
    $pw = $null
    if ($i -ge 3) { exit 1 }
  } else { break }
}

$df = ((Get-Content -LiteralPath $DataFile -Raw).Trim()).Split(":")
$iv = [System.Convert]::FromBase64String($df[1])
$ct = [System.Convert]::FromBase64String($df[2])
$key = Key-Bytes $pw $salt
$pw = $null
$aes = [System.Security.Cryptography.Aes]::Create()
$aes.Key = $key; $aes.IV = $iv; $aes.Mode = "CBC"; $aes.Padding = "PKCS7"
$token = [System.Text.Encoding]::UTF8.GetString($aes.CreateDecryptor().TransformFinalBlock($ct, 0, $ct.Length))
$aes.Dispose(); $key = $null; $ct = $null
Write-Host "Kilit acildi."

$headers = @{
  Authorization = "token $token"
  "User-Agent" = "PetSimulatorUploader"
  Accept = "application/vnd.github+json"
}

function Invoke-Api([string]$Method, [string]$Path, $Body = $null) {
  $uri = $Api + $Path
  if ($null -ne $Body) {
    $json = $Body | ConvertTo-Json -Depth 8 -Compress
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers -Body $bytes -ContentType "application/json; charset=utf-8"
  }
  return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers
}

# 1) Repo var mi? Yoksa olustur (git gerekmez).
$repoInfo = $null
try {
  $repoInfo = Invoke-Api "GET" "/repos/$Owner/$Repo"
} catch {
  Write-Host "Repo bulunamadi, GitHub'da olusturuluyor: $Owner/$Repo"
  try {
    Invoke-Api "POST" "/user/repos" @{ name = $Repo; private = $false } | Out-Null
    $repoInfo = Invoke-Api "GET" "/repos/$Owner/$Repo"
  } catch {
    Write-Host ("Repo olusturulamadi: " + $_.Exception.Message); exit 1
  }
}
$Branch = "main"
if ($repoInfo -and $repoInfo.default_branch) { $Branch = [string]$repoInfo.default_branch }
Write-Host ("Repo hazir: " + $Owner + "/" + $Repo + " (" + $Branch + ")")

# 2) Mevcut dosya sha haritasi (yalnizca degisenleri yuklemek icin)
$remote = @{}
try {
  $tree = Invoke-Api "GET" "/repos/$Owner/$Repo/git/trees/$Branch`?recursive=1"
  foreach ($item in $tree.tree) {
    if ($item.type -eq "blob") { $remote[[string]$item.path] = [string]$item.sha }
  }
} catch { }

# 3) Kaynak dosyalari topla
$skipDirs = @("__pycache__", ".git", "logs", "screenshots", ".cache", "data")
$skipExt = @(".pyc", ".log", ".tmp")
$files = New-Object System.Collections.Generic.List[System.IO.FileInfo]
function Collect-Files([string]$dir) {
  foreach ($f in [System.IO.Directory]::GetFiles($dir)) {
    $fi = New-Object System.IO.FileInfo($f)
    if ($skipExt -contains $fi.Extension.ToLower()) { continue }
    $files.Add($fi)
  }
  foreach ($d in [System.IO.Directory]::GetDirectories($dir)) {
    $name = [System.IO.Path]::GetFileName($d)
    if ($skipDirs -contains $name) { continue }
    Collect-Files $d
  }
}
Collect-Files $SourceDir

function Rel-Path([string]$full) {
  $rel = $full.Substring($SourceDir.Length).TrimStart("\", "/")
  $parts = $rel -split "[\\/]"
  $enc = @()
  foreach ($p in $parts) { $enc += [uri]::EscapeDataString($p) }
  return ($enc -join "/")
}

$uploaded = 0; $skipped = 0; $failed = 0
$first = $true
foreach ($fi in $files) {
  $rel = $fi.FullName.Substring($SourceDir.Length).TrimStart("\", "/").Replace("\", "/")
  $bytes = [System.IO.File]::ReadAllBytes($fi.FullName)
  $blobSha = Git-Blob-Sha $bytes
  if ($remote.ContainsKey($rel) -and $remote[$rel] -eq $blobSha) {
    $skipped++
    continue
  }
  $apiPath = Rel-Path $fi.FullName
  $body = @{
    message = "PetSimulator guncellemesi: " + $fi.Name
    content = [System.Convert]::ToBase64String($bytes)
  }
  if ($remote.ContainsKey($rel)) { $body["sha"] = $remote[$rel] }
  if (-not $first) { $body["branch"] = $Branch }
  $ok = $false
  for ($try = 1; $try -le 3; $try++) {
    try {
      Invoke-Api "PUT" "/repos/$Owner/$Repo/contents/$apiPath" $body | Out-Null
      $ok = $true; break
    } catch {
      $msg = $_.Exception.Message
      if ($try -eq 3) { Write-Host ("HATA " + $rel + ": " + $msg); $failed++ }
      else { Start-Sleep -Milliseconds 1500 }
    }
  }
  if ($ok) {
    $uploaded++
    if ($first) { $first = $false }
    Write-Host ("Yuklendi: " + $rel + " (" + $bytes.Length + " bayt)")
    Start-Sleep -Milliseconds 350
  }
}

$token = $null
[System.GC]::Collect()
Write-Host ("Bitti. Yuklenen: " + $uploaded + " | Degismeyen: " + $skipped + " | Hata: " + $failed)
Write-Host ("Repo: https://github.com/" + $Owner + "/" + $Repo)
if ($failed -gt 0) { exit 1 }
