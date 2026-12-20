using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using AzLua;

namespace Atelier {
 internal sealed class MetsaView {
  public string Phase, Text, Nonce;
  public int Pid;
  public bool Auto;
  public MetsaView(string phase,string text){Phase=phase;Text=text;}
  public bool Allowed(string action){
   if(Pid<=0 || String.IsNullOrEmpty(Nonce))return false;
   if(action=="resume_auto")return Auto&&(Phase=="ready"||Phase=="blocked");
   if(action=="record")return !Auto&&(Phase=="ready"||Phase=="blocked");
   if(action=="apply")return !Auto&&Phase=="captured";
   if(action=="restore")return Phase=="blocked"||Phase=="captured"||Phase=="scanning"||
      Phase=="active"||Phase=="restore_failed"||Phase=="waiting_world";
   return false;
  }
 }
 internal sealed class MetsaSession {
  internal const string Id="atelier.metsa.retarget",Version="0.1.0";
  const string AutoKey="auto_outfit",AutoValue="metsa_107004_11a";
  static readonly Regex Prefix=new Regex(@"\A\[([0-9a-f]{8})\] (?=\S)",RegexOptions.CultureInvariant);
  const string DisabledHint="请在管理器中勾选「米砂 · 胧夜弥纱」，然后刷新。";
  readonly string root;
  readonly object gate=new object();
  string ticket;
  DateTime unlocked=DateTime.MinValue;
#if METSA_FIXTURE
  internal Func<RuntimeStatus> Simulate;
  static readonly string SendMutex=@"Local\AP_MetsaFixture_"+Guid.NewGuid().ToString("N");
#else
  // Coordinate writes with any panel using the same single request slot.
  const string SendMutex=@"Local\AP_WardrobePanel_MetsaRetarget_Send01";
#endif
  internal MetsaSession(string directory){
   if(String.IsNullOrWhiteSpace(directory)||!Path.IsPathRooted(directory)) throw new ArgumentException("请使用本地管理器目录。");
   root=Path.GetFullPath(directory);
   if(root.StartsWith(@"\\",StringComparison.Ordinal)||new DriveInfo(Path.GetPathRoot(root)).DriveType==DriveType.Network)
    throw new ArgumentException("请使用本机磁盘。");
  }
  string Local(string part,int max){
   string path=Store.Local(root,part);
   if(File.Exists(path)&&new FileInfo(path).Length>max)throw new IOException();
   return path;
  }
  bool IsOn(string path){
   if(!File.Exists(path))return false;
   using(var stream=Store.SharedReader(path))
   using(var reader=new StreamReader(stream,Encoding.UTF8,true)){
    bool mods=false,ok=false;
    for(string line;(line=reader.ReadLine())!=null;){
     line=line.Trim();
     if(line.StartsWith("[")){mods=line=="[mods]";continue;}
     int at=line.IndexOf('=');
     if(!mods||at<1||line.Substring(0,at).Trim()!=Id) continue;
     if(ok||line.Substring(at+1).Trim()!="1")return false;
     ok=true;
    }
    return ok;
   }
  }
  // Store.ReadOptions flattens every INI section. An ambiguous auto switch
  // must never become an instruction when SaveOptions rewrites [options].
  static bool AutoMode(string path,Dictionary<string,string> values){
   string expected;
   if(!values.TryGetValue(AutoKey,out expected))return false;
   bool options=false,found=false;
   using(var stream=Store.SharedReader(path))
   using(var reader=new StreamReader(stream,Encoding.UTF8,true)){
    for(string line;(line=reader.ReadLine())!=null;){
     line=line.Trim();
     if(line.StartsWith("[")){options=line=="[options]";continue;}
     int at=line.IndexOf('=');
     if(at<1||line.Substring(0,at).Trim()!=AutoKey)continue;
     if(!options||found||line.Substring(at+1).Trim()!=expected)throw new IOException();
     found=true;
    }
   }
   if(!found)throw new IOException();
   return expected==AutoValue;
  }
  MetsaView Inspect(out Store store,out Mod mod,out string stamp){
   store=null;mod=null;stamp=null;
   if(!Directory.Exists(root))return new MetsaView("missing","找不到本地管理器目录。");
   for(var d=new DirectoryInfo(root);d!=null;d=d.Parent)
    if((d.Attributes&FileAttributes.ReparsePoint)!=0)throw new IOException();
   string dir=Store.Local(root,@"mods\"+Id);
   if(!File.Exists(Store.Local(root,@"mods\"+Id+@"\mod.ini")))
    return new MetsaView("missing","请在管理器中导入「米砂 · 胧夜弥纱」，然后勾选启用。");
   mod=Store.ReadMod(dir);
   if(mod.Id!=Id || mod.Version!=Version)
    return new MetsaView("incompatible","当前页面仅支持 atelier.metsa.retarget 0.1.0。未发送操作。");
   Local("settings.json",1048576);
   string config=Local(@"config\atelier.metsa.retarget.ini",262144);
   string enabled=Local("enabled.ini",262144);
   string status=Local("status.json",1048576);
   store=new Store(root);
   var options=store.ReadOptions(mod);
   bool auto=AutoMode(config,options);
   bool on;
   if(!store.Config.Enabled.TryGetValue(Id,out on)||!on||!IsOn(enabled))
    return new MetsaView("disabled",DisabledHint){Auto=auto};
   RuntimeStatus live=null;
#if METSA_FIXTURE
   if(!String.IsNullOrEmpty(status)&&Simulate!=null)live=Simulate();
#else
   if(File.Exists(status)&&Math.Abs((DateTime.UtcNow-File.GetLastWriteTimeUtc(status)).TotalSeconds)<=10)
    live=store.LiveStatus();
#endif
   if(live==null||live.schema!=1||live.pid<=0||live.runtime!="ready")
    return new MetsaView("offline","等待当前游戏的运行状态，暂时无法操作。"){Auto=auto};
   var entries=(live.mods??new ModStatus[0]).Where(row=>row!=null&&row.id==Id).ToArray();
   if(entries.Length!=1)
    return new MetsaView("offline","正在等待「米砂 · 胧夜弥纱」的运行状态。"){Auto=auto};
   var item=entries[0];
   if(item.state=="disabled")return new MetsaView("disabled",DisabledHint){Auto=auto};
   var match=Prefix.Match(item.message??"");
   if(item.state=="waiting_world"&&!match.Success)return new MetsaView("waiting_world","等待进入可操作场景。"){Auto=auto};
   if(!match.Success || !(new[]{"ready","captured","active","scanning","restore_failed","blocked","waiting_world"}).Contains(item.state))
    return new MetsaView("offline","「米砂 · 胧夜弥纱」暂未就绪，请稍后刷新。"){Auto=auto};
   string text=new string(item.message.Substring(match.Length).Select(c=>Char.IsControl(c)?' ':c).ToArray()).Trim();
   if(text.Length>320)text=text.Substring(0,318)+"…";
   var view=new MetsaView(item.state,text){Nonce=match.Groups[1].Value,Pid=live.pid,Auto=auto};
   stamp=Stamp(view,options);
   return view;
  }
  static string Stamp(MetsaView v,Dictionary<string,string> values){
   return v.Pid.ToString(CultureInfo.InvariantCulture)+"|"+v.Nonce+"|"+v.Phase+"|"+
     String.Join("\n",values.OrderBy(p=>p.Key,StringComparer.Ordinal).Select(p=>p.Key+"="+p.Value));
  }
  public MetsaView Read(){
   lock(gate){
    ticket=null;
    try{Store store;Mod mod;return Inspect(out store,out mod,out ticket);}
    catch{ticket=null;return new MetsaView("error","无法核对配置，请检查适配器目录后刷新。");}
   }
  }
  public bool Waiting{get{return DateTime.UtcNow<unlocked;}}
  public void Send(string action){
   using(var guard=new System.Threading.Mutex(false,SendMutex)){
    bool owned=false;
    try{
     try{owned=guard.WaitOne(0);}catch(System.Threading.AbandonedMutexException){owned=true;}
     if(!owned)throw new InvalidOperationException("另一窗口正在提交，请稍后重试。");
     WriteRequest(action);
    }finally{if(owned)guard.ReleaseMutex();}
   }
  }
  void WriteRequest(string action){
   lock(gate){
    string prev=ticket;ticket=null;
    if(prev==null||(Waiting&&action!="restore"))throw new InvalidOperationException("请等待最新状态。");
    try{
     Store store;Mod mod;string now;
     var view=Inspect(out store,out mod,out now);
     if(now!=prev || !view.Allowed(action))throw new InvalidOperationException("当前状态或配置已变化，请刷新后重试。");
     var options=store.ReadOptions(mod);
     if(Stamp(view,options)!=prev||AutoMode(Local(@"config\atelier.metsa.retarget.ini",262144),options)!=view.Auto)
      throw new InvalidOperationException("管理器刚更新了配置，请刷新后重试。");
     options["action"]=action;
     options["revision"]=Guid.NewGuid().ToString("N");
     options["session"]=view.Pid.ToString(CultureInfo.InvariantCulture);
     options["nonce"]=view.Nonce;
     store.SaveOptions(mod,options);
     unlocked=DateTime.UtcNow.AddSeconds(2);
    }catch(InvalidOperationException){throw;}
     catch(Exception e){throw new InvalidOperationException("未能提交，请检查「米砂 · 胧夜弥纱」后再试。",e);}
   }
  }
 }
}
