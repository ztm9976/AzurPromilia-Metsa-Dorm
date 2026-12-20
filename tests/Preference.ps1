#Requires -Version 5.1
# Synthetic data under build/ only. Never inspect a running game or installed loader.
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$repo=[IO.Path]::GetFullPath([IO.Path]::Combine($PSScriptRoot,'..'))
$tool=Join-Path $repo 'tools\Save-MetsaPreference.ps1'
$build=Join-Path $repo 'build'
if (-not [IO.Directory]::Exists($build)) { [void][IO.Directory]::CreateDirectory($build) }
if ([IO.File]::GetAttributes($build) -band [IO.FileAttributes]::ReparsePoint) { throw 'Refusing linked build path' }
$name='preference-test-'+[Guid]::NewGuid().ToString('N')
$lab=[IO.Path]::Combine($build,$name)
$root="$lab\模拟安装"
$id='atelier.metsa.retarget'
$module="$root\mods\$id"
$cfg="$root\config\$id.ini"
$receipt="$root\state\$id\confirmed.json"
$manifest="$module\mod.ini"
$utf16=[Text.Encoding]::Unicode
$pass=0
function Assert-Case([bool]$Ok,[string]$Case) {
    if (-not $Ok) { throw "Failed: $Case" }
    $script:pass++
}
function Read-Snapshot([string]$Path) {
    return [Convert]::ToBase64String([IO.File]::ReadAllBytes($Path))
}
function Assert-Rejected([string]$Label,[string]$TestRoot=$root) {
    $rejected=$false
    $original=Read-Snapshot $cfg
    try { $null=& $tool -Root $TestRoot -Confirm:$false } catch { $rejected=$true }
    Assert-Case $rejected $Label
    Assert-Case ((Read-Snapshot $cfg) -ceq $original) "$Label rewrote config"
    Assert-Case (@(Get-ChildItem -LiteralPath "$root\config" -Force).Count -eq 1) "$Label left files"
}
if ([IO.Directory]::Exists($lab)) { throw 'Fixture collision' }
foreach ($folder in @($module,"$root\config","$root\state\$id","$lab\outside")) {
    [void][IO.Directory]::CreateDirectory($folder)
}
try {
    foreach ($file in @('mod.ini','main.lua','look.lua','mapping.lua','offset.lua')) {
        [IO.File]::Copy("$repo\mods\$id\$file","$module\$file")
    }
    $meta=[IO.File]::ReadAllText($manifest)
    $prefix=@('; 保留注释','[options]')
    $suffix=@('x_mode=手动=测试','# session=999','[other]','color=blue','')
    $cmd=@('session=35412','revision=1234567890abcdef1234567890abcdef','action=record','nonce=01020304','confirmed_session=30000')
    $text=($prefix+$cmd+$suffix) -join [Environment]::NewLine
    $wanted=($prefix+@('auto_outfit=metsa_107004_11a')+$suffix) -join [Environment]::NewLine
    $ok='{"session":"35412","wornParts":10}'
    [IO.File]::WriteAllText($cfg,$text,$utf16)
    $before=Read-Snapshot $cfg
    Assert-Rejected 'no receipt'
    foreach ($bad in @(
        '{}','[]','{"session":35412,"wornParts":10}','{"session":"35412","wornParts":"10"}',
        '{"session":"35412","wornParts":9}','{"session":"35413","wornParts":10}',
        '{"session":"35412","session":"35412","wornParts":10}',
        '{"session":"35412","wornParts":10,"x":1}',($ok+' trailing'),(' '*2100)
    )) {
        [IO.File]::WriteAllText($receipt,$bad)
        Assert-Rejected 'invalid receipt'
    }
    [IO.File]::WriteAllText($receipt,$ok)
    foreach ($bad in @('api=other','entry=other.lua','id=other','version=0.1.1')) {
        $key=$bad.Split('=')[0]
        [IO.File]::WriteAllText($manifest,([regex]::Replace($meta,"(?m)^$key=[^\r\n]*",$bad)))
        Assert-Rejected $key
    }
    [IO.File]::WriteAllText($manifest,$meta)
    $look=[IO.File]::ReadAllBytes("$module\look.lua")
    [IO.File]::WriteAllText("$module\look.lua",'return {}')
    Assert-Rejected 'old build'
    [IO.File]::WriteAllBytes("$module\look.lua",$look)
    foreach ($bad in @(
        $text.Replace('[options]','[unknown]'),$text.Replace('35412','0'),
        $text.Replace('35412','035412'),$text.Replace('35412','2147483648'),
        $text.Replace('session=35412',''),($text+'session=35412'),
        ($text+'auto_outfit=metsa_107004_11a'),($text+'[options]'),
        $text.Replace('session=35412','Session=35412'),($text+'broken'),
        $text.Replace('nonce=01020304','auto_outfit=other'),
        $text.Replace('nonce=01020304','session=35412'),($text+[char]0)
    )) {
        [IO.File]::WriteAllText($cfg,$bad)
        Assert-Rejected 'invalid configuration'
    }
    [IO.File]::WriteAllBytes($cfg,[byte[]]@(0xc0,0x80))
    Assert-Rejected 'invalid UTF-8'
    [IO.File]::WriteAllText($cfg,$text,$utf16)
    Assert-Rejected 'parent traversal' "$root\..\模拟安装"
    Assert-Rejected 'stream' ($root+':stream')
    Assert-Rejected 'relative path' '.'
    $aliasPath="$lab\linked"
    [void](New-Item -ItemType Junction -Path $aliasPath -Target $root)
    try { Assert-Rejected 'junction' $aliasPath }
    finally { [IO.Directory]::Delete($aliasPath) }
    $second="$lab\outside\hardlink.ini"
    [void](New-Item -ItemType HardLink -Path $second -Target $cfg)
    try {
        Assert-Rejected 'hard link'
        Assert-Case ((Read-Snapshot $second) -ceq $before) 'linked file was changed'
    } finally { [IO.File]::Delete($second) }
    $preview=& $tool -Root $root -WhatIf
    Assert-Case ($preview.Status -eq 'Unchanged' -and (Read-Snapshot $cfg) -ceq $before) 'dry run'
    Assert-Case (@(Get-ChildItem -LiteralPath "$root\config" -Force).Count -eq 1) 'dry run left files'
    $result=& $tool -Root "$root\" -Confirm:$false
    Assert-Case ($result.Status -eq 'Saved' -and $result.Config -ceq $cfg) 'save'
    Assert-Case ($result.Backup.StartsWith("$cfg.") -and $result.Backup.EndsWith('.bak')) 'backup name'
    Assert-Case ((Read-Snapshot $result.Backup) -ceq $before) 'backup contents'
    Assert-Case ([IO.File]::ReadAllText($cfg) -ceq $wanted) 'unrelated entries and comments'
    $bytes=[IO.File]::ReadAllBytes($cfg)
    Assert-Case ($bytes[0] -eq 255 -and $bytes[1] -eq 254) 'UTF-16LE BOM'
    Assert-Case ([IO.File]::ReadAllText($receipt) -ceq $ok) 'untouched receipt'
    $after=Read-Snapshot $cfg
    [IO.File]::Delete($receipt)
    $repeat=& $tool -Root $root -Confirm:$false
    Assert-Case ($repeat.Status -eq 'AlreadyEnabled' -and (Read-Snapshot $cfg) -ceq $after) 'idempotent'
    Assert-Case (@(Get-ChildItem -LiteralPath "$root\config" -Force).Count -eq 2) 'one backup'
    [IO.File]::WriteAllText($receipt,'{ "wornParts": 10, "session": "35412" }')
    $lf=[string][char]10
    [IO.File]::WriteAllText($cfg,("[options]"+$lf+"session=35412"+$lf+"theme=紫色"))
    $again=& $tool -Root $root -Confirm:$false
    Assert-Case ([IO.File]::ReadAllText($cfg) -ceq ("[options]"+$lf+"auto_outfit=metsa_107004_11a"+$lf+"theme=紫色")) 'UTF-8 input, LF, inverted receipt order'
    Write-Output "PASS $pass isolated preference checks"
} finally {
    $target=[IO.Path]::GetFullPath($lab)
    if ($target -ceq [IO.Path]::Combine($build,$name) -and
        [IO.Path]::GetDirectoryName($target) -ceq $build -and
        $name -match '^preference-test-[a-f0-9]{32}$' -and
        -not ([IO.File]::GetAttributes($target) -band [IO.FileAttributes]::ReparsePoint) -and
        -not [IO.Directory]::Exists("$target\linked")) {
        [IO.Directory]::Delete($target,$true)
    }
}
