// SPDX-License-Identifier: AGPL-3.0-only
// Local, optional switch panel. Never controls the game or the manager.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Atelier;

internal sealed class Compare {
 const string ID=Release.Id,Version=Release.Version,Defaults="101";
 static readonly string[] Names={"collision","patch","inertia"};
 static readonly string[] Labels={"裙摆碰撞","腰部补面","裙摆惯性"};
 static readonly JavaScriptSerializer Json=new JavaScriptSerializer();
 readonly string root,config;
 readonly Window win;
 readonly ToggleButton[] toggles;
 readonly TextBlock status,readout,saved;
 readonly Button reset;
 readonly DispatcherTimer timer=new DispatcherTimer();
 string pending,shownToken,shownPage;
 DateTime since;
 sealed class Module { public string id{get;set;} public string state{get;set;} }
 sealed class Host { public int pid{get;set;} public string runtime{get;set;} public Module[] mods{get;set;} }
 sealed class Report {
  public string version{get;set;}
  public string scene{get;set;} public string phase{get;set;} public string mesh{get;set;}
  public string requested{get;set;} public string applied{get;set;} public string switch_id{get;set;}
 }
 static bool Bits(string s){return s!=null && Regex.IsMatch(s,@"\A[01]{3}\z");}
 static string Summary(string bits){
  if(bits=="000")return "基础睡衣";
  return String.Join("、",Labels.Where((t,i)=>bits[i]=='1'));
 }
 static string Read(string path,Encoding enc,int max){
  using(var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete)){
   if(f.Length>max)throw new IOException("Unexpected file size");
   using(var reader=new StreamReader(f,enc,true))return reader.ReadToEnd();
  }
 }
 static Dictionary<string,string> Parse(string raw,string sectionName="options"){
  var d=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
  bool section=false;
  foreach(var line in raw.Split('\n')){
   var s=line.Trim();
   if(s=="" || s.StartsWith(";") || s.StartsWith("#"))continue;
   if(!section && s.Equals("["+sectionName+"]",StringComparison.OrdinalIgnoreCase)){section=true;continue;}
   int p=s.IndexOf('=');
   if(!section || p<=0 || s.StartsWith("["))throw new FormatException("Unexpected configuration");
   d.Add(s.Substring(0,p).Trim(),s.Substring(p+1).Trim());
  }
  if(!section)throw new FormatException();
  return d;
 }
 static string ReadBits(Dictionary<string,string> d){
  return String.Concat(Names.Select((k,i)=>d.ContainsKey(k)?(d[k]=="1"?"1":"0"):Defaults[i].ToString()));
 }
 bool CorrectInstall(){
  string manifest=Path.Combine(root,"mods",ID,"mod.ini");
  if(!File.Exists(manifest))return false;
  for(var d=new DirectoryInfo(Path.GetDirectoryName(manifest));d!=null;d=d.Parent)
   if((d.Attributes&FileAttributes.ReparsePoint)!=0)return false;
  if((File.GetAttributes(manifest)&FileAttributes.ReparsePoint)!=0)return false;
  var mod=Parse(Read(manifest,Encoding.UTF8,32768),"mod");
  return mod["id"]==ID&&mod["version"]==Version&&mod["api"]=="azlua1"&&mod["entry"]=="main.lua"&&
    File.Exists(Path.Combine(root,"mods",ID,"main.lua"));
 }
 string ReadProfile(){
  foreach(var path in new[]{Path.GetDirectoryName(config),config}){
   if((Directory.Exists(path)||File.Exists(path))&&(File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException();
  }
  // Show defaults on a fresh install. Reading never creates a file.
  return File.Exists(config)?Read(config,new UTF8Encoding(false,true),262144):"[options]\r\n";
 }
 static string Token(Dictionary<string,string> d){return d.ContainsKey("switch_id")?d["switch_id"]:"";}
 static string Set(string raw,string k,string v){
  var rx=new Regex(@"(?im)^[ \t]*"+Regex.Escape(k)+@"[ \t]*=[^\r\n]*");
  return rx.IsMatch(raw)?rx.Replace(raw,k+"="+v):raw.TrimEnd('\r','\n')+"\r\n"+k+"="+v+"\r\n";
 }
 string Commit(string bits){
  using(var guard=new System.Threading.Mutex(false,Release.SendMutex)){
   bool owned=false;
   try{
    try{owned=guard.WaitOne(0);}catch(System.Threading.AbandonedMutexException){owned=true;}
    if(!owned)throw new IOException("Busy");
    return WritePreset(bits);
   }finally{if(owned)guard.ReleaseMutex();}
  }
 }
 string WritePreset(string bits){
  if(!Bits(bits))throw new FormatException();
  string note;bool wrongVersion;
  Current(out note,out wrongVersion);
  if(wrongVersion||!CorrectInstall())throw new IOException("Different mod version");
  bool existed=File.Exists(config);
  string orig=ReadProfile(),next=orig;
  var previous=Parse(orig);
  if(Token(previous)!=shownToken||ReadBits(previous)!=shownPage)throw new IOException("Configuration changed");
  string id=Guid.NewGuid().ToString("N");
  for(int i=0;i<3;i++)next=Set(next,Names[i],bits[i].ToString());
  next=Set(next,"switch_id",id);
  var after=Parse(next);
  if(Token(after)!=id || ReadBits(after)!=bits||Encoding.Unicode.GetByteCount(next)+2>262144)throw new FormatException();
  foreach(var p in previous)if(!Names.Contains(p.Key.ToLowerInvariant())&&!p.Key.Equals("switch_id",StringComparison.OrdinalIgnoreCase)&&after[p.Key]!=p.Value)throw new FormatException();
  var tmp=config+"."+id+".tmp";
  Directory.CreateDirectory(Path.GetDirectoryName(config));
  using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
   using(var writer=new StreamWriter(f,Encoding.Unicode))writer.Write(next);
  try{
   if(!CorrectInstall()||existed!=File.Exists(config)||ReadProfile()!=orig)throw new IOException();
   if(existed)File.Replace(tmp,config,null);else File.Move(tmp,config);
  }finally{if(File.Exists(tmp))File.Delete(tmp);}
  return id;
 }
 Compare(string dir){
  root=dir;config=Path.Combine(root,"config",ID+".ini");
  using(var stream=typeof(Compare).Assembly.GetManifestResourceStream("Compare.xaml"))win=(Window)XamlReader.Load(stream);
  ((TextBlock)win.FindName("VersionTag")).Text="衣料对照   v"+Version;
  toggles=new[]{"Collision","Patch","Inertia"}.Select(k=>(ToggleButton)win.FindName(k)).ToArray();
  status=(TextBlock)win.FindName("Status");readout=(TextBlock)win.FindName("Readout");saved=(TextBlock)win.FindName("Saved");
  reset=(Button)win.FindName("Reset");
  foreach(var t in toggles)t.Click+=Save;
  reset.Click+=Save;
  timer.Interval=TimeSpan.FromMilliseconds(420);
  timer.Tick+=delegate{Refresh();};
  win.Closed+=delegate{timer.Stop();};
  Refresh();
 }
 void Save(object sender,RoutedEventArgs args){
  try{
   var bits=sender==reset?"000":String.Concat(toggles.Select(t=>t.IsChecked==true?"1":"0"));
   pending=Commit(bits);since=DateTime.UtcNow;
   Refresh();
  }catch(Exception){Refresh();if(reset.IsEnabled)readout.Text="配置已变化或不可写，请核对后重试。";}
 }
 Report Current(out string note,out bool wrongVersion){
  wrongVersion=false;
  note="未连接游戏  ·  可预设下次启动";
  string host=Path.Combine(root,"status.json"),result=Path.Combine(root,"state",ID,"compare.json");
  if(!File.Exists(host)||DateTime.UtcNow-File.GetLastWriteTimeUtc(host)>TimeSpan.FromSeconds(15))return null;
  try{
   var info=Json.Deserialize<Host>(Read(host,Encoding.UTF8,1048576));
   using(var p=Process.GetProcessById(info.pid)){
#if COMPARE_TEST
    if(p.Id!=Process.GetCurrentProcess().Id)return null;
#else
    if(!p.ProcessName.Equals("AzurPromilia",StringComparison.OrdinalIgnoreCase))return null;
#endif
    if(p.StartTime.ToUniversalTime()>File.GetLastWriteTimeUtc(host))return null;
    note="游戏已启动  ·  等待模组";
    if(info.runtime!="ready"||info.mods==null)return null;
    var module=info.mods.FirstOrDefault(m=>m.id==ID);
    if(module==null||module.state=="disabled"){note="游戏已启动  ·  米砂模组未启用";return null;}
    if(module.state=="failed" || module.state=="restore_failed"){note="模组异常  ·  请查看日志";return null;}
    if(!File.Exists(result)||File.GetLastWriteTimeUtc(result)<p.StartTime.ToUniversalTime())return null;
   }
   var r=Json.Deserialize<Report>(Read(result,Encoding.UTF8,4096));
   // Earlier versions share the same module ID.
   // Only a report from this session can attest to the running implementation.
   if(r.version!=Version){wrongVersion=true;note="游戏正在运行其他版本的米砂模组";return null;}
   if(!Bits(r.requested)||!Bits(r.applied))return null;
   note="已连接  ·  "+(r.scene=="world"?"大世界":r.scene=="character"?"角色页":r.scene=="formation"?"编队页":
    r.phase=="scanning"?"正在准备睡衣":r.phase=="blocked"?"跟随已中止":r.phase=="ready"?"跟随已暂停":"等待米砂出场");
   return r;
  }catch(Exception){return null;}
 }
 void Disable(string note,string hint){
  pending=null;
  foreach(var t in toggles){t.IsEnabled=false;t.IsChecked=false;}
  reset.IsEnabled=false;
  status.Text=note;readout.Text=hint;saved.Text="此面板适用于 "+Version;
 }
 void Refresh(){
  try{
   if(!CorrectInstall()){Disable("未检测到匹配的米砂模组","请先安装配套模组，当前配置保持不变。");return;}
   var settings=Parse(ReadProfile());
   string bits=ReadBits(settings),token=Token(settings),note;
   shownToken=token;shownPage=bits;
   bool wrongVersion;
   var r=Current(out note,out wrongVersion);
   if(wrongVersion){Disable(note,"请确认已安装配套模组并重启游戏。");return;}
   string live=bits;
   status.Text=note;
   if(r==null){pending=null;readout.Text="当前预设    "+Summary(bits);}
   else if(r.switch_id!=token){
    if(pending!=token){pending=token;since=DateTime.UtcNow;}
    readout.Text=(DateTime.UtcNow-since).TotalSeconds>3?"已保存，尚未收到游戏确认":"已保存，等待游戏确认…";
   }else{
    pending=null;live=r.requested;
    string label=r.scene=="idle"?"本次选择    "+Summary(live):"实际生效    "+Summary(r.applied);
    if(r.scene!="idle"){
     if(r.mesh=="building")label+="   ·   补面准备中";
     else if(r.mesh=="failed")label+="   ·   补面不可用";
     else if(live!=r.applied)label+="   ·   部分选项未生效";
    }
    readout.Text=label;
   }
   for(int i=0;i<3;i++){toggles[i].IsEnabled=true;toggles[i].IsChecked=live[i]=='1';}
   reset.IsEnabled=true;
   saved.Text="下次启动    "+Summary(bits)+(bits==live?"":"    ·    本次热键选择不同");
  }catch(Exception){
   Disable("无法读取衣料配置","请检查模组是否已安装。");
  }
 }
 [STAThread] public static int Main(string[] args){
#if COMPARE_TEST
  var modDir=Directory.CreateDirectory(Path.Combine(args[0],"mods",ID)).FullName;
  var stateDir=Directory.CreateDirectory(Path.Combine(args[0],"state",ID)).FullName;
  string manifest=Path.Combine(modDir,"mod.ini"),report=Path.Combine(stateDir,"compare.json"),host=Path.Combine(args[0],"status.json");
  string header="[mod]\r\napi=azlua1\r\nentry=main.lua\r\nid="+ID+"\r\nversion=";
  string active=Json.Serialize(new {pid=Process.GetCurrentProcess().Id,runtime="ready",mods=new[]{new {id=ID,state="active"}}});
  string previous=Json.Serialize(new {scene="world",requested="100",applied="100",switch_id=""});
  File.WriteAllText(Path.Combine(modDir,"main.lua"),"-- fixture");
  File.WriteAllText(manifest,header+"12.1.0");
  File.WriteAllText(host,active);File.WriteAllText(report,previous);
  var test=new Compare(args[0]);
  if(test.reset.IsEnabled)throw new Exception("old install accepted");
  File.WriteAllText(manifest,header+Version);
  test.Refresh();
  if(test.reset.IsEnabled)throw new Exception("old report accepted");
  try{test.Commit("111");throw new Exception("write allowed during old game session");}catch(IOException){}
  File.SetLastWriteTimeUtc(report,Process.GetCurrentProcess().StartTime.ToUniversalTime().AddMinutes(-1));
  test.Refresh();
  if(!test.reset.IsEnabled||test.shownPage!="101"||!test.readout.Text.StartsWith("当前预设"))throw new Exception("stale report blocked defaults");
  File.WriteAllText(host,active.Replace("active","disabled"));File.WriteAllText(report,previous);
  test.Refresh();
  if(!test.reset.IsEnabled||!test.status.Text.Contains("未启用"))throw new Exception("disabled module");
  File.WriteAllText(host,active);
  File.WriteAllText(report,Json.Serialize(new {version=Version,scene="world",requested="001",applied="001",switch_id=""}));
  test.Refresh();
  if(!test.reset.IsEnabled||!test.readout.Text.Contains("实际生效    裙摆惯性"))throw new Exception("active module not detected");
  File.WriteAllText(host,"{}");File.SetLastWriteTimeUtc(host,DateTime.UtcNow.AddMinutes(-1));
  test.Refresh();
  if(ReadBits(Parse("[options]\ncollision=0\npatch=1\n"))!="011")throw new Exception("INI override");
  foreach(int i in new[]{0,2,1,0,1,2}){
   string old=test.shownPage;
   test.toggles[i].IsChecked=old[i]!='1';test.Save(test.toggles[i],null);
   for(int j=0;j<3;j++)if((old[j]!=test.shownPage[j])!=(i==j))throw new Exception("wrong switch");
  }
  test.toggles[1].IsChecked=true;test.Save(test.toggles[1],null);
  test.Save(test.reset,null);
  var cfg=Parse(test.ReadProfile());
  if(ReadBits(cfg)!="000"||cfg["auto_outfit"]!="test_outfit"||cfg["other"]!="保留"||Token(cfg).Length!=32)throw new Exception("round trip");
  if(cfg["action"]!="record"||cfg["session"]!="4545"||cfg["nonce"]!="abc01234"||cfg["revision"]!="keep")
    throw new Exception("pending request changed");
  string fresh=Path.Combine(args[0],"new-"+Guid.NewGuid().ToString("N"));
  string moduleDir=Directory.CreateDirectory(Path.Combine(fresh,"mods",ID)).FullName;
  File.WriteAllText(Path.Combine(moduleDir,"mod.ini"),header+Version);
  File.WriteAllText(Path.Combine(moduleDir,"main.lua"),"-- fixture");
  var first=new Compare(fresh);
  if(!first.reset.IsEnabled||first.shownPage!="101"||File.Exists(first.config))throw new Exception("fresh install preview");
  first.Commit("001");
  var firstConfig=Parse(first.ReadProfile());
  if(firstConfig.Count!=4||ReadBits(firstConfig)!="001"||firstConfig.ContainsKey("auto_outfit"))throw new Exception("fresh install save");
  test.Commit(Defaults);test.Refresh();
  test.win.Measure(new Size(450,700));test.win.Arrange(new Rect(0,0,450,test.win.DesiredSize.Height));test.win.UpdateLayout();
  var panel=(FrameworkElement)test.win.Content;panel.Measure(new Size(436,680));panel.Arrange(new Rect(0,0,436,panel.DesiredSize.Height));panel.UpdateLayout();
  var bmp=new RenderTargetBitmap(436,(int)Math.Ceiling(panel.ActualHeight),96,96,PixelFormats.Pbgra32);
  bmp.Render(panel);var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bmp));
  using(var file=File.Create(Path.Combine(args[0],"panel.png")))png.Save(file);
  Console.WriteLine("Panel controls and profile preservation passed.");
#else
  try{
   var path=Release.ResolveRoot(args,Environment.GetEnvironmentVariable("AZURLUA_ROOT"));
   var panel=new Compare(path);
   panel.timer.Start();
   panel.win.ShowDialog();
  }catch(Exception ex){MessageBox.Show(ex.Message,"米砂 · 衣料对照");return 1;}
#endif
  return 0;
 }
}
