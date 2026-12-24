#!/usr/bin/env python3
"""Persistent on-screen watcher frame.

A small borderless floating window that frames the region being captured.
The interior is filled with an almost invisible tint (6/255) so the whole
rectangle accepts the mouse: press anywhere inside it and drag to move the
frame. The 8 handles resize it.

    drag inside the rectangle     move the frame (across any monitors)
    drag a handle                 resize it
    Esc                           stop the program

The frame is vivid while the mouse cursor is on it and moving/dragging, fades
to a faint 0.25 opacity 3 seconds after the cursor stops moving on it (or
leaves), and disappears completely (opacity 0) 6 seconds after the last
movement on it — the capture keeps reading the same region; moving the cursor
over that area again brings the frame back. While hidden (opacity 0) the
interior is fully transparent again, so clicks pass through until the cursor
wakes the frame. Dragging or resizing keeps the frame vivid.

Coordinates returned by `WatcherFrame.current()` are global screen pixels
(top-left origin, same convention as mss), so moving the frame to another
display simply moves the captured region there.
"""

from __future__ import annotations

import threading
import time

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSCursor,
    NSMakePoint,
    NSMakeRect,
    NSObject,
    NSEvent,
    NSEventTypeApplicationDefined,
    NSScreen,
    NSScreenSaverWindowLevel,
    NSTimer,
    NSView,
    NSWindow,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowStyleMaskBorderless,
)

BORDER = 3  # window edge -> captured region inset (px)
HANDLE = 9
MIN_SIZE = 24
DEFAULT_W = 900
DEFAULT_H = 160
ALPHA_BRIGHT = 0.95  # hover / just-moved: clearly visible
ALPHA_DIM = 0.25  # idle: barely-there outline over the video
ALPHA_HIDDEN = 0.0  # 6 s after the last movement on the frame: fully invisible
FADE_AFTER = 3.0  # seconds after the cursor stops moving on the frame -> 0.25
HIDE_AFTER = 6.0  # seconds after the last movement on the frame -> 0.0 (capture keeps running)
HOVER_PAD = 8.0  # extra px around the frame that still counts as hovering
BORDER_W = 2.0  # border line width
# Almost invisible interior tint: fully transparent pixels let the mouse pass through to
# the video, but the frame is moved by dragging INSIDE the rectangle, so the whole interior
# has to accept the mouse. 6/255 (~2.3%) is invisible over video and does not affect OCR.
FILL_ALPHA = 6.0 / 255.0


class _FrameWindow(NSWindow):
    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


class _KeepOnTop(NSObject):
    """Timer target: re-asserts the frame above fullscreen Spaces.

    macOS can leave an auxiliary overlay behind after a fullscreen app exits
    and re-enters its Space; re-ordering the window to the front every second
    brings the frame back on top.
    """

    def initWithWindow_(self, window):
        self = objc.super(_KeepOnTop, self).init()
        if self is None:
            return None
        self._window = window
        return self

    def tick_(self, timer):
        window = self._window
        if window is None:
            return
        try:
            window.setLevel_(NSScreenSaverWindowLevel)
            window.orderFrontRegardless()
        except Exception:
            pass


class _HoverFade(NSObject):
    """Timer target: brightens the frame when the cursor is on it and fades it after 3 s.

    Polls the global mouse position (works even when another app is active,
    where mouse-moved events would not be delivered to this window).
    """

    def initWithWindow_view_(self, window, view):
        self = objc.super(_HoverFade, self).init()
        if self is None:
            return None
        self._window = window
        self._view = view
        return self

    def tick_(self, timer):
        window, view = self._window, self._view
        if window is None or view is None:
            return
        try:
            loc = NSEvent.mouseLocation()
            mx, my = float(loc.x), float(loc.y)
            f = window.frame()
            x0, y0 = float(f.origin.x), float(f.origin.y)
            x1, y1 = x0 + float(f.size.width), y0 + float(f.size.height)
            inside = (x0 - HOVER_PAD) <= mx <= (x1 + HOVER_PAD) and (y0 - HOVER_PAD) <= my <= (y1 + HOVER_PAD)
            moved = view.last_pos is None or abs(mx - view.last_pos[0]) > 0.5 or abs(my - view.last_pos[1]) > 0.5
            now = time.monotonic()
            view.note_hover(inside, moved, now)
            view.last_pos = (mx, my) if inside else None
        except Exception:
            pass


def _on_some_screen(x, y, w, h):
    """True when the Cocoa-space rect (x, y, w, h) overlaps any display by a usable margin."""
    margin = 48
    try:
        for screen in NSScreen.screens():
            f = screen.frame()
            sx, sy, sw, sh = float(f.origin.x), float(f.origin.y), float(f.size.width), float(f.size.height)
            ix = min(x + w, sx + sw) - max(x, sx)
            iy = min(y + h, sy + sh) - max(y, sy)
            if ix >= margin and iy >= margin:
                return True
        return False
    except Exception:
        return True


class WatchFrameView(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(WatchFrameView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.mode = None  # ("move", None) | ("resize", handle)
        self.grab = (0.0, 0.0)  # last mouse position in screen coords
        self.on_change = None  # callback() after move / resize / key
        self.on_escape = None
        self.alpha = ALPHA_DIM  # drawn opacity: dim until the cursor comes to the frame
        self.last_active = 0.0  # monotonic time of the last hover movement / drag
        self.last_pos = None  # previous mouse position (Cocoa screen coords) while hovering
        self._dirty = False  # window moved/resized during this press
        return self

    def note_hover(self, inside, moved, now):
        """Vivid while moving/dragging on the frame; 0.25 after 3 s still or on leave; 0 after 6 s."""
        if inside and (moved or self.mode is not None):
            self.last_active = now
        still = now - self.last_active
        if self.mode is not None:
            want = ALPHA_BRIGHT  # dragging / resizing never hides
        elif still > HIDE_AFTER:
            want = ALPHA_HIDDEN  # gone from view; capture keeps working on the same region
        elif not inside:
            want = ALPHA_DIM  # cursor left: faint outline so the frame can be found again
        elif still <= FADE_AFTER:
            want = ALPHA_BRIGHT
        else:
            want = ALPHA_DIM
        if want != self.alpha:
            self.alpha = want
            self.setNeedsDisplay_(True)

    def isFlipped(self):
        return True

    def acceptsFirstResponder(self):
        return True

    def acceptsFirstMouse_(self, event):
        return True  # allow dragging the frame while another app (e.g. Telegram) is active

    # ---- geometry ---------------------------------------------------------
    def region_rect(self):
        """Captured region inside the view, in view coords (top-left origin)."""
        size = self.bounds().size
        return [BORDER, BORDER, float(size.width) - BORDER, float(size.height) - BORDER]

    def handle_points(self):
        x0, y0, x1, y1 = self.region_rect()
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

    # ---- mouse / keys -----------------------------------------------------
    def mouseDown_(self, event):
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        px, py = float(point.x), float(point.y)
        name = self.hit_handle(px, py)
        screen = self.window().convertPointToScreen_(event.locationInWindow())
        self.grab = (float(screen.x), float(screen.y))
        self._dirty = False
        if name:
            self.mode = ("resize", name)
        else:
            # press anywhere inside the rectangle (or on its border) and drag to move the frame
            self.mode = ("move", None)
            try:
                NSCursor.closedHandCursor().set()
            except Exception:
                pass
        self.setNeedsDisplay_(True)

    def mouseDragged_(self, event):
        if self.mode is None:
            return
        screen = self.window().convertPointToScreen_(event.locationInWindow())
        sx, sy = float(screen.x), float(screen.y)
        dx, dy = sx - self.grab[0], sy - self.grab[1]
        self.grab = (sx, sy)

        window = self.window()
        frame = window.frame()
        x0, y0 = float(frame.origin.x), float(frame.origin.y)
        x1, y1 = x0 + float(frame.size.width), y0 + float(frame.size.height)

        if self.mode[0] == "move":
            # keep at least a sliver of the frame on some display so it cannot get lost off-screen
            if _on_some_screen(x0 + dx, y0 + dy, x1 - x0, y1 - y0):
                window.setFrame_display_(NSMakeRect(x0 + dx, y0 + dy, x1 - x0, y1 - y0), True)
                self._dirty = True
        else:
            name = self.mode[1]
            # Cocoa y grows upward: top edge is y1, bottom edge is y0
            if "n" in name:
                y1 += dy
            if "s" in name:
                y0 += dy
            if "w" in name:
                x0 += dx
            if "e" in name:
                x1 += dx
            if x1 - x0 < MIN_SIZE + 2 * BORDER:
                if "w" in name:
                    x0 = x1 - (MIN_SIZE + 2 * BORDER)
                else:
                    x1 = x0 + (MIN_SIZE + 2 * BORDER)
            if y1 - y0 < MIN_SIZE + 2 * BORDER:
                if "n" in name:
                    y0 = y1 - (MIN_SIZE + 2 * BORDER)
                else:
                    y1 = y0 + (MIN_SIZE + 2 * BORDER)
            window.setFrame_display_(NSMakeRect(x0, y0, x1 - x0, y1 - y0), True)
            self._dirty = True
        self.setNeedsDisplay_(True)

    def mouseUp_(self, event):
        dirty = self._dirty
        mode = self.mode
        self.mode = None
        self._dirty = False
        if mode is not None and mode[0] == "move":
            try:
                NSCursor.arrowCursor().set()
            except Exception:
                pass
        self.setNeedsDisplay_(True)
        if dirty and self.on_change is not None:
            self.on_change()

    def keyDown_(self, event):
        if event.keyCode() == 53 and self.on_escape is not None:  # Esc
            self.on_escape()

    # ---- drawing ----------------------------------------------------------
    def drawRect_(self, rect):
        x0, y0, x1, y1 = self.region_rect()
        # Almost invisible fill over the interior so it accepts the mouse: press inside
        # the rectangle and drag to move the frame. While the frame is hidden (alpha 0)
        # the fill is skipped, so clicks pass through until the cursor wakes the frame.
        if self.alpha > 0.0:
            NSColor.colorWithCalibratedWhite_alpha_(0.0, FILL_ALPHA).set()
            NSBezierPath.fillRect_(NSMakeRect(x0, y0, x1 - x0, y1 - y0))

        NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 1.0, 0.55, float(self.alpha)).set()
        border = NSBezierPath.bezierPathWithRect_(NSMakeRect(x0, y0, x1 - x0, y1 - y0))
        border.setLineWidth_(BORDER_W)
        border.stroke()

        NSColor.colorWithCalibratedWhite_alpha_(1.0, float(self.alpha)).set()
        size = float(HANDLE)
        for cx, cy in self.handle_points().values():
            NSBezierPath.fillRect_(NSMakeRect(cx - size / 2.0, cy - size / 2.0, size, size))


class WatcherFrame:
    """Owns the floating frame window; run() blocks on the AppKit event loop."""

    def __init__(self, monitor: dict, main_height: float, initial: tuple[int, int, int, int] | None = None, on_change=None):
        self.monitor = monitor
        self.main_height = main_height
        self._lock = threading.Lock()
        self._app = None
        self._window = None
        self._view = None
        self._keeper = None
        self._timer = None
        self._hover = None
        self._hover_timer = None
        self._on_change_cb = on_change

        left, top, width, height = monitor["left"], monitor["top"], monitor["width"], monitor["height"]
        if initial is None:
            w, h = min(DEFAULT_W, width - 40), min(DEFAULT_H, height - 40)
            x = left + (width - w) // 2
            y = top + int(height * 0.72)
            initial = (x, y, w, h)
        self._region = tuple(int(v) for v in initial)
        self._monitor_rect = (left, top, width, height)

    # ---- thread-safe region access ----------------------------------------
    def current(self) -> tuple[int, int, int, int]:
        with self._lock:
            return self._region

    def _refresh_from_window(self):
        frame = self._window.frame()
        fw, fh = float(frame.size.width), float(frame.size.height)
        x = float(frame.origin.x) + BORDER
        # Cocoa bottom-left origin -> top-left origin global coords
        top = self.main_height - (float(frame.origin.y) + fh - BORDER)
        region = (int(round(x)), int(round(top)), int(round(fw - 2 * BORDER)), int(round(fh - 2 * BORDER)))
        with self._lock:
            self._region = region

    # ---- lifecycle ---------------------------------------------------------
    def run(self) -> None:
        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        self._app = app

        x, y, w, h = self._region
        cocoa_y = self.main_height - (y + h)
        win_x, win_y = x - BORDER, cocoa_y - BORDER
        win_w, win_h = w + 2 * BORDER, h + 2 * BORDER

        window = _FrameWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(win_x, win_y, win_w, win_h),
            NSWindowStyleMaskBorderless,
            NSBackingStoreBuffered,
            False,
        )
        # Show above every app window (even fullscreen players / Telegram media
        # viewer) and on every Space: high window level + all-spaces collection.
        window.setLevel_(NSScreenSaverWindowLevel)
        window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        window.setHidesOnDeactivate_(False)
        window.setCanHide_(False)
        window.setOpaque_(False)
        window.setBackgroundColor_(NSColor.clearColor())
        window.setHasShadow_(False)
        window.setReleasedWhenClosed_(False)

        view = WatchFrameView.alloc().initWithFrame_(NSMakeRect(0, 0, win_w, win_h))
        view.on_change = self._on_changed
        view.on_escape = self.stop
        window.setContentView_(view)
        window.makeKeyAndOrderFront_(None)
        window.orderFrontRegardless()
        app.activateIgnoringOtherApps_(True)

        self._window = window
        self._view = view
        # keep the frame on top across Space / fullscreen transitions
        keeper = _KeepOnTop.alloc().initWithWindow_(window)
        self._keeper = keeper
        self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.8, keeper, "tick:", None, True
        )
        # hover brighten / 3 s idle fade
        hover = _HoverFade.alloc().initWithWindow_view_(window, view)
        self._hover = hover
        self._hover_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.1, hover, "tick:", None, True
        )
        app.run()
        for timer in (self._timer, self._hover_timer):
            if timer is not None:
                try:
                    timer.invalidate()
                except Exception:
                    pass
        self._timer = None
        self._hover_timer = None
        window.orderOut_(None)

    def _on_changed(self):
        self._refresh_from_window()
        with self._lock:
            region = self._region
        print(f"frame moved/resized -> region x={region[0]} y={region[1]} w={region[2]} h={region[3]}", flush=True)
        if self._on_change_cb is not None:
            try:
                self._on_change_cb(region)
            except Exception:
                pass

    def stop(self) -> None:
        if self._timer is not None:
            try:
                self._timer.invalidate()
            except Exception:
                pass
            self._timer = None
        if self._hover_timer is not None:
            try:
                self._hover_timer.invalidate()
            except Exception:
                pass
            self._hover_timer = None
        app = self._app
        if app is not None:
            app.stop_(None)
            # NSApplication.stop: only takes effect when the run loop handles its next event.
            # Both timers are invalidated above, so if the mouse is not moving over the frame
            # there is no event at all: app.run() would stay blocked forever (the process then
            # ignored SIGTERM and had to be SIGKILLed ~4 s later by the control panel, freezing
            # STOP / engine switches). Post an application-defined event to wake the run loop.
            try:
                wake = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                    NSEventTypeApplicationDefined, NSMakePoint(0.0, 0.0), 0, 0.0, 0, None, 0, 0, 0
                )
                app.postEvent_atStart_(wake, True)
            except Exception:
                pass
