// Start Bud.exe - double-click launcher (runs botctl.ps1 start).
// Put the exe in the bot folder (or one folder below it). Build with build_launcher.ps1.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Start Bud")]
[assembly: System.Reflection.AssemblyProduct("Bud")]

static class StartRustBot
{
    static string FindBotDir()
    {
        string here = AppDomain.CurrentDomain.BaseDirectory;
        foreach (var dir in new[] { here, Path.Combine(here, "..") })
            if (File.Exists(Path.Combine(dir, "botctl.ps1"))) return Path.GetFullPath(dir);
        return null;
    }

    [STAThread]
    static void Main()
    {
        string BotDir = FindBotDir();
        if (BotDir == null)
        {
            MessageBox.Show("Can't find botctl.ps1.\n\nPut this exe inside the bot folder.",
                "Bud", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        string script = Path.Combine(BotDir, "botctl.ps1");

        var psi = new ProcessStartInfo("powershell.exe",
            "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\" start")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = BotDir,
        };

        string output;
        using (var p = Process.Start(psi))
        {
            output = (p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd()).Trim();
            p.WaitForExit();
        }

        MessageBoxIcon icon = MessageBoxIcon.Information;
        if (output.Contains("already running")) icon = MessageBoxIcon.Warning;
        else if (!output.Contains("Bot started")) icon = MessageBoxIcon.Error;

        MessageBox.Show(output.Length > 0 ? output : "No response from the bot script.",
            "Bud", MessageBoxButtons.OK, icon);
    }
}
