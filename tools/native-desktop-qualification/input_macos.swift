// Native event dispatch only in an authorized disposable hosted session.
import AppKit
import ApplicationServices
import CoreGraphics
import Foundation

enum Failure: Error { case refused(String) }
let args = CommandLine.arguments
guard args.count == 9, let owner = Int32(args[1]), let windowId = Int(args[2]),
      let x = Double(args[5]), let y = Double(args[6]), let tx = Double(args[7]), let ty = Double(args[8]),
      [x,y,tx,ty].allSatisfy({ $0.isFinite }) else { fatalError("fixture input arguments") }
let action=args[3], key=args[4]
guard ProcessInfo.processInfo.environment["GB_TEST_DISPOSABLE_DESKTOP"] == "1",
      ProcessInfo.processInfo.environment["GITHUB_ACTIONS"] == "true",
      AXIsProcessTrusted(), CGPreflightPostEventAccess() else {
    FileHandle.standardError.write(Data("Disposable hosted AX and native input permission required; no prompt requested".utf8))
    exit(3)
}
guard let target=NSRunningApplication(processIdentifier: owner) else { fatalError("Owned target missing") }
func ownWindow() throws -> CGRect {
    guard let rows=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID) as? [[String:Any]],
          let row=rows.first(where:{($0[kCGWindowOwnerPID as String] as? Int)==Int(owner) && ($0[kCGWindowNumber as String] as? Int)==windowId && ($0[kCGWindowLayer as String] as? Int)==0}),
          let raw=row[kCGWindowBounds as String] as? [String:NSNumber],
          let x=raw["X"],let y=raw["Y"],let w=raw["Width"],let h=raw["Height"] else { throw Failure.refused("Owned native window missing") }
    return CGRect(x:x.doubleValue,y:y.doubleValue,width:w.doubleValue,height:h.doubleValue)
}
func foreground() throws {
    _=try ownWindow()
    guard NSWorkspace.shared.frontmostApplication?.processIdentifier == owner else { throw Failure.refused("Owned application is not foreground") }
    let app=AXUIElementCreateApplication(owner)
    var focused: CFTypeRef?
    guard AXUIElementCopyAttributeValue(app,kAXFocusedWindowAttribute as CFString,&focused) == .success,
          let focused, CFGetTypeID(focused)==AXUIElementGetTypeID() else { throw Failure.refused("No owned focused AX window") }
    var pid: pid_t=0
    guard AXUIElementGetPid(focused as! AXUIElement,&pid) == .success,pid==owner else { throw Failure.refused("Focused window is not owned") }
    // Require exactly one onscreen layer-zero window for this application.
    guard let rows=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
          rows.filter({($0[kCGWindowOwnerPID as String] as? Int)==Int(owner) && ($0[kCGWindowLayer as String] as? Int)==0}).count==1 else { throw Failure.refused("Ambiguous target window") }
}
func point(_ p: CGPoint) throws {
    try foreground()
    guard try ownWindow().contains(p) else {throw Failure.refused("Pointer outside owned window")}
    let system=AXUIElementCreateSystemWide()
    var hit:AXUIElement?
    guard AXUIElementCopyElementAtPosition(system,Float(p.x),Float(p.y),&hit) == .success,let hit else {throw Failure.refused("Native hit test unavailable")}
    var pid:pid_t=0
    guard AXUIElementGetPid(hit,&pid) == .success,pid==owner else {throw Failure.refused("Pointer hit is not owned")}
}
func postKey(_ code:CGKeyCode,_ down:Bool,_ shift:Bool) throws {
    guard let event=CGEvent(keyboardEventSource:nil,virtualKey:code,keyDown:down) else {throw Failure.refused("Native key unavailable")}
    if shift {event.flags = .maskShift}
    event.post(tap:.cghidEventTap)
}
func mouse(_ type:CGEventType,_ p:CGPoint) throws {
    guard let event=CGEvent(mouseEventSource:nil,mouseType:type,mouseCursorPosition:p,mouseButton:.left) else {throw Failure.refused("Native pointer unavailable")}
    event.post(tap:.cghidEventTap)
}
do {
    switch action {
    case "activate":
        _=try ownWindow()
        _=target.activate(options:[.activateIgnoringOtherApps])
        for _ in 0..<20 {if NSWorkspace.shared.frontmostApplication?.processIdentifier == owner {break};Thread.sleep(forTimeInterval:0.05)}
        try foreground()
    case "key":
        let keys:[String:CGKeyCode]=["Tab":48,"ShiftTab":48,"Up":126,"Down":125,"Left":123,"Right":124,"Enter":36,"Space":49,"Escape":53,"Q":12]
        guard let code=keys[key] else {throw Failure.refused("Unapproved fixture key")}
        try foreground()
        try postKey(code,true,key=="ShiftTab")
        do {try foreground();try postKey(code,false,key=="ShiftTab")}
        catch {try? postKey(code,false,key=="ShiftTab");throw error}
    case "click","drag":
        let start=CGPoint(x:x,y:y), end=CGPoint(x:tx,y:ty)
        var last=start
        try point(start);try mouse(.mouseMoved,start);Thread.sleep(forTimeInterval:0.07);try point(start)
        try mouse(.leftMouseDown,start)
        do {
            Thread.sleep(forTimeInterval:0.15)
            if action=="drag" {
                for i in 1...8 {
                    let p=CGPoint(x:x+(tx-x)*Double(i)/8,y:y+(ty-y)*Double(i)/8)
                    try point(p);try mouse(.leftMouseDragged,p);last=p;Thread.sleep(forTimeInterval:0.07)
                }
                Thread.sleep(forTimeInterval:0.15)
            }
            let finish=action=="drag" ? end:start
            try point(finish);try mouse(.leftMouseUp,finish)
        } catch {try? mouse(.leftMouseUp,last);throw error}
    default: throw Failure.refused("Unknown native input action")
    }
} catch {
    FileHandle.standardError.write(Data(String(describing:error).utf8))
    exit(2)
}
