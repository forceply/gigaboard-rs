# Disposable hosted fixture input only. Independent native observer confirms results.
param([Parameter(Mandatory=$true)][int]$TargetPid,
      [Parameter(Mandatory=$true)][long]$WindowId,
      [ValidateSet("activate","key","click","drag")][string]$Action,
      [ValidateSet("Tab","ShiftTab","Up","Down","Left","Right","Enter","Space","Escape","Q","")][string]$Key="",
      [int]$X=0,[int]$Y=0,[int]$ToX=0,[int]$ToY=0)
$ErrorActionPreference="Stop"
if ($env:GB_TEST_DISPOSABLE_DESKTOP -ne "1" -or $env:GITHUB_ACTIONS -ne "true" -or -not [Environment]::UserInteractive) {
    throw "Disposable interactive hosted desktop required"
}
$target=Get-Process -Id $TargetPid
if ($target.SessionId -ne (Get-Process -Id $PID).SessionId -or $target.MainWindowHandle.ToInt64() -ne $WindowId) { throw "Owned target identity mismatch" }
Add-Type @'
using System;
using System.Runtime.InteropServices;
using System.Threading;

public static class FixtureInput {
    [StructLayout(LayoutKind.Sequential)] struct POINT { public int x,y; public POINT(int a,int b){x=a;y=b;} }
    [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx,dy; public uint mouseData,dwFlags,time; public UIntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort wVk,wScan; public uint dwFlags,time; public UIntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Explicit)] struct Union { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public Union u; }
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h,uint flags);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(POINT p);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count, INPUT[] input, int size);
    [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);

    static void Owner(IntPtr h,uint pid) {
        uint actual; if(h==IntPtr.Zero || GetWindowThreadProcessId(h,out actual)==0 || actual!=pid) throw new Exception("Target window ownership mismatch");
    }
    static void Foreground(IntPtr h,uint pid) {
        Owner(h,pid); if(GetForegroundWindow()!=h) throw new Exception("Owned target is not foreground");
    }
    static void Point(IntPtr h,uint pid,int x,int y) {
        Foreground(h,pid); IntPtr hit=WindowFromPoint(new POINT(x,y)); Owner(hit,pid);
        if(GetAncestor(hit,2)!=h) throw new Exception("Pointer location not in owned root window");
    }
    static void Send(INPUT i) {
        if(SendInput(1,new INPUT[]{i},Marshal.SizeOf(typeof(INPUT)))!=1) throw new Exception("Native input not delivered");
    }
    static INPUT KeyInput(ushort key,uint flags) {
        INPUT i=new INPUT(); i.type=1; i.u.ki.wVk=key; i.u.ki.dwFlags=flags; return i;
    }
    static INPUT MouseInput(uint flags) {
        INPUT i=new INPUT(); i.type=0; i.u.mi.dwFlags=flags; return i;
    }
    public static void Activate(IntPtr h,uint pid) {
        Owner(h,pid); SetForegroundWindow(h);
        for(int i=0;i<20;i++){if(GetForegroundWindow()==h)return; Thread.Sleep(50);}
        Foreground(h,pid);
    }
    public static void Key(IntPtr h,uint pid,ushort vk,bool shift) {
        Foreground(h,pid); bool shiftDown=false; bool down=false; uint extended=(vk>=37 && vk<=40)?1u:0u;
        try {
            if(shift){Send(KeyInput(16,0));shiftDown=true;}
            Foreground(h,pid); Send(KeyInput(vk,extended));down=true;
            Foreground(h,pid); Send(KeyInput(vk,extended|2));down=false;
        } finally {
            // Release only modifiers/buttons pressed by this invocation even on focus loss.
            if(down)Send(KeyInput(vk,extended|2)); if(shiftDown)Send(KeyInput(16,2));
        }
    }
    static void Place(IntPtr h,uint pid,int x,int y) {
        Point(h,pid,x,y); if(!SetCursorPos(x,y))throw new Exception("Pointer motion failed");
        Thread.Sleep(70); Point(h,pid,x,y);
    }
    public static void Pointer(IntPtr h,uint pid,int x,int y,int tx,int ty,bool drag) {
        Place(h,pid,x,y); bool down=false;
        try {
            Send(MouseInput(2));down=true; Thread.Sleep(150);
            if(drag) {
                for(int i=1;i<=8;i++){Place(h,pid,x+(tx-x)*i/8,y+(ty-y)*i/8);}
                Thread.Sleep(150);
            }
            Point(h,pid,drag?tx:x,drag?ty:y);
            Send(MouseInput(4));down=false;
        } finally { if(down)Send(MouseInput(4)); }
    }
}
'@
$prior=[FixtureInput]::SetThreadDpiAwarenessContext([IntPtr](-4))
if ($prior -eq [IntPtr]::Zero) {throw "Actual DPI context unavailable"}
try {
    $h=[IntPtr]$WindowId
    switch($Action) {
        "activate" { [FixtureInput]::Activate($h,[uint32]$TargetPid) }
        "key" {
            $keys=@{Tab=9;ShiftTab=9;Up=38;Down=40;Left=37;Right=39;Enter=13;Space=32;Escape=27;Q=81}
            if (-not $keys.ContainsKey($Key)) {throw "Unapproved fixture key"}
            [FixtureInput]::Key($h,[uint32]$TargetPid,[uint16]$keys[$Key],($Key -eq "ShiftTab"))
        }
        "click" { [FixtureInput]::Pointer($h,[uint32]$TargetPid,$X,$Y,$X,$Y,$false) }
        "drag" { [FixtureInput]::Pointer($h,[uint32]$TargetPid,$X,$Y,$ToX,$ToY,$true) }
    }
} finally { [void][FixtureInput]::SetThreadDpiAwarenessContext($prior) }
