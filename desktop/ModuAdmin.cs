using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace ModuAdmin
{
    static class Program
    {
        private const string DefaultUrl = "https://modu.42.121.17.239.sslip.io/admin/";

        [STAThread]
        static void Main(string[] args)
        {
            try
            {
                string exeDir = AppDomain.CurrentDomain.BaseDirectory;
                string url = ReadConfig(exeDir) ?? DefaultUrl;

                // 允许命令行覆盖，便于排错
                if (args.Length > 0 && args[0].StartsWith("http")) url = args[0];

                string edge = FindEdge();
                if (edge == null)
                {
                    MessageBox.Show(
                        "找不到 Microsoft Edge。\n\n" +
                        "本程序依赖系统自带的 Edge（Windows 10/11 默认都有）。\n" +
                        "请更新 Windows 或手动安装 Edge 后重试。",
                        "墨读后台", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return;
                }

                // 浏览器配置目录：按顺序找第一个能写的
                string profile = PickProfileDir(exeDir);
                if (profile == null)
                {
                    MessageBox.Show("无法创建程序数据目录，请把本程序放到有写入权限的目录（例如桌面）。",
                        "墨读后台", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return;
                }

                var psi = new ProcessStartInfo(edge);
                psi.Arguments =
                    "--app=" + url + " " +
                    "--user-data-dir=\"" + profile + "\" " +
                    "--ignore-certificate-errors " +
                    "--no-first-run --no-default-browser-check " +
                    "--window-size=1440,900 " +
                    "--disable-features=Translate,MediaRouter";
                psi.UseShellExecute = false;

                Process p = Process.Start(psi);
                if (p != null) p.WaitForExit();
            }
            catch (Exception ex)
            {
                MessageBox.Show("启动失败：\n" + ex.Message, "墨读后台",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        /// <summary>读 exe 同目录的 config.txt，第一行是后台地址</summary>
        static string ReadConfig(string dir)
        {
            try
            {
                string f = Path.Combine(dir, "config.txt");
                if (!File.Exists(f)) return null;
                foreach (string line in File.ReadAllLines(f, Encoding.UTF8))
                {
                    string s = line.Trim();
                    if (s.StartsWith("http")) return s;
                }
            }
            catch { }
            return null;
        }

        /// <summary>找一个可写的配置目录：exe 同目录优先（绿色软件），退到临时目录</summary>
        static string PickProfileDir(string exeDir)
        {
            string[] candidates = {
                Path.Combine(exeDir, "data", "profile"),
                Path.Combine(Path.GetTempPath(), "ModuAdmin", "profile"),
                Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData), "ModuAdmin", "profile"),
            };
            foreach (string c in candidates)
            {
                try
                {
                    Directory.CreateDirectory(c);
                    // 实际写一次，确认有权限
                    string probe = Path.Combine(c, ".w");
                    File.WriteAllText(probe, "1");
                    File.Delete(probe);
                    return c;
                }
                catch { }
            }
            return null;
        }

        static string FindEdge()
        {
            string[] paths = {
                @"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                             @"Microsoft\Edge\Application\msedge.exe"),
            };
            foreach (string p in paths)
                if (File.Exists(p)) return p;
            return null;
        }
    }
}
