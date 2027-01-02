// Independent AX observer of a caller-owned disposable test process.
// No prompt, permission changes, private APIs or screen recording.
import ApplicationServices
import CoreGraphics
import Foundation

guard [3,6].contains(CommandLine.arguments.count), let pid = Int32(CommandLine.arguments[1]) else {
    fatalError("usage: probe_macos TARGET_PID OUTPUT")
}
let output = URL(fileURLWithPath: CommandLine.arguments[2])
let action = CommandLine.arguments.count == 3 ? "observe" : CommandLine.arguments[3]
var report: [String: Any] = ["status": "blocked", "platform": "macos-ax", "pid": Int(pid), "cells": []]
enum Failure: Error { case unavailable(String) }
func attribute(_ e: AXUIElement, _ name: String) -> CFTypeRef? {
    var value: CFTypeRef?
    return AXUIElementCopyAttributeValue(e, name as CFString, &value) == .success ? value : nil
}
func rectangle(_ e: AXUIElement) -> [Double]? {
    guard let p = attribute(e, kAXPositionAttribute), let s = attribute(e, kAXSizeAttribute),
          CFGetTypeID(p) == AXValueGetTypeID(), CFGetTypeID(s) == AXValueGetTypeID() else { return nil }
    var point = CGPoint.zero
    var size = CGSize.zero
    guard AXValueGetValue(p as! AXValue, .cgPoint, &point), AXValueGetValue(s as! AXValue, .cgSize, &size) else { return nil }
    return [Double(point.x), Double(point.y), Double(size.width), Double(size.height)]
}
do {
    guard ProcessInfo.processInfo.environment["GB_TEST_DISPOSABLE_DESKTOP"] == "1" else {
        throw Failure.unavailable("Disposable desktop authorization missing")
    }
    guard AXIsProcessTrusted() else { throw Failure.unavailable("AX client not trusted; permission not modified") }
    guard let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] else {
        throw Failure.unavailable("No GUI security session")
    }
    report["status"] = "failed"
    let owned = windows.filter { ($0[kCGWindowOwnerPID as String] as? Int) == Int(pid) && ($0[kCGWindowLayer as String] as? Int) == 0 }
    guard owned.count == 1, let id = owned[0][kCGWindowNumber as String] as? Int,
          let raw = owned[0][kCGWindowBounds as String] as? [String: NSNumber],
          let x = raw["X"], let y = raw["Y"], let w = raw["Width"], let h = raw["Height"] else {
        throw Failure.unavailable("Expected one independently identified owned onscreen window")
    }
    report["window_id"] = String(id)
    report["window_bounds"] = [x.doubleValue,y.doubleValue,w.doubleValue,h.doubleValue]
    let app = AXUIElementCreateApplication(pid)
    guard let axWindows = attribute(app, kAXWindowsAttribute) as? [AXUIElement], axWindows.count == 1 else {
        throw Failure.unavailable("Expected one independent AX window")
    }
    let window = axWindows[0]
    if action != "observe" {
        guard CommandLine.arguments.count == 6, let a = Double(CommandLine.arguments[4]),
              let b = Double(CommandLine.arguments[5]), a.isFinite, b.isFinite else {
            throw Failure.unavailable("Invalid native geometry request")
        }
        let value: AXValue?
        let key: String
        if action == "move" {
            var point = CGPoint(x: a, y: b)
            value = AXValueCreate(.cgPoint, &point)
            key = kAXPositionAttribute
        } else if action == "resize" && a >= 320 && b >= 320 {
            var size = CGSize(width: a, height: b)
            value = AXValueCreate(.cgSize, &size)
            key = kAXSizeAttribute
        } else { throw Failure.unavailable("Unknown or invalid geometry action") }
        var settable = DarwinBoolean(false)
        guard AXUIElementIsAttributeSettable(window,key as CFString,&settable) == .success,
              settable.boolValue, let value, AXUIElementSetAttributeValue(window,key as CFString,value) == .success else {
            throw Failure.unavailable("Native AX window request refused")
        }
        report["status"] = "requested"
    } else {
    var queue = [window]
    var visited = 0
    var cells = [[String: Any]]()
    var controls = [[String: Any]]()
    let focusedElement = attribute(app,kAXFocusedUIElementAttribute)
    let controlNames = Set(["Undo","Redo","Flip board","Queen","Rook","Bishop","Knight","Cancel","Choose promotion","200% text","100% text","High contrast","Standard contrast"])
    let pattern = #"^[A-H][1-8] (empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$"#
    while !queue.isEmpty {
        guard visited < 500, queue.count <= 500 else { throw Failure.unavailable("Native AX tree exceeds bound") }
        visited += 1
        let element = queue.removeFirst()
        var owner: pid_t = 0
        guard AXUIElementGetPid(element, &owner) == .success, owner == pid else {
            throw Failure.unavailable("Unexpected AX process")
        }
        let labels = [kAXTitleAttribute,kAXDescriptionAttribute,kAXValueAttribute].compactMap { attribute(element,$0) as? String }
        let matches = Set(labels.filter { $0.range(of: pattern, options: .regularExpression) != nil })
        if matches.count > 1 { throw Failure.unavailable("Conflicting native cell labels") }
        let focused = (attribute(element,kAXFocusedAttribute) as? Bool ?? false) || (focusedElement.map { CFEqual($0, element) } ?? false)
        if let name = matches.first {
            guard let bounds = rectangle(element) else { throw Failure.unavailable("Native AX cell has no geometry") }
            cells.append(["name":name,"role":attribute(element,kAXRoleAttribute) as? String ?? "",
                          "bounds":bounds,"focused":focused])
        }
        let namedControls = Set(labels.filter { controlNames.contains($0) })
        if namedControls.count > 1 { throw Failure.unavailable("Conflicting native control labels") }
        if let name = namedControls.first, let bounds = rectangle(element) {
            controls.append(["name":name,"role":attribute(element,kAXRoleAttribute) as? String ?? "",
                             "bounds":bounds,"focused":focused,"enabled":attribute(element,kAXEnabledAttribute) as? Bool ?? false])
        }
        if let children = attribute(element,kAXChildrenAttribute) as? [AXUIElement] { queue.append(contentsOf: children) }
    }
    report["status"] = "observed"
    report["cells"] = cells
    report["controls"] = controls
    report["node_count"] = visited
    }
} catch {
    report["error"] = String(describing: error)
}
let bytes = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
try bytes.write(to: output)
exit(["observed","requested"].contains(report["status"] as? String ?? "") ? 0 : 2)
