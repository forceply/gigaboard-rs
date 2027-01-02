# Independent native UIA tree observation of one caller-owned test process.
# Windows PowerShell 5.1 in the actual interactive runner desktop.
param([Parameter(Mandatory=$true)][int] $TargetPid,
      [Parameter(Mandatory=$true)][string] $Output,
      [ValidateSet("observe","move","resize")][string] $Action="observe",
      [int] $A=0, [int] $B=0)
$ErrorActionPreference = "Stop"
$report = @{status="blocked"; platform="windows-uia"; pid=$TargetPid; cells=@(); controls=@()}
try {
    if ($env:GB_TEST_DISPOSABLE_DESKTOP -ne "1") { throw "Disposable desktop authorization missing" }
    if (-not [Environment]::UserInteractive) { throw "No interactive desktop" }
    $target = Get-Process -Id $TargetPid
    if ($target.SessionId -ne (Get-Process -Id $PID).SessionId) { throw "Different process session" }
    $report.status="failed"
    if ($target.MainWindowHandle -eq [IntPtr]::Zero) { throw "No actual target window" }
    Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class NativeObservation {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
    [DllImport("user32.dll",SetLastError=true)] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll",SetLastError=true)] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll",SetLastError=true)] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
}
'@
    # Per-monitor-v2 thread context: Win32 GetWindowRect and UIA physical
    # screen rectangles compared without assuming 100% desktop scaling.
    $prior = [NativeObservation]::SetThreadDpiAwarenessContext([IntPtr](-4))
    if ($prior -eq [IntPtr]::Zero) { throw "Native DPI context unavailable" }
    try {
        $handle = $target.MainWindowHandle
        $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
        if ($root.Current.ProcessId -ne $TargetPid) { throw "UIA process mismatch" }
        $rect = New-Object NativeObservation+RECT
        if (-not [NativeObservation]::GetWindowRect($handle,[ref]$rect)) { throw "Independent window rectangle unavailable" }
        $report.window_id = $handle.ToInt64().ToString()
        $report.window_bounds = @($rect.L,$rect.T,($rect.R-$rect.L),($rect.B-$rect.T))
        $report.dpi = [NativeObservation]::GetDpiForWindow($handle)
        if ($report.dpi -eq 0) { throw "Actual window DPI unavailable" }
        if ($Action -ne "observe") {
            # No activate or z-order change; only the owned HWND is affected.
            # SWP_NOSIZE=1, SWP_NOMOVE=2, SWP_NOZORDER=4, SWP_NOACTIVATE=16.
            if ($Action -eq "move") {
                $ok = [NativeObservation]::SetWindowPos($handle,[IntPtr]::Zero,$A,$B,0,0,21)
            } else {
                if ($A -lt 320 -or $B -lt 320) { throw "Invalid requested fixture size" }
                $ok = [NativeObservation]::SetWindowPos($handle,[IntPtr]::Zero,0,0,$A,$B,22)
            }
            if (-not $ok) { throw "Native window request refused" }
            $report.status = "requested"
        } else {
        # Independently distinguish the global UIA focus from focus flags in
        # the owned subtree. Never read a name from another process.
        $report.root_keyboard_focus = $root.Current.HasKeyboardFocus
        try {
            $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
            if ($null -eq $focused) {
                $report.global_uia_focus = @{available=$true;owned=$false;present=$false}
            } else {
                $owner = $focused.Current.ProcessId
                $report.global_uia_focus = @{available=$true;owned=($owner -eq $TargetPid);present=$true}
                if ($owner -eq $TargetPid) {
                    $report.global_uia_focus.name = $focused.Current.Name
                    $report.global_uia_focus.role = $focused.Current.ControlType.ProgrammaticName
                    $report.global_uia_focus.focused = $focused.Current.HasKeyboardFocus
                }
            }
        } catch {
            $report.global_uia_focus = @{available=$false;owned=$false;present=$false}
        }
        $walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
        $queue = New-Object 'System.Collections.Generic.Queue[System.Windows.Automation.AutomationElement]'
        $queue.Enqueue($root)
        $count = 0
        while ($queue.Count -gt 0) {
            if (++$count -gt 500) { throw "Native tree exceeds bounded node count" }
            $node = $queue.Dequeue()
            $v = $node.Current
            if ($v.ProcessId -ne $TargetPid) { throw "Unexpected cross-process subtree" }
            if ($v.Name -match '^[A-H][1-8] (empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$') {
                $r = $v.BoundingRectangle
                $report.cells += @{name=$v.Name; role=$v.ControlType.ProgrammaticName;
                    bounds=@($r.X,$r.Y,$r.Width,$r.Height); focused=$v.HasKeyboardFocus;
                    focusable=$v.IsKeyboardFocusable; enabled=$v.IsEnabled; offscreen=$v.IsOffscreen}
            }
            if ($v.Name -in @("Reset","Undo","Redo","Flip board","Queen","Rook","Bishop","Knight","Cancel","Choose promotion","200% text","100% text","High contrast","Standard contrast")) {
                $r = $v.BoundingRectangle
                $report.controls += @{name=$v.Name; role=$v.ControlType.ProgrammaticName;
                    bounds=@($r.X,$r.Y,$r.Width,$r.Height); focused=$v.HasKeyboardFocus;
                    focusable=$v.IsKeyboardFocusable; enabled=$v.IsEnabled; offscreen=$v.IsOffscreen}
            }
            $child = $walker.GetFirstChild($node)
            while ($null -ne $child) {
                if ($queue.Count -ge 500) { throw "Native tree exceeds bounded queue" }
                $queue.Enqueue($child)
                $child = $walker.GetNextSibling($child)
            }
        }
        $report.status="observed"
        $report.node_count=$count
        }
    } finally {
        [void][NativeObservation]::SetThreadDpiAwarenessContext($prior)
    }
} catch {
    $report.error = $_.Exception.Message
}
$json = $report | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText($Output, $json, (New-Object Text.UTF8Encoding($false)))
if ($report.status -notin @("observed","requested")) { exit 2 }