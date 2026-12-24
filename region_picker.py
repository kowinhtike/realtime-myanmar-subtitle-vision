#!/usr/bin/env python3
"""Interactive region picker overlay (AppKit) that can be shown on any connected display.

Controls:
    drag                 create the rectangle
    drag inside          move it
    drag a handle        resize it (8 handles: corners + edge midpoints)
    Enter / Return       confirm
    Esc                  cancel

Works on secondary monitors too (tkinter can only open fullscreen windows on the
primary display, which is why this uses a borderless NSWindow positioned on the
target NSScreen instead).
"""

from __future__ import annotations

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSFloatingWindowLevel,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSString,
    NSView,
    NSWindow,
    NSWindowStyleMaskBorderless,
)

HANDLE = 9  # handle square size in px
MIN_SIZE = 8
HANDLES = ("nw", "n", "ne", "e", "se", "s", "sw", "w")


class _OverlayWindow(NSWindow):
    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


class RegionOverlayView(NSView):
    def initWithFrame_(self, frame):
        self = objc_super_init(self, frame)
        if self is None:
            return None
        self.sel = None  # [x0, y0, x1, y1] in view coords (top-left origin)
        self.mode = None  # ("create"|"move"|"resize", handle_name)
        self.grab = (0.0, 0.0)
        self.result = None  # (x, y, w, h) local pixels when confirmed
        self.done = False
        return self

    # ---- geometry helpers -------------------------------------------------
    def isFlipped(self):
        return True

    def acceptsFirstResponder(self):
        return True

    def bounds_wh(self):
        size = self.bounds().size
        return float(size.width), float(size.height)

    def norm_rect(self):
        x0, y0, x1, y1 = self.sel
        return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

    def handle_points(self):
        x0, y0, x1, y1 = self.norm_rect()
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        return {
            "nw": (x0, y0), "n": (cx, y0), "ne": (x1, y0), "e": (x1, cy),
            "se": (x1, y1), "s": (cx, y1), "sw": (x0, y1), "w": (x0, cy),
        }

    def hit_handle(self, px, py):
        for name, (cx, cy) in self.handle_points().items():
            if abs(px - cx) <= HANDLE and abs(py - cy) <= HANDLE:
                return name
        return None

    # ---- pointer logic (also unit-testable without a window) --------------
    def begin_at(self, px, py):
        if self.sel is not None:
            name = self.hit_handle(px, py)
            if name:
                self.mode = ("resize", name)
                return
            x0, y0, x1, y1 = self.norm_rect()
            if x0 <= px <= x1 and y0 <= py <= y1:
                self.mode = ("move", None)
                self.grab = (px - x0, py - y0)
                return
        self.mode = ("create", None)
        self.sel = [px, py, px, py]
        self.setNeedsDisplay_(True)

    def drag_to(self, px, py):
        if self.mode is None:
            return
        width, height = self.bounds_wh()
        px = min(max(px, 0.0), width)
        py = min(max(py, 0.0), height)
        kind, name = self.mode
        if kind == "create":
            self.sel[2], self.sel[3] = px, py
        elif kind == "move":
            x0, y0, x1, y1 = self.norm_rect()
            w, h = x1 - x0, y1 - y0
            nx0 = min(max(px - self.grab[0], 0.0), width - w)
            ny0 = min(max(py - self.grab[1], 0.0), height - h)
            self.sel = [nx0, ny0, nx0 + w, ny0 + h]
        elif kind == "resize":
            x0, y0, x1, y1 = self.norm_rect()
            if "n" in name:
                y0 = py
            if "s" in name:
                y1 = py
            if "w" in name:
                x0 = px
            if "e" in name:
                x1 = px
            if x1 - x0 < MIN_SIZE:
                if "w" in name:
                    x0 = x1 - MIN_SIZE
                else:
                    x1 = x0 + MIN_SIZE
            if y1 - y0 < MIN_SIZE:
                if "n" in name:
                    y0 = y1 - MIN_SIZE
                else:
                    y1 = y0 + MIN_SIZE
            self.sel = [x0, y0, x1, y1]
        self.setNeedsDisplay_(True)

    def end_drag(self):
        if self.mode and self.mode[0] == "create" and self.sel is not None:
            x0, y0, x1, y1 = self.norm_rect()
            if x1 - x0 < MIN_SIZE or y1 - y0 < MIN_SIZE:
                self.sel = None
        self.mode = None
        self.setNeedsDisplay_(True)

    def confirm_selection(self):
        if self.sel is None:
            return
        x0, y0, x1, y1 = self.norm_rect()
        if x1 - x0 < MIN_SIZE or y1 - y0 < MIN_SIZE:
            return
        self.result = (int(round(x0)), int(round(y0)), int(round(x1 - x0)), int(round(y1 - y0)))
        self.done = True

    def cancel_selection(self):
        self.result = None
        self.done = True

    # ---- NSView events ----------------------------------------------------
    def mouseDown_(self, event):
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        self.begin_at(float(point.x), float(point.y))

    def mouseDragged_(self, event):
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        self.drag_to(float(point.x), float(point.y))

    def mouseUp_(self, event):
        self.end_drag()

    def keyDown_(self, event):
        code = event.keyCode()
        if code == 53:  # Esc
            self.cancel_selection()
        elif code in (36, 76):  # Return / Enter
            self.confirm_selection()
        else:
            return
        if self.done:
            NSApplication.sharedApplication().stop_(None)

    # ---- drawing ----------------------------------------------------------
    def drawRect_(self, rect):
        width, height = self.bounds_wh()
        NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.45).set()

        if self.sel is None:
            NSBezierPath.fillRect_(NSMakeRect(0, 0, width, height))
        else:
            x0, y0, x1, y1 = self.norm_rect()
            # dim only outside the selection so the chosen area stays readable
            NSBezierPath.fillRect_(NSMakeRect(0, 0, width, y0))
            NSBezierPath.fillRect_(NSMakeRect(0, y1, width, height - y1))
            NSBezierPath.fillRect_(NSMakeRect(0, y0, x0, y1 - y0))
            NSBezierPath.fillRect_(NSMakeRect(x1, y0, width - x1, y1 - y0))

            NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 1.0, 0.55, 1.0).set()
            border = NSBezierPath.bezierPathWithRect_(NSMakeRect(x0, y0, x1 - x0, y1 - y0))
            border.setLineWidth_(2.0)
            border.stroke()

            NSColor.whiteColor().set()
            for cx, cy in self.handle_points().values():
                NSBezierPath.fillRect_(
                    NSMakeRect(cx - HANDLE / 2.0, cy - HANDLE / 2.0, HANDLE, HANDLE)
                )

            attrs = {
                NSFontAttributeName: NSFont.systemFontOfSize_(13),
                NSForegroundColorAttributeName: NSColor.whiteColor(),
            }
            label = NSString.stringWithString_(f"{int(x1 - x0)} x {int(y1 - y0)} px")
            size = label.sizeWithAttributes_(attrs)
            label.drawAtPoint_withAttributes_((x0, max(4.0, y0 - size.height - 4.0)), attrs)

        attrs = {
            NSFontAttributeName: NSFont.systemFontOfSize_(14),
            NSForegroundColorAttributeName: NSColor.whiteColor(),
        }
        hint = NSString.stringWithString_(
            "Drag to select  |  drag inside to move  |  drag handles to resize  |  Enter = confirm, Esc = cancel"
        )
        size = hint.sizeWithAttributes_(attrs)
        hint.drawAtPoint_withAttributes_(((width - size.width) / 2.0, 24.0), attrs)


def objc_super_init(view, frame):
    """Call NSView.initWithFrame_ on a pyobjc subclass instance."""
    import objc

    return objc.super(RegionOverlayView, view).initWithFrame_(frame)


def pick_region(monitor: dict, main_height: float) -> tuple[int, int, int, int] | None:
    """Show the overlay on `monitor` (an mss monitor dict) and return (x, y, w, h) in that display's pixels."""
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    cocoa_y = main_height - (monitor["top"] + monitor["height"])
    width, height = monitor["width"], monitor["height"]
    frame = NSMakeRect(monitor["left"], cocoa_y, width, height)

    window = _OverlayWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        frame, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
    )
    window.setLevel_(NSFloatingWindowLevel + 1)
    window.setOpaque_(False)
    window.setBackgroundColor_(NSColor.clearColor())
    window.setHasShadow_(False)
    window.setReleasedWhenClosed_(False)

    view = RegionOverlayView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))
    window.setContentView_(view)
    window.makeKeyAndOrderFront_(None)
    app.activateIgnoringOtherApps_(True)
    app.run()
    window.orderOut_(None)

    return view.result
