using System;
using System.Drawing;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class StudioWindow : Form {
    readonly WebView2 view = new WebView2();
    readonly Uri page;
    readonly string profile;
    readonly bool check;
    readonly IntPtr ownerProcess;
    [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access,bool inherit,int pid);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr handle,uint timeout);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    bool ready, exiting, waiting;
    readonly Timer deadline = new Timer { Interval = 6500 };
    readonly Timer watchdog = new Timer { Interval = 1000 };

    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr level);
    [DllImport("shell32.dll")] static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)]string name);

    StudioWindow(Uri url, string data, int parent, bool selfTest) {
        page=url; profile=data; check=selfTest; ownerProcess=OpenProcess(0x100000,false,parent);
        Text="机序  ·  MechStudio    |    机械设计工作台";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition=FormStartPosition.CenterScreen;
        Rectangle screen=Screen.PrimaryScreen.WorkingArea;
        double scale;
        using(var g=Graphics.FromHwnd(IntPtr.Zero))scale=g.DpiX/96.0;
        Size=new Size(Math.Min((int)(1480*scale),screen.Width),Math.Min((int)(970*scale),screen.Height));
        MinimumSize=new Size(Math.Min(910,screen.Width),Math.Min(620,screen.Height));
        if(screen.Width<1500*scale || screen.Height<980*scale) WindowState=FormWindowState.Maximized;
        BackColor=Color.FromArgb(244,245,241);
        view.Dock=DockStyle.Fill;
        view.DefaultBackgroundColor=BackColor;
        Controls.Add(view);
        Shown+=async (s,e)=>{await Initialize();};
        FormClosing+=ClosingWindow;
        FormClosed+=(s,e)=>{deadline.Stop();watchdog.Stop();view.Dispose();if(ownerProcess!=IntPtr.Zero)CloseHandle(ownerProcess);};
        deadline.Tick+=(s,e)=>{deadline.Stop();if(waiting)ConfirmForceClose();};
        watchdog.Tick+=(s,e)=>{if(ownerProcess!=IntPtr.Zero && WaitForSingleObject(ownerProcess,0)==0)Finish();};
        watchdog.Start();
    }

    bool Local(string address) {
        Uri u;
        return Uri.TryCreate(address,UriKind.Absolute,out u) && u.Scheme==page.Scheme && u.Host==page.Host && u.Port==page.Port && u.AbsolutePath.StartsWith(page.AbsolutePath,StringComparison.Ordinal);
    }
    async Task Initialize() {
        try {
            var options=new CoreWebView2EnvironmentOptions();
            options.AreBrowserExtensionsEnabled=false;
            options.AllowSingleSignOnUsingOSPrimaryAccount=false;
            var env=await CoreWebView2Environment.CreateAsync(null,profile,options);
            if(IsDisposed)return;
            await view.EnsureCoreWebView2Async(env);
            if(IsDisposed)return;
            var core=view.CoreWebView2;
            var cfg=core.Settings;
            cfg.AreDevToolsEnabled=false;cfg.AreDefaultContextMenusEnabled=false;
            cfg.IsStatusBarEnabled=false;cfg.AreBrowserAcceleratorKeysEnabled=false;
            cfg.IsPasswordAutosaveEnabled=false;cfg.IsGeneralAutofillEnabled=false;
            cfg.IsBuiltInErrorPageEnabled=false;cfg.AreHostObjectsAllowed=false;
            cfg.IsSwipeNavigationEnabled=false;cfg.IsWebMessageEnabled=true;
            view.AllowExternalDrop=true;
            core.NavigationStarting+=(s,e)=>{e.Cancel=e.Uri!=page.AbsoluteUri;};
            core.FrameNavigationStarting+=(s,e)=>{e.Cancel=e.Uri!="about:srcdoc" && e.Uri!="about:blank";};
            core.NewWindowRequested+=(s,e)=>{e.Handled=true;};
            core.LaunchingExternalUriScheme+=(s,e)=>{e.Cancel=true;};
            core.PermissionRequested+=(s,e)=>{e.State=CoreWebView2PermissionState.Deny;};
            core.AddWebResourceRequestedFilter("*",CoreWebView2WebResourceContext.All);
            core.WebResourceRequested+=(s,e)=>{
                string address=e.Request.Uri;
                if(!Local(address) && !address.StartsWith("data:") && !address.StartsWith("blob:"+page.GetLeftPart(UriPartial.Authority)+"/") && address!="about:srcdoc" && address!="about:blank")
                    e.Response=env.CreateWebResourceResponse(new MemoryStream(),403,"Blocked","Content-Type: text/plain");
            };
            core.DownloadStarting+=(s,e)=>{
                string uri=e.DownloadOperation.Uri;
                if(!uri.StartsWith("blob:"+page.GetLeftPart(UriPartial.Authority)+"/")){e.Cancel=true;return;}
                var wait=e.GetDeferral();
                BeginInvoke(new Action(()=>{
                    try {
                        using(var box=new SaveFileDialog()) {
                            box.FileName=Path.GetFileName(e.ResultFilePath);box.OverwritePrompt=true;
                            if(box.ShowDialog(this)==DialogResult.OK){e.ResultFilePath=box.FileName;e.Handled=true;}
                            else e.Cancel=true;
                        }
                    }finally{wait.Complete();}
                }));
            };
            core.WebMessageReceived+=(s,e)=>{
                if(e.Source!=page.AbsoluteUri)return;
                string msg=e.TryGetWebMessageAsString();
                if(msg=="quit")BeginInvoke(new Action(Close));
                if(msg=="saved" && waiting)BeginInvoke(new Action(Finish));
                if(msg=="cancel" || msg=="failed") {waiting=false;deadline.Stop();if(msg=="failed")BeginInvoke(new Action(ConfirmForceClose));}
            };
            core.ProcessFailed+=(s,e)=>{
                if(e.ProcessFailedKind==CoreWebView2ProcessFailedKind.BrowserProcessExited || e.ProcessFailedKind==CoreWebView2ProcessFailedKind.RenderProcessExited)
                    BeginInvoke(new Action(()=>Fail("窗口渲染进程已退出，请重新打开机序。")));
            };
            core.NavigationCompleted+=async (s,e)=>{
                if(!e.IsSuccess){if(!ready)Fail("无法载入本地工作台，请检查完整解压的程序文件。");return;}
                ready=true;
                if(check)await Smoke(core);
            };
            core.Navigate(page.AbsoluteUri);
        } catch(Exception ex) {
            if(!IsDisposed)Fail("无法初始化独立窗口。请安装或更新 Microsoft Edge WebView2 Runtime，并保留 desktop 目录。\n"+ex.Message);
        }
    }
    async Task Smoke(CoreWebView2 core){
        try {
            for(int i=0;i<80;i++){
                if(await core.ExecuteScriptAsync("!!document.querySelector('#subject')")=="true")break;
                await Task.Delay(150);
            }
            string result=await core.ExecuteScriptAsync("[!!document.querySelector('#subject'),meta.builtins.length,meta.projects.length,!!document.querySelector('#models'),!!document.querySelector('#totalCost')]");
            var ext=await core.Profile.GetBrowserExtensionsAsync();
            if(!result.StartsWith("[true,30,") || !result.EndsWith(",true,true]"))throw new Exception(result);
            foreach(var item in ext){
                File.AppendAllText(Path.Combine(profile,"extensions.txt"),item.Name+" "+item.Id+" "+item.IsEnabled+"\n");
                if(item.IsEnabled && item.Id!="dgiklkfkllikcanfonkcabmbdfmgleag" && item.Id!="mhjfbmdgcfjbbpaeojofohoefgiehjai")throw new Exception("Unexpected extension: "+item.Name);
            }
            await core.ExecuteScriptAsync("document.querySelector('#subject').value='曲柄滑块试验台';document.querySelector('#mode').value='slider';document.querySelector('#totalCost').value='1250';document.querySelector('#totalCost').dispatchEvent(new Event('input'));document.querySelector('#begin').click()");
            await Task.Delay(650);
            if(await core.ExecuteScriptAsync("document.querySelector('#budgetBar').innerText.includes('1,250.00')")!="true")throw new Exception("budget");
            if(await core.ExecuteScriptAsync("!!document.querySelector('#stage iframe')")!="true")throw new Exception("3D preview not ready");
            using(var file=File.Create(Path.Combine(profile,"desktop.png")))await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,file);
            File.WriteAllText(Path.Combine(profile,"smoke.txt"),result+" extensions="+ext.Count+" statusbar="+core.Settings.IsStatusBarEnabled+" pid="+Process.GetCurrentProcess().Id);
            await core.ExecuteScriptAsync("document.querySelector('#title').value='关窗即时保存';document.querySelector('#title').dispatchEvent(new Event('input'))");
            if(result.StartsWith("[true,30,0,"))BeginInvoke(new Action(Close));
            else await core.ExecuteScriptAsync("document.querySelector('#exit').click()");
        }catch(Exception ex){Fail(ex.ToString());}
    }
    void Fail(string message){
        if(exiting)return;
        Environment.ExitCode=1;
        if(check){Console.Error.WriteLine(message);File.WriteAllText(Path.Combine(profile,"failure.txt"),message);}
        else MessageBox.Show(this,message,"机序 · 窗口启动失败",MessageBoxButtons.OK,MessageBoxIcon.Error);
        Finish();
    }
    void ConfirmForceClose(){
        waiting=false;deadline.Stop();
        if(check){Fail("未收到项目保存确认");return;}
        if(MessageBox.Show(this,"未能确认保存。现在退出可能丢失尚未保存的内容，仍然退出？","机序",MessageBoxButtons.YesNo,MessageBoxIcon.Warning)==DialogResult.Yes)Finish();
    }
    void Finish(){if(!exiting){exiting=true;Close();}}
    void ClosingWindow(object sender,FormClosingEventArgs e){
        if(exiting || !ready || e.CloseReason==CloseReason.WindowsShutDown)return;
        e.Cancel=true;if(waiting)return;
        waiting=true;deadline.Start();
        try{view.CoreWebView2.PostWebMessageAsString("closing");}catch{BeginInvoke(new Action(ConfirmForceClose));}
    }
    [STAThread] static void Main(string[] args){
        try {
            try{SetProcessDpiAwarenessContext(new IntPtr(-4));}catch(EntryPointNotFoundException){}
            SetCurrentProcessExplicitAppUserModelID("MechStudio.Desktop");
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            Uri url;
            if(args.Length<3 || !Uri.TryCreate(args[0],UriKind.Absolute,out url) || url.Scheme!="http" || url.Host!="127.0.0.1")throw new Exception("请从 MechStudio.exe 启动程序。");
            Application.Run(new StudioWindow(url,args[1],int.Parse(args[2]),args.Length>3 && args[3]=="--check"));
        }catch(Exception ex){Environment.ExitCode=1;if(args.Length>3){Console.Error.WriteLine(ex);File.WriteAllText(Path.Combine(args[1],"fatal.txt"),ex.ToString());}else MessageBox.Show(ex.Message,"机序 · 启动失败");}
    }
}
