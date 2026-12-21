#if !METSA_FIXTURE
#error This program is only for synthetic session tests.
#endif
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using AzLua;

namespace Atelier {
 internal sealed partial class MetsaPanel {
  static int checks;
  static string sandbox,config;
  static ModStatus state;
  static RuntimeStatus data;
  static void Assert(bool ok,string name){
   if(!ok)throw new Exception("Verification failed: "+name);
   checks++;
  }
  static MetsaSession Fixture(){return new MetsaSession(sandbox){Simulate=delegate{return data;}};}
  static void Mode(bool auto){
   File.WriteAllText(config,"[options]\r\nreserved=保留\r\ncollision=0\r\npatch=1\r\ninertia=0\r\nswitch_id=keep\r\n"+
      (auto?"auto_outfit=metsa_107004_11a\r\n":""),Encoding.Unicode);
  }
  static void Reject(MetsaSession s,string action,string name){
   string before=File.ReadAllText(config);
   bool rejected=false;
   try{s.Send(action);}catch(InvalidOperationException){rejected=true;}
   Assert(rejected&&File.ReadAllText(config)==before,name);
  }
  static void CheckRequest(MetsaPanel panel,string button,string action,bool auto){
   panel.Click(panel.Btn(button),new RoutedEventArgs());
   var values=new Store(sandbox).ReadOptions(new Mod{Id=MetsaSession.Id});
   Assert(values["action"]==action&&values["session"]==data.pid.ToString()&&values["nonce"]==state.message.Substring(1,8),"fresh "+action);
   Assert(Regex.IsMatch(values["revision"],"^[a-f0-9]{32}$")&&values["reserved"]=="保留","request format");
   Assert(values.ContainsKey("auto_outfit")==auto&&(!auto||values["auto_outfit"]=="metsa_107004_11a"),"preference retained");
   Assert(values["collision"]=="0"&&values["patch"]=="1"&&values["inertia"]=="0"&&values["switch_id"]=="keep","cloth preset retained");
  }
  static byte[] Png(FrameworkElement element,int scale){
   var bitmap=new RenderTargetBitmap((int)element.ActualWidth*scale,(int)element.ActualHeight*scale,96*scale,96*scale,PixelFormats.Pbgra32);
   var visual=new DrawingVisual();
   using(var dc=visual.RenderOpen())dc.DrawRectangle(new VisualBrush(element),null,new Rect(0,0,element.ActualWidth,element.ActualHeight));
   bitmap.Render(visual);
   var encoder=new PngBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(bitmap));
   using(var stream=new MemoryStream()){encoder.Save(stream);return stream.ToArray();}
  }
  void Preview(string output){
   var surface=(FrameworkElement)ui.Content;
   surface.Measure(new Size(692,447));surface.Arrange(new Rect(0,0,692,447));surface.UpdateLayout();
   File.WriteAllBytes(Path.Combine(output,"preview.png"),Png(surface,2));
   byte[] icon=Png(Get<Border>("Brand"),4);
   using(var writer=new BinaryWriter(File.Create(Path.Combine(output,"Metsa.ico")))){
    writer.Write(new byte[]{0,0,1,0,1,0,152,152,0,0,1,0,32,0});
    writer.Write(icon.Length);writer.Write(22);writer.Write(icon);
   }
  }
  static void Verify(string output){
   string drive=Path.GetPathRoot(output);
   Assert(Release.ResolveRoot(new string[0],null)==drive+"AzurLuaModLoader","same drive default");
   Assert(Release.ResolveRoot(new string[0],drive+"Sample Folder")==drive+"Sample Folder","environment");
   Assert(Release.ResolveRoot(new[]{"--root",drive+"示例目录"},drive+"Other")==drive+"示例目录","argument");
   foreach(string invalid in new[]{"","relative",@"\\server\share","D:relative",drive+"invalid:ads"}){
    bool denied=false;
    try{Release.ResolveRoot(new[]{"--root",invalid},null);}catch(ArgumentException){denied=true;}
    Assert(denied,"reject invalid path");
   }
   sandbox=Path.Combine(output,"fixture-"+Guid.NewGuid().ToString("N"));
   Assert(Fixture().Read().Phase=="missing"&&!Directory.Exists(sandbox),"read-only startup");
   string dir=Path.Combine(sandbox,"mods",MetsaSession.Id);
   Directory.CreateDirectory(dir);
   Directory.CreateDirectory(Path.Combine(sandbox,"config"));
   config=Path.Combine(sandbox,"config",MetsaSession.Id+".ini");
   string ini=Path.Combine(dir,"mod.ini"),enabled=Path.Combine(sandbox,"enabled.ini");
   string manifest="[mod]\napi=azlua1\nid="+MetsaSession.Id+"\nversion="+MetsaSession.Version+"\nname=Fixture\nentry=main.lua\nenabled=false\n";
   File.WriteAllText(Path.Combine(dir,"main.lua"),"-- inert fixture");
   File.WriteAllText(ini,manifest.Replace(MetsaSession.Version,"9.9.9"));
   Assert(Fixture().Read().Phase=="incompatible","incompatible");
   File.WriteAllText(ini,manifest);
   File.WriteAllText(Path.Combine(sandbox,"settings.json"),"{\"Enabled\":{\""+MetsaSession.Id+"\":true}}");
   File.WriteAllText(enabled,"[mods]\r\n"+MetsaSession.Id+"=0\r\n",Encoding.Unicode);
   Mode(false);
   var disabled=Fixture().Read();
   Assert(disabled.Phase=="disabled"&&disabled.Text.Contains("「米砂 · 胧夜弥纱」"),"disabled guidance");
   File.WriteAllText(enabled,"[mods]\r\n"+MetsaSession.Id+"=1\r\n",Encoding.Unicode);
   Assert(Fixture().Read().Phase=="offline","offline");
   state=new ModStatus{id=MetsaSession.Id,state="ready",message="[abc01234] 合成状态"};
   data=new RuntimeStatus{schema=1,pid=4545,runtime="ready",mods=new[]{state}};
   var panel=new MetsaPanel(Fixture());
   string[] actions={"record","apply","resume_auto","restore"};
   foreach(bool auto in new[]{false,true}){
    Mode(auto);
    panel=new MetsaPanel(Fixture());
    string original=File.ReadAllText(config);
    foreach(var phase in new[]{"ready","captured","active","waiting_world","scanning","restore_failed","blocked","disabled","unknown"}){
     state.state=phase;panel.Refresh();
     bool start=phase=="ready"||phase=="blocked";
     bool stop=phase!="ready"&&phase!="disabled"&&phase!="unknown";
     var expected=new[]{!auto&&start,!auto&&phase=="captured",auto&&start,stop};
     for(int i=0;i<actions.Length;i++){
      string action=actions[i];
      Assert(panel.current.Allowed(action)==expected[i],"permission "+phase+" "+action);
      Assert(new[]{"Primary","Secondary"}.Any(k=>panel.Btn(k).IsEnabled&&panel.Btn(k).Visibility==Visibility.Visible&&
         (string)panel.Btn(k).Tag==action)==expected[i],"button "+phase+" "+action);
      if(!expected[i]){var bad=Fixture();bad.Read();Reject(bad,action,"deny "+phase+" "+action);}
     }
    }
    Assert(File.ReadAllText(config)==original,"refresh is read only");
    foreach(var phase in new[]{"ready",auto?"blocked":"captured"}){
     state.state=phase;state.message="[123abc45] 合成状态";
     panel=new MetsaPanel(Fixture());
     CheckRequest(panel,"Primary",auto?"resume_auto":phase=="ready"?"record":"apply",auto);
     state.state="scanning";state.message="[123abc46] 准备中";panel.Refresh();
     Assert(panel.session.Waiting&&panel.Btn("Primary").IsEnabled,"emergency restore");
     CheckRequest(panel,"Primary","restore",auto);
    }
   }
   state.state="ready";
   var s=Fixture();
   s.Read();data.pid++;Reject(s,"resume_auto","stale PID");
   s.Read();state.message="[abcd1234] 合成状态";Reject(s,"resume_auto","stale nonce");
   s.Read();state.state="blocked";Reject(s,"resume_auto","stale phase");
   s.Read();File.WriteAllText(config,File.ReadAllText(config).Replace("switch_id=keep","switch_id=changed"),Encoding.Unicode);
   Reject(s,"resume_auto","stale cloth preset");
   s.Read();Mode(false);Reject(s,"resume_auto","stale preference");
   s.Read();Mode(true);Reject(s,"record","manual request after mode change");
   s.Read();s.Send("resume_auto");Reject(s,"resume_auto","spent ticket");
   foreach(string header in new[]{"","[ABCDEF02] 状态","[ab123] 状态","[12345678]","无凭据"}){
    state.message=header;
    Assert(Fixture().Read().Pid==0,"invalid response header");
   }
   state.state="waiting_world";state.message="等待场景";
   Assert(!Fixture().Read().Allowed("restore"),"transition without token");
   state.message="[bc012345] 合成状态";data.mods=new[]{state,state};
   Assert(Fixture().Read().Phase=="offline","duplicate status");data.mods=new[]{state};
   File.AppendAllText(config,"auto_outfit=metsa_107004_11a\r\n",Encoding.Unicode);
   Assert(Fixture().Read().Phase=="error","duplicate mode");
   Mode(true);
   state.state="active";state.message="[a1b2c3d4] 米砂的睡衣跟随中。按 F8 暂停。";
   panel=new MetsaPanel(Fixture());
   Assert(panel.ui.Title=="米砂 · 胧夜弥纱"&&panel.Txt("Header").Text=="米砂 · 宿舍装扮"&&
       panel.Txt("OutfitName").Text=="胧夜弥纱"&&panel.Txt("Phase").Text=="已开启"&&
       panel.Btn("Primary").Content.ToString()=="暂停并还原","preview");
   panel.Preview(output);
  }
  [STAThread] public static int Main(){
   try{
    new Application();
    string output=AppDomain.CurrentDomain.BaseDirectory;
    Verify(output);
    File.WriteAllText(Path.Combine(output,"verification.json"),"{\"scope\":\"synthetic-only\",\"passed\":"+checks+",\"preview\":\"preview.png\"}\n",new UTF8Encoding(false));
    Console.WriteLine("PASS "+checks+" synthetic checks. No live session.");
    return 0;
   }catch(Exception ex){Console.Error.WriteLine(ex);return 1;}
  }
 }
}
