// Start Bud.exe - double-click launcher (runs app\botctl.ps1 start).
// Put the exe in the Bud folder (build_launcher.ps1 puts it there).
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Start Bud")]
[assembly: System.Reflection.AssemblyProduct("Bud")]

static class StartRustBot
{
    static string FindScript()
    {
        string here = AppDomain.CurrentDomain.BaseDirectory;
        foreach (var dir in new[] { here, Path.Combine(here, "..") })
            foreach (var rel in new[] { @"app\botctl.ps1", "botctl.ps1" })
                if (File.Exists(Path.Combine(dir, rel))) return Path.GetFullPath(Path.Combine(dir, rel));
        return null;
    }

    [STAThread]
    static void Main()
    {
        string script = FindScript();
        if (script == null)
        {
            MessageBox.Show("Can't find app\\botctl.ps1.\n\nPut this exe in the Bud folder.",
                "Bud", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        string BotDir = Path.GetDirectoryName(script);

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
