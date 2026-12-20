#Requires -Version 5.1
<#
.SYNOPSIS
保存已在本机确认过的米砂「胧夜弥纱」自动跟随偏好。
.DESCRIPTION
在宿舍穿上睡衣并在独立面板成功「确认睡衣」后，正常退出游戏、管理器和独立面板。
工具只核对本机模组和确认回执，不检测进程，不验证购买记录，也不启用模组。
建议先用 -WhatIf 检查。备份包含上次会话信息，仅供本机还原，请勿分享。
.EXAMPLE
.\tools\Save-MetsaPreference.ps1 -Root 'D:\AzurLuaModLoader' -WhatIf
#>
[CmdletBinding(SupportsShouldProcess=$true)]
param(
    [Parameter(Mandatory=$true)]
    [ValidateNotNullOrEmpty()]
    [string]$Root
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$id = 'atelier.metsa.retarget'
$choice = 'metsa_107004_11a'
$utf8 = [Text.UTF8Encoding]::new($false,$true)
$unicode = [Text.UnicodeEncoding]::new($false,$true,$true)

function Assert-PlainPath([string]$Path, [bool]$Directory) {
    $flags = [IO.File]::GetAttributes($Path)
    if (($flags -band [IO.FileAttributes]::ReparsePoint) -or
        [bool]($flags -band [IO.FileAttributes]::Directory) -ne $Directory) {
        throw "路径类型不符或包含重解析点：$Path"
    }
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.FullName -ine $Path -or $item.LinkType) {
        throw "拒绝路径重定向或链接：$Path"
    }
}

function Read-LocalText([string]$Path, [int]$Limit) {
    Assert-PlainPath $Path $false
    $s = [IO.File]::Open($Path,'Open','Read','Read')
    try {
        if ($s.Length -lt 1 -or $s.Length -gt $Limit) { throw "文件大小异常：$Path" }
        $bytes = [byte[]]::new($s.Length)
        $offset = 0
        while ($offset -lt $bytes.Length) {
            $count = $s.Read($bytes,$offset,$bytes.Length-$offset)
            if ($count -eq 0) { throw "文件读取不完整：$Path" }
            $offset += $count
        }
    } finally { $s.Dispose() }
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 255 -and $bytes[1] -eq 254) {
        $text = $unicode.GetString($bytes,2,$bytes.Length-2)
    } else {
        $skip = 0
        if ($bytes.Length -ge 3 -and $bytes[0] -eq 239 -and $bytes[1] -eq 187 -and $bytes[2] -eq 191) { $skip=3 }
        $text = $utf8.GetString($bytes,$skip,$bytes.Length-$skip)
    }
    if ($text -match '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F\uFEFF\u2028\u2029]|\r(?!\n)') {
        throw "控制字符或换行异常：$Path"
    }
    return $text
}

function Read-PreferenceIni([string]$Text, [string]$Required) {
    $sections = @{}
    $values = @{}
    $section = ''
    $remove = @('session','revision','action','nonce','confirmed_session')
    $result = [Collections.Generic.List[string]]::new()
    foreach ($line in [regex]::Split($Text,'\r?\n')) {
        $trim = $line.Trim()
        if ($trim -match '^\[([a-zA-Z0-9_.-]+)\]$') {
            $section = $Matches[1]
            if ($sections.ContainsKey($section) -or ($Required -eq 'mod' -and $section -cne 'mod')) {
                throw 'INI 包含重复或无效分区。'
            }
            $sections[$section] = $true
            $result.Add($line)
            if ($Required -eq 'options' -and $section -ceq 'options') {
                $result.Add("auto_outfit=$choice")
            }
            continue
        }
        if ($trim.Length -gt 0 -and $trim[0] -notin @(';','#')) {
            if (-not $section -or $trim -cnotmatch '^([a-zA-Z0-9_.-]+)[ \t]*=(.*)$') {
                throw 'INI 中有无法识别的配置行。'
            }
            $key = $Matches[1]
            $value = $Matches[2].Trim()
            if ($values.ContainsKey($key)) { throw "INI 中存在重复选项：$key" }
            if ($Required -eq 'options' -and ($key -in $remove -or $key -eq 'auto_outfit')) {
                if ($section -cne 'options' -or $key -cne $key.ToLowerInvariant()) {
                    throw '自动跟随或会话选项的分区、大小写不明确。'
                }
            }
            if ($section -ceq $Required -and $key -ceq $key.ToLowerInvariant()) {
                $values[$key] = $value
            } else {
                $values[$key] = $null
            }
            if ($Required -eq 'options' -and $key -in $remove) { continue }
        }
        $result.Add($line)
    }
    if (-not $sections.ContainsKey($Required)) { throw "缺少 [$Required]。" }
    $eol = if ($Text.Contains([char]13)) { [Environment]::NewLine } else { [string][char]10 }
    return @{ Values=$values; Text=($result -join $eol) }
}

if ($Root -notmatch '^[A-Za-z]:[\\/]' -or $Root.Substring(2) -match '[:*?"<>|\x00-\x1f]') {
    throw '请指定本地磁盘上的绝对目录。'
}
$base = $Root.Substring(0,2) + '\'
$drive = [IO.DriveInfo]::new($base)
if ($drive.DriveType -notin @('Fixed','Removable','Ram')) { throw '只接受本机磁盘。' }
$segments = $Root.Substring(3).Replace('/','\').TrimEnd('\').Split('\')
$local = $base
Assert-PlainPath $local $true
foreach ($part in $segments) {
    if (-not $part -or $part -match '[. ]$|^(con|prn|aux|nul|com\d|lpt\d)(\.|$)') { throw '拒绝异常目录名。' }
    $local = [IO.Path]::Combine($local,$part)
    Assert-PlainPath $local $true
}
$module = "$local\mods\$id"
$config = "$local\config\$id.ini"
$state = "$local\state\$id"
$directories = @("$local\mods",$module,"$local\config")
foreach ($d in $directories) { Assert-PlainPath $d $true }
$meta = (Read-PreferenceIni (Read-LocalText "$module\mod.ini" 16384) 'mod').Values
if ($meta.id -cne $id -or $meta.api -cne 'azlua1' -or $meta.version -cne '0.1.0' -or $meta.entry -cne 'main.lua') {
    throw '米砂模组身份不符。'
}
# Earlier builds also used version 0.1.0. Never execute the inspected files.
$main = Read-LocalText "$module\main.lua" 262144
$look = Read-LocalText "$module\look.lua" 524288
if (-not $main.Contains('L.automaticWorld') -or -not $main.Contains('resume_auto') -or
    -not $look.Contains("ctx.setting('auto_outfit','')=='$choice'")) {
    throw '需要支持自动跟随的米砂模组 12 版。'
}

$before = Read-LocalText $config 262144
$parsed = Read-PreferenceIni $before 'options'
if ($parsed.Values.ContainsKey('auto_outfit')) {
    if ($parsed.Values.auto_outfit -cne $choice) { throw '检测到其他自动跟随偏好，未覆盖。' }
    return [pscustomobject]@{Status='AlreadyEnabled'; Config=$config; Backup=$null}
}
$session = $parsed.Values['session']
if ($session -cnotmatch '\A[1-9][0-9]{0,9}\z' -or [long]$session -gt [int]::MaxValue) {
    throw '找不到有效的手动确认会话。'
}
$directories += @("$local\state",$state)
foreach ($d in $directories) { Assert-PlainPath $d $true }
$receipt = "$state\confirmed.json"
$record = Read-LocalText $receipt 2048
# Only the two fields emitted by L.record, with no duplicate keys or coercions.
$sessionField = '"session"\s*:\s*"' + $session + '"'
$partsField = '"wornParts"\s*:\s*10'
$pattern = '\A\s*\{\s*(?:' + $sessionField + '\s*,\s*' + $partsField + '|' +
           $partsField + '\s*,\s*' + $sessionField + ')\s*\}\s*\z'
if ($record -cnotmatch $pattern) { throw '回执未确认 10 个睡衣部件，或与当前会话不一致。请先在宿舍确认睡衣。' }
if ($unicode.GetByteCount($parsed.Text) + 2 -gt 262144) { throw '新配置过长。' }
if (-not $PSCmdlet.ShouldProcess($config,'备份并保存已确认的米砂自动跟随偏好')) {
    return [pscustomobject]@{Status='Unchanged'; Config=$config; Backup=$null}
}

$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N')
$backup = "$config.$stamp.bak"
$temp = "$config.$stamp.tmp"
$created = $false
try {
    foreach ($d in $directories) { Assert-PlainPath $d $true }
    $stream = [IO.File]::Open($temp,'CreateNew','Write','None')
    $created = $true
    try {
        $bom = $unicode.GetPreamble()
        $bytes = $unicode.GetBytes($parsed.Text)
        $stream.Write($bom,0,$bom.Length)
        $stream.Write($bytes,0,$bytes.Length)
        $stream.Flush($true)
    } finally { $stream.Dispose() }
    foreach ($d in $directories) { Assert-PlainPath $d $true }
    if ((Read-LocalText $config 262144) -cne $before -or (Read-LocalText $receipt 2048) -cne $record) {
        throw '核对期间配置或回执已经改变，未更新。'
    }
    Assert-PlainPath $temp $false
    [IO.File]::Replace($temp,$config,$backup)
    $created = $false
    [pscustomobject]@{Status='Saved'; Config=$config; Backup=$backup}
} finally {
    if ($created -and [IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
}
