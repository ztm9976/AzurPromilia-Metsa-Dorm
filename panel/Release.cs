// SPDX-License-Identifier: AGPL-3.0-only
using System;
using System.IO;
using System.Reflection;
using System.Text.RegularExpressions;

[assembly: AssemblyVersion(Atelier.Release.Version + ".0")]
[assembly: AssemblyFileVersion(Atelier.Release.Version + ".0")]
[assembly: AssemblyInformationalVersion(Atelier.Release.Version)]
[assembly: AssemblyProduct("米砂 · 胧夜弥纱")]

namespace Atelier {
 internal static class Release {
  internal const string Id="atelier.metsa.retarget",Version="12.2.0";
  // Both panels update the same [options] section. Do not lose a pending
  // wardrobe command or a new cloth preset during concurrent writes.
#if METSA_FIXTURE || COMPARE_TEST
  internal static readonly string SendMutex=@"Local\AP_MetsaFixture_"+Guid.NewGuid().ToString("N");
#else
  internal const string SendMutex=@"Local\AP_WardrobePanel_MetsaRetarget_Send01";
#endif
  internal static string ResolveRoot(string[] args,string configured){
   string path;
   if(args.Length==0)path=String.IsNullOrWhiteSpace(configured)
     ?Path.Combine(Path.GetPathRoot(AppDomain.CurrentDomain.BaseDirectory),"AzurLuaModLoader"):configured;
   else if(args.Length==2&&args[0]=="--root")path=args[1];
   else throw new ArgumentException("请使用 --root 指定 AzurLua 管理器的本机绝对路径。");
   if(String.IsNullOrWhiteSpace(path)||!Regex.IsMatch(path,@"\A[A-Za-z]:[\\/]")||
      path.IndexOf(':',2)>=0)
    throw new ArgumentException("请使用包含盘符的本机绝对路径。");
   path=Path.GetFullPath(path);
   if(new DriveInfo(Path.GetPathRoot(path)).DriveType==DriveType.Network)
    throw new ArgumentException("请使用本机磁盘。");
   return path;
  }
 }
}
