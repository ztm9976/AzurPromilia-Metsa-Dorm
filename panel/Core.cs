// Panel-specific excerpt of AzurLua Core.cs. Copyright (c) 2026 horizon8964.
// Distributed under the MIT license. See LICENSE-AzurLua.txt.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace AzLua {
    public class Settings {
        public string Game = "";
        public Dictionary<string, bool> Enabled = new Dictionary<string, bool>();
    }
    public class Mod {
        public string Id, Version;
    }
    public class ModStatus { public string id, state, message; }
    public class RuntimeStatus { public int schema, pid; public string runtime; public ModStatus[] mods; }
    public class Store {
        public readonly string Root;
        public Settings Config;
        static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
        internal static FileStream SharedReader(string file) { return new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete); }
        static string ReadShared(string file) { using(var stream=SharedReader(file))using(var reader=new StreamReader(stream,Encoding.UTF8,true))return reader.ReadToEnd(); }
        [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
        static extern bool WritePrivateProfileString(string section,string key,string value,string file);
#if !METSA_FIXTURE
        [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
        struct ProcessEntry {
            public uint size,usage,pid; public UIntPtr heap; public uint module,threads,parent; public int priority; public uint flags;
            [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)]public string executable;
        }
        [DllImport("kernel32.dll",SetLastError=true)]static extern IntPtr CreateToolhelp32Snapshot(uint flags,uint pid);
        [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]static extern bool Process32FirstW(IntPtr snapshot,ref ProcessEntry entry);
        [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]static extern bool Process32NextW(IntPtr snapshot,ref ProcessEntry entry);
        [DllImport("kernel32.dll")]static extern bool CloseHandle(IntPtr handle);
        bool GameProcessExists(int pid) {
            IntPtr snapshot=CreateToolhelp32Snapshot(2,0);if(snapshot==new IntPtr(-1))return false;
            try { var entry=new ProcessEntry{size=(uint)Marshal.SizeOf(typeof(ProcessEntry))};
                for(bool ok=Process32FirstW(snapshot,ref entry);ok;ok=Process32NextW(snapshot,ref entry))
                    if(entry.pid==pid&&String.Equals(entry.executable,Path.GetFileName(Config.Game),StringComparison.OrdinalIgnoreCase))return true;
                return false;
            }finally{CloseHandle(snapshot);}
        }
#endif
        public Store(string root) {
            Root=Path.GetFullPath(root);
            string file=Path.Combine(Root,"settings.json");
            Config=File.Exists(file)?Json.Deserialize<Settings>(ReadShared(file)):new Settings();
            if(Config==null||Config.Enabled==null)throw new Exception("管理器设置无效。");
        }
        public static void Write(string file,string value,Encoding encoding) {
            string temp=file+".tmp-"+Guid.NewGuid().ToString("N");
            try { File.WriteAllText(temp,value,encoding);if(File.Exists(file))File.Replace(temp,file,null);else File.Move(temp,file); }
            finally { if(File.Exists(temp))File.Delete(temp); }
        }
        static bool Id(string id) { return !String.IsNullOrEmpty(id)&&Regex.IsMatch(id,@"^[a-z0-9][a-z0-9._-]{0,95}$")&&id!="."&&id!=".."; }
        static void NoLinks(string path) { if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new Exception("不支持链接路径："+path); }
        public static string Local(string root,string relative) {
            if(String.IsNullOrWhiteSpace(relative)||Path.IsPathRooted(relative)||relative.Contains(":"))throw new Exception("无效包内路径。");
            string prefix=Path.GetFullPath(root).TrimEnd('\\','/')+Path.DirectorySeparatorChar;
            string path=Path.GetFullPath(Path.Combine(prefix,relative));
            if(!path.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))throw new Exception("包内路径越界。");
            string current=path;
            while(current!=null&&current.Length>=prefix.Length){if(File.Exists(current)||Directory.Exists(current))NoLinks(current);current=Path.GetDirectoryName(current);}
            return path;
        }
        public static Mod ReadMod(string root) {
            NoLinks(root);string file=Path.Combine(root,"mod.ini");NoLinks(file);
            if(new FileInfo(file).Length>16384)throw new Exception("mod.ini 超过 16 KiB。");
            var values=new Dictionary<string,string>();string section="";
            var allowed=new HashSet<string>(new[]{"api","id","name","version","entry","description","depends","enabled"});
            foreach(string raw in File.ReadAllLines(file,Encoding.UTF8)){
                string line=raw.Trim();if(line.Length==0||line.StartsWith(";")||line.StartsWith("#"))continue;
                if(line.StartsWith("[")){section=line;if(section!="[mod]")throw new Exception("未知模组分区。");continue;}
                int at=line.IndexOf('=');if(section!="[mod]"||at<1)throw new Exception("清单格式错误。");
                string key=line.Substring(0,at).Trim();if(!allowed.Contains(key)||values.ContainsKey(key))throw new Exception("未知或重复字段："+key);
                values.Add(key,line.Substring(at+1).Trim());
            }
            Func<string,string> get=k=>values.ContainsKey(k)?values[k]:"";
            if(get("api")!="azlua1"||!Id(get("id")))throw new Exception("需要 api=azlua1 和合法模组 ID。");
            string entry=get("entry");string script=Local(root,entry);
            if(!entry.EndsWith(".lua",StringComparison.OrdinalIgnoreCase)||!File.Exists(script))throw new Exception("缺少 Lua 入口文件。");
            if(get("enabled")!="true"&&get("enabled")!="false")throw new Exception("enabled 必须是 true 或 false。");
            string[] deps=get("depends").Length==0?new string[0]:get("depends").Split(',').Select(x=>x.Trim()).ToArray();
            if(deps.Length>32||deps.Any(x=>!Id(x)||x==get("id"))||deps.Distinct().Count()!=deps.Length)throw new Exception("模组依赖无效。");
            return new Mod{Id=get("id"),Version=get("version")};
        }
#if !METSA_FIXTURE
        public RuntimeStatus LiveStatus() {
            string file=Path.Combine(Root,"status.json");if(!File.Exists(file)||DateTime.UtcNow-File.GetLastWriteTimeUtc(file)>TimeSpan.FromSeconds(10))return null;
            try{var value=Json.Deserialize<RuntimeStatus>(ReadShared(file));if(value==null||value.schema!=1)return null;
                if(!GameProcessExists(value.pid))return null;return value;
            }catch{return null;}
        }
#endif
        public Dictionary<string,string> ReadOptions(Mod mod) {
            string file=Path.Combine(Root,"config",mod.Id+".ini");var result=new Dictionary<string,string>();
            if(File.Exists(file))foreach(string raw in ReadShared(file).Split(new[]{"\r\n","\n"},StringSplitOptions.None)){
                string line=raw.Trim();int at=line.IndexOf('=');if(at>0&&!line.StartsWith(";")&&!line.StartsWith("#"))result[line.Substring(0,at).Trim()]=line.Substring(at+1).Trim();
            }return result;
        }
        public void SaveOptions(Mod mod,Dictionary<string,string> values) {
            var ini=new StringBuilder("[options]\r\n");foreach(var p in values.OrderBy(x=>x.Key)){
                if(!Id(p.Key)||p.Value.IndexOfAny(new[]{'\r','\n','\0'})>=0)throw new Exception("配置键或值无效。");ini.Append(p.Key+"="+p.Value+"\r\n");
            }
            Directory.CreateDirectory(Path.Combine(Root,"config"));string file=Path.Combine(Root,"config",mod.Id+".ini");Write(file,ini.ToString(),Encoding.Unicode);WritePrivateProfileString(null,null,null,file);
        }
    }
}
