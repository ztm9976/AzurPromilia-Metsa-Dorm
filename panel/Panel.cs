using System;
using System.IO;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Threading;

namespace Atelier {
 internal sealed partial class MetsaPanel {
  const string DefaultRoot=@"E:\AzurLuaModLoader";
  const string AutoNote="下次启动游戏或在管理器中重新勾选模组，都会自动恢复。";
  readonly Window ui;
  readonly MetsaSession session;
  readonly DispatcherTimer timer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(1)};
  MetsaView current;
  string notice="";
  DateTime until;
  T Get<T>(string name) where T:class {return (T)ui.FindName(name);}
  Button Btn(string name){return Get<Button>(name);}
  TextBlock Txt(string name){return Get<TextBlock>(name);}
  static Brush Color(string hex){var b=(Brush)new BrushConverter().ConvertFromString(hex);b.Freeze();return b;}
  internal static string ResolveRoot(string[] args,string configured){
   string path;
   if(args.Length==0)path=String.IsNullOrWhiteSpace(configured)?DefaultRoot:configured;
   else if(args.Length==2&&args[0]=="--root")path=args[1];
   else throw new ArgumentException("请使用 --root 指定 AzurLua 管理器的本机绝对路径。");
   if(String.IsNullOrWhiteSpace(path)||!Regex.IsMatch(path,@"\A[A-Za-z]:[\\/]"))
    throw new ArgumentException("请使用包含盘符的本机绝对路径。");
   return Path.GetFullPath(path);
  }
  internal MetsaPanel(MetsaSession source){
   session=source;
   using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Panel.xaml"))
    ui=(Window)XamlReader.Load(stream);
   Btn("Refresh").Click+=delegate{Refresh();Notify("已刷新状态。",2);};
   Btn("Pin").Click+=delegate{ui.Topmost=!ui.Topmost;Btn("Pin").Content=ui.Topmost?"取消置顶":"置顶";};
   Btn("Primary").Click+=Click;
   Btn("Secondary").Click+=Click;
   timer.Tick+=delegate{Refresh();};
   ui.Closed+=delegate{timer.Stop();};
   Refresh();
  }
  void Notify(string text,int seconds){
   notice=text;until=DateTime.UtcNow.AddSeconds(seconds);Render();
  }
  void Refresh(){
   var next=session.Read();
   if(current!=null&&(current.Nonce!=next.Nonce||current.Phase!=next.Phase||current.Pid!=next.Pid||current.Auto!=next.Auto))
    until=DateTime.MinValue;
   current=next;
   Render();
  }
  void Click(object sender,RoutedEventArgs e){
   string action=((Button)sender).Tag as string;
   if(!current.Allowed(action))return;
   try{
    session.Send(action);
    Refresh();
    Notify(action=="record"?"正在核对睡衣。":action=="restore"?"已请求还原。":"已请求启动跟随。",2);
   }catch(InvalidOperationException ex){Refresh();Notify(ex.Message,5);}
  }
  static string Label(MetsaView v){
   switch(v.Phase){
    case "ready":return v.Auto?"已暂停":"待确认";
    case "blocked":return v.Auto?"跟随中断":"需重新确认";
    case "active":return "已开启";
    case "captured":return v.Auto?"等待还原":"睡衣已确认";
    case "scanning":return "正在准备";
    case "restore_failed":return "还原未完成";
    case "waiting_world":return v.Allowed("restore")?"等待出场":"等待场景";
    case "disabled":return "未启用";
    case "missing":return "未安装";
    case "incompatible":return "版本不匹配";
    case "error":return "请刷新";
    default:return "等待游戏";
   }
  }
  static string Guide(MetsaView v){
   switch(v.Phase){
    case "ready":return v.Auto?"米砂已恢复原皮。点击「恢复自动跟随」即可继续，无需再次确认。\n"+AutoNote:
      "请先在宿舍让穿着「胧夜弥纱」的米砂出现在画面中，再点击「确认睡衣」。\n本次游戏已确认过时，也可在大世界重新关联。";
    case "captured":return v.Auto?"请先暂停并还原，再恢复自动跟随。":
      "回到大世界，切换到原皮米砂，站稳后点击「启动跟随」。\n本次游戏只需确认一次睡衣。";
    case "active":return v.Auto?"米砂出场时会自动穿上「胧夜弥纱」。关闭此窗口后仍会继续跟随。\n"+AutoNote:
      "米砂已穿上「胧夜弥纱」。关闭此窗口后仍会继续跟随。\n停止并还原后，需要重新关联本次确认。";
    case "waiting_world":return !v.Allowed("restore")?v.Text:v.Auto?
      "自动跟随已开启，等待米砂出场。按 F8 暂停。\n"+AutoNote:
      "正在等待米砂重新出场。返回大世界后会自动续穿，无需再次确认。";
    case "scanning":return "正在准备米砂的睡衣，请保持当前画面。需要取消时可随时还原。";
    case "restore_failed":return "请保持模组启用，再试一次还原。\n"+v.Text;
    case "offline":return v.Auto?"请保持模组勾选。游戏启动后，米砂出场时会自动换装，无需打开此窗口。":v.Text;
    case "blocked":return v.Text+"\n"+(v.Auto?"处理完成后点击「恢复自动跟随」。":"处理完成后请重新确认睡衣。");
    default:return v.Text;
   }
  }
  void SetAction(string id,string action,string caption){
   var b=Btn(id);
   b.Content=caption;b.Tag=action;
   b.IsEnabled=current.Allowed(action)&&(!session.Waiting||action=="restore");
   b.Visibility=action==null&&id=="Secondary"?Visibility.Collapsed:Visibility.Visible;
  }
  void Render(){
   var v=current;
   bool stop=v.Allowed("restore");
   bool follow=v.Phase=="active"||(stop&&v.Phase=="waiting_world");
   bool warning=v.Phase=="blocked"||v.Phase=="restore_failed"||v.Phase=="error"||v.Phase=="incompatible";
   Txt("Mode").Text=v.Auto?"自动跟随":"手动跟随";
   Txt("Phase").Text=Label(v);
   Get<Border>("Badge").Background=Color(warning?"#FFF0D7":follow?"#E2F5EF":"#F1EEFD");
   Txt("Phase").Foreground=Color(warning?"#96651C":follow?"#217562":"#685DA1");
   Get<System.Windows.Shapes.Ellipse>("Dot").Fill=Color(warning?"#C78723":follow?"#359F81":"#897ACE");
   Txt("Hint").Text=Guide(v);Txt("Hint").ToolTip=v.Text;
   string primary=v.Allowed("resume_auto")?"resume_auto":v.Allowed("record")?"record":v.Allowed("apply")?"apply":stop?"restore":null;
   string restore=v.Phase=="restore_failed"?"重试还原":v.Auto?"暂停并还原":"停止并还原";
   SetAction("Primary",primary,primary=="record"?"确认睡衣":primary=="apply"?"启动跟随":
      primary=="resume_auto"?"恢复自动跟随":primary=="restore"?restore:"等待模组就绪");
   SetAction("Secondary",stop&&primary!="restore"?"restore":null,restore);
   bool pending=DateTime.UtcNow<until;
   Get<StackPanel>("Shortcut").Visibility=follow&&!pending?Visibility.Visible:Visibility.Collapsed;
   Txt("ShortcutText").Text=v.Auto?"游戏内暂停并还原":"游戏内停止并还原";
   Txt("Feedback").Text=pending?notice:follow?"":v.Phase=="scanning"?v.Text:"";
   Txt("Feedback").ToolTip=Txt("Feedback").Text;
  }
#if !METSA_FIXTURE
  [STAThread] public static int Main(string[] args){
   try{
    string root=ResolveRoot(args,Environment.GetEnvironmentVariable("AZURLUA_ROOT"));
    bool first;
    using(var mutex=new Mutex(true,@"Local\AP_MetsaDorm_01",out first)){
     if(!first){
      try{using(var signal=EventWaitHandle.OpenExisting(@"Local\AP_MetsaDorm_Show"))signal.Set();}
      catch(WaitHandleCannotBeOpenedException){MessageBox.Show("程序已在运行，请切换至现有窗口。","米砂 · 胧夜弥纱");}
      return 0;
     }
     var app=new Application();
     var panel=new MetsaPanel(new MetsaSession(root));
     using(var signal=new EventWaitHandle(false,EventResetMode.AutoReset,@"Local\AP_MetsaDorm_Show")){
      var wake=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(250)};
      wake.Tick+=delegate{
       if(!signal.WaitOne(0))return;
       if(panel.ui.WindowState==WindowState.Minimized)panel.ui.WindowState=WindowState.Normal;
       panel.ui.Show();panel.ui.Activate();panel.ui.Focus();
      };
      wake.Start();panel.timer.Start();
      try{return app.Run(panel.ui);}finally{wake.Stop();}
     }
    }
   }catch(Exception ex){MessageBox.Show(ex.Message,"米砂 · 胧夜弥纱");return 1;}
  }
#endif
 }
}
