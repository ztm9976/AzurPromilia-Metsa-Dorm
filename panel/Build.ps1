# Windows x64, Windows PowerShell 5.1, .NET Framework 4.8
$ErrorActionPreference='Stop'
$framework=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$compiler=Join-Path $framework 'csc.exe'
$wpf=Join-Path $framework 'WPF'
$out=Join-Path $PSScriptRoot 'artifacts'
if ((Test-Path -LiteralPath $out) -and ((Get-Item -LiteralPath $out).Attributes -band [IO.FileAttributes]::ReparsePoint)){
    throw 'Select a local, non-linked build directory.'
}
[void][IO.Directory]::CreateDirectory($out)
$flags=@('/nologo','/utf8output','/platform:x64','/optimize+','/codepage:65001',
         '/r:System.Xaml.dll','/r:System.Web.Extensions.dll',"/r:$wpf\WindowsBase.dll",
         "/r:$wpf\PresentationCore.dll","/r:$wpf\PresentationFramework.dll",
         '/resource:Panel.xaml,Panel.xaml','/main:Atelier.MetsaPanel')
$sources=@('Panel.cs','MetsaSession.cs','Core.cs','Release.cs')
$oldTemp=$env:TEMP
$oldTmp=$env:TMP
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:TEMP=$env:TMP=$out
    $verify=Join-Path $out 'Verify.exe'
    & $compiler @flags /target:exe /define:METSA_FIXTURE "/out:$verify" @sources 'tests\Verify.cs'
    if ($LASTEXITCODE) {throw 'Test compilation failed.'}
    & $verify
    if ($LASTEXITCODE) {throw 'Synthetic checks failed.'}
    $exe=Join-Path $out '米砂·胧夜弥纱.exe'
    & $compiler @flags /target:winexe "/out:$exe" '/win32icon:artifacts\Metsa.ico' @sources
    if ($LASTEXITCODE) {throw 'Panel compilation failed.'}
    Copy-Item -LiteralPath 'LICENSE-AzurLua.txt' -Destination $out -Force
    Get-FileHash -LiteralPath $exe -Algorithm SHA256 | Format-List
} finally {
    $env:TEMP=$oldTemp
    $env:TMP=$oldTmp
    Pop-Location
}
