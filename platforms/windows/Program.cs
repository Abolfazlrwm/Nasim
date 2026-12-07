using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Nasim;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new CompanionWindow());
    }
}

internal sealed class CompanionWindow : Form
{
    private readonly WebView2 browser = new() { Dock = DockStyle.Fill };
    public CompanionWindow()
    {
        Text = "نسیم همراه";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize = new Size(960, 720);
        MinimumSize = new Size(360, 400);
        Controls.Add(browser);
        Shown += OpenCompanion;
    }
    private async void OpenCompanion(object? sender, EventArgs args)
    {
        try
        {
            var folder = Path.Combine(AppContext.BaseDirectory, "Web");
            if (!File.Exists(Path.Combine(folder, "companion", "index.html")))
                throw new FileNotFoundException();
            var profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NasimCompanion", "WebView");
            await browser.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(userDataFolder: profile));
            var core = browser.CoreWebView2;
            core.Settings.IsWebMessageEnabled = false;
            core.Settings.AreHostObjectsAllowed = false;
            core.Settings.AreDevToolsEnabled = false;
            core.NewWindowRequested += (_, e) => e.Handled = true;
            core.PermissionRequested += (_, e) => e.State = CoreWebView2PermissionState.Deny;
            core.DownloadStarting += (_, e) => e.Cancel = true;
            core.NavigationStarting += (_, e) => {
                if (e.Uri != "https://nasim.local/companion/index.html") e.Cancel = true;
            };
            core.SetVirtualHostNameToFolderMapping("nasim.local", folder, CoreWebView2HostResourceAccessKind.DenyCors);
            core.Navigate("https://nasim.local/companion/index.html");
        }
        catch (Exception error)
        {
            MessageBox.Show($"اجزای برنامه یا WebView2 در دسترس نیست. بسته را کامل استخراج کنید.\n{error.GetType().Name}", Text);
            Close();
        }
    }
}
