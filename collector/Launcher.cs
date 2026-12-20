using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class ArkoLauncher {
    [STAThread]
    static void Main() {
        try {
            var root = Directory.GetParent(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\')).FullName;
            var python = Path.Combine(root, @"backend\.venv\Scripts\pythonw.exe");
            var dashboard = Path.Combine(root, @"collector\desktop.py");
            if (!File.Exists(python) || !File.Exists(dashboard))
                throw new FileNotFoundException("Keep the launcher in the Arko Update outputs folder. Use the desktop shortcut to open it.");
            var p = new ProcessStartInfo(python, "-B \"" + dashboard + "\"");
            p.WorkingDirectory = root;
            p.UseShellExecute = false;
            p.CreateNoWindow = true;
            Process.Start(p);
        } catch(Exception e) {
            MessageBox.Show(e.Message, "Arko Notice Collector", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
