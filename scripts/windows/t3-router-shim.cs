// t3-router.exe: run the python zipapp of the same name that sits beside it.
// setup.sh compiles this with a second file that sets Python to the interpreter's full path,
// so Windows never searches the current folder for "python".
using System; using System.Diagnostics; using System.IO; using System.Reflection; using System.Runtime.InteropServices;
partial class Shim {
  [StructLayout(LayoutKind.Sequential)] struct Limits {  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    public long UserTime1, UserTime2; public uint Flags; public UIntPtr MinWorkingSet, MaxWorkingSet; public uint Processes;
    public UIntPtr Affinity; public uint Priority, Scheduling; public ulong Io1, Io2, Io3, Io4, Io5, Io6;
    public UIntPtr ProcessMemory, JobMemory, PeakProcessMemory, PeakJobMemory;
  }
  [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObjectW(IntPtr attributes, string name);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr job, int kind, ref Limits info, int size);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

  static int Main() {
    if (!File.Exists(Python)) {
      Console.Error.WriteLine("t3-router: Python is no longer at " + Python + ". Run setup.sh again.");
      return 127;
    }
    string self = Assembly.GetExecutingAssembly().Location;
    string stem = Path.GetFileNameWithoutExtension(self);
    bool isAcp = stem.Equals("t3-router-acp", StringComparison.OrdinalIgnoreCase);
    string app = Path.Combine(Path.GetDirectoryName(self), isAcp ? "t3-router" : stem);
    string line = Environment.CommandLine;  // keep the caller's quoting exactly
    int end = line.StartsWith("\"") ? line.IndexOf('"', 1) + 1 : line.IndexOf(' ');
    string rest = (end <= 0 || end >= line.Length) ? "" : line.Substring(end);
    if (isAcp) rest = " --router-acp" + rest;
    var llama = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs\\llama.cpp");
    Environment.SetEnvironmentVariable("PATH", Environment.GetEnvironmentVariable("PATH") + ";" + llama);  // for hosts started before the PATH change
    // Python ends with this launcher, even when the launcher is killed. Processes Python starts
    // (the agent, the engine helper) break away from the job and keep their own lifetimes.
    IntPtr job = CreateJobObjectW(IntPtr.Zero, null);
    var limits = new Limits { Flags = 0x2000 | 0x1000 };  // KILL_ON_JOB_CLOSE | SILENT_BREAKAWAY_OK
    bool bound = job != IntPtr.Zero && SetInformationJobObject(job, 9, ref limits, Marshal.SizeOf(typeof(Limits)));
    var info = new ProcessStartInfo(Python, "\"" + app + "\"" + rest) { UseShellExecute = false };
    var child = Process.Start(info);
    if (bound) AssignProcessToJobObject(job, child.Handle);
    child.WaitForExit(); return child.ExitCode;
  }
}
