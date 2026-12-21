# SPDX-License-Identifier: AGPL-3.0-only
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compilerDir = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$compiler = Join-Path $compilerDir 'csc.exe'
$wpf = Join-Path $compilerDir 'WPF'
$example = Join-Path $root 'build\panel-test'
$output = Join-Path $root 'dist'
foreach ($dir in @($example, "$example\config", $output)) {
    [void][IO.Directory]::CreateDirectory($dir)
    if ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Expected regular directories'}
}
$flags=@('/nologo','/utf8output','/platform:x64','/optimize+','/codepage:65001',
 '/r:System.Xaml.dll','/r:System.Web.Extensions.dll',"/r:$wpf\WindowsBase.dll",
 "/r:$wpf\PresentationCore.dll","/r:$wpf\PresentationFramework.dll",'/resource:Compare.xaml,Compare.xaml')
Push-Location -LiteralPath $PSScriptRoot
try {
    $fixture=(@('[options]','auto_outfit=test_outfit','other=保留','action=record','revision=keep','session=4545','nonce=abc01234','') -join [Environment]::NewLine)
    [IO.File]::WriteAllText("$example\config\atelier.metsa.retarget.ini",$fixture,[Text.Encoding]::Unicode)
    & $compiler @flags /target:exe /define:COMPARE_TEST "/out:$example\verify.exe" Compare.cs ..\panel\Release.cs
    if ($LASTEXITCODE) {throw 'test compilation failed'}
    & "$example\verify.exe" $example
    if ($LASTEXITCODE) {throw 'panel tests failed'}
    & $compiler @flags /target:winexe "/out:$output\米砂衣料对照.exe" Compare.cs ..\panel\Release.cs
    if ($LASTEXITCODE) {throw 'panel build failed'}
} finally {Pop-Location}
