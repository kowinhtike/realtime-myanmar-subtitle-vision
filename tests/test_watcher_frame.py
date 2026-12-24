"""Regression tests for the overlay frame: drag inside to move, handles resize, hover fade.

Uses a fake NSEvent.mouseLocation, a fake NSCursor and synthesized NSEvents dispatched
directly to the view on the main thread, so it never touches the real mouse cursor.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from AppKit import (  # noqa: E402
    NSApplication,
    NSBackingStoreBuffered,
    NSColor,
    NSMakePoint,
    NSMakeRect,
    NSEvent,
    NSEventTypeLeftMouseDown,
    NSEventTypeLeftMouseDragged,
    NSEventTypeLeftMouseUp,
    NSWindowStyleMaskBorderless,
)

import watcher_frame as wf  # noqa: E402

FAKE = {"x": 0.0, "y": 0.0}
CURSOR = {"now": "arrow"}
W, H = 456.0, 146.0  # window for region 450x140 (+ 2*BORDER)
ORIGIN = (100.0, 300.0)


class _Loc:
    def __init__(self, x, y):
        self.x, self.y = x, y


class _FakeNSEvent:
    @staticmethod
    def mouseLocation():
        return _Loc(FAKE["x"], FAKE["y"])


class _FakeCursor:
    def __init__(self, name):
        self.name = name

    def set(self):
        CURSOR["now"] = self.name


class _FakeNSCursor:
    @staticmethod
    def closedHandCursor():
        return _FakeCursor("closedHand")

    @staticmethod
    def arrowCursor():
        return _FakeCursor("arrow")


class _FakeColor:
    def set(self):
        pass


class _FakeColorFactory:
    @staticmethod
    def colorWithCalibratedWhite_alpha_(w, a):
        return _FakeColor()

    @staticmethod
    def colorWithCalibratedRed_green_blue_alpha_(r, g, b, a):
        return _FakeColor()


class _FakePath:
    fills = []

    @staticmethod
    def fillRect_(rect):
        _FakePath.fills.append((float(rect.size.width), float(rect.size.height)))

    @staticmethod
    def bezierPathWithRect_(rect):
        return _FakePath()

    def setLineWidth_(self, width):
        pass

    def stroke(self):
        pass


class FrameDragTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_nsevent = wf.NSEvent
        cls._orig_nscursor = wf.NSCursor
        wf.NSEvent = _FakeNSEvent
        wf.NSCursor = _FakeNSCursor
        cls.app = NSApplication.sharedApplication()
        cls.window = wf._FrameWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(ORIGIN[0], ORIGIN[1], W, H), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
        )
        cls.window.setOpaque_(False)
        cls.window.setBackgroundColor_(NSColor.clearColor())
        cls.window.setReleasedWhenClosed_(False)
        cls.view = wf.WatchFrameView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
        cls.changes = []
        cls.view.on_change = lambda: cls.changes.append(cls.window.frame())
        cls.window.setContentView_(cls.view)
        cls.hover = wf._HoverFade.alloc().initWithWindow_view_(cls.window, cls.view)

    @classmethod
    def tearDownClass(cls):
        cls.window.orderOut_(None)
        wf.NSEvent = cls._orig_nsevent
        wf.NSCursor = cls._orig_nscursor

    def setUp(self):
        self.window.setFrame_display_(NSMakeRect(ORIGIN[0], ORIGIN[1], W, H), False)
        v = self.view
        v.mode = None
        v.alpha = wf.ALPHA_DIM
        v.last_active = 0.0
        v.last_pos = None
        v._dirty = False
        v.grab = (0.0, 0.0)
        self.changes.clear()
        CURSOR["now"] = "arrow"

    # helpers ---------------------------------------------------------------
    def point_cursor_at_view(self, vx, vy):
        f = self.window.frame()
        FAKE["x"] = float(f.origin.x) + vx
        FAKE["y"] = float(f.origin.y) + float(f.size.height) - vy

    def event(self, kind, vx, vy):
        return NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
            kind, NSMakePoint(vx, H - vy), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
        )

    def drag_by(self, v, start_vx, start_vy, dx, dy, steps=10):
        """Press at view (start_vx, start_vy) and drag the cursor by (dx, dy) in steps."""
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, start_vx, start_vy))
        f = self.window.frame()
        sx0 = float(f.origin.x) + start_vx
        sy0 = float(f.origin.y) + H - start_vy
        for i in range(1, steps + 1):
            f = self.window.frame()
            lx = (sx0 + dx * i / steps) - float(f.origin.x)
            ly = (sy0 + dy * i / steps) - float(f.origin.y)
            ev = NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                NSEventTypeLeftMouseDragged, NSMakePoint(lx, ly), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
            )
            v.mouseDragged_(ev)
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, start_vx + dx, start_vy - dy))

    def origin(self):
        f = self.window.frame()
        return (round(float(f.origin.x)), round(float(f.origin.y)))

    def size(self):
        f = self.window.frame()
        return (round(float(f.size.width)), round(float(f.size.height)))

    # hover / fade ----------------------------------------------------------
    def test_hover_tick_brightens_interior(self):
        self.point_cursor_at_view(250, 70)
        self.hover.tick_(None)
        self.assertEqual(self.view.alpha, wf.ALPHA_BRIGHT)

    def test_hover_fade_timeline(self):
        v = self.view
        v.note_hover(True, True, 100.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)
        v.note_hover(True, False, 102.5)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)  # still <= 3 s
        v.note_hover(True, False, 103.5)
        self.assertEqual(v.alpha, wf.ALPHA_DIM)  # > 3 s still -> 0.25
        v.note_hover(True, False, 106.5)
        self.assertEqual(v.alpha, wf.ALPHA_HIDDEN)  # > 6 s -> 0.0 (capture continues)

    def test_hover_wakes_from_hidden(self):
        v = self.view
        v.alpha = wf.ALPHA_HIDDEN
        v.note_hover(True, True, 200.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)

    def test_dragging_stays_bright(self):
        v = self.view
        v.mode = ("move", None)
        v.note_hover(True, False, 500.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)
        v.note_hover(False, False, 600.0)  # cursor even left the frame mid-drag
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)

    # drag inside to move ---------------------------------------------------
    def test_interior_press_drag_moves_frame(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 250, 70))
        self.assertEqual(v.mode, ("move", None))
        self.assertEqual(CURSOR["now"], "closedHand")
        self.drag_by(v, 250, 70, 10, 0, steps=1)
        self.assertEqual(self.origin(), (110, 300))
        self.assertEqual(self.size(), (W, H))
        self.assertEqual(len(self.changes), 1)
        self.assertIsNone(v.mode)
        self.assertEqual(CURSOR["now"], "arrow")

    def test_border_press_drag_moves_frame(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 100, 3))
        self.assertEqual(v.mode, ("move", None))
        self.drag_by(v, 100, 3, -20, 0, steps=1)
        self.assertEqual(self.origin(), (80, 300))
        self.assertEqual(len(self.changes), 1)

    def test_click_without_drag_does_not_change_region(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 250, 70))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 250, 70))
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)
        self.assertEqual(CURSOR["now"], "arrow")

    def test_drag_without_press_is_ignored(self):
        v = self.view
        v.mouseDragged_(self.event(NSEventTypeLeftMouseDragged, 260, 80))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 260, 80))
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)

    # handles resize --------------------------------------------------------
    def test_handle_press_is_resize(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 3, 3))  # nw handle centre
        self.assertEqual(v.mode, ("resize", "nw"))
        self.assertEqual(CURSOR["now"], "arrow")  # no hand cursor for resize
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 3, 3))

    def test_handle_drag_resizes_frame(self):
        v = self.view
        self.drag_by(v, 3, 3, 10, 10, steps=1)  # nw handle: right + up (cocoa) -> narrower, taller
        self.assertEqual(self.origin(), (110, 300))
        self.assertEqual(self.size(), (round(W - 10), round(H + 10)))
        self.assertEqual(len(self.changes), 1)

    # drawing ---------------------------------------------------------------
    def test_interior_fill_only_when_visible(self):
        v = self.view
        orig_color, orig_path = wf.NSColor, wf.NSBezierPath
        wf.NSColor, wf.NSBezierPath = _FakeColorFactory, _FakePath
        try:
            _FakePath.fills = []
            v.alpha = wf.ALPHA_HIDDEN
            v.drawRect_(NSMakeRect(0, 0, W, H))
            hidden_fills = list(_FakePath.fills)

            _FakePath.fills = []
            v.alpha = wf.ALPHA_DIM
            v.drawRect_(NSMakeRect(0, 0, W, H))
            visible_fills = list(_FakePath.fills)
        finally:
            wf.NSColor, wf.NSBezierPath = orig_color, orig_path
        interior = (W - 2 * wf.BORDER, H - 2 * wf.BORDER)
        self.assertNotIn(interior, hidden_fills)  # hidden: clicks pass through
        self.assertEqual(len(hidden_fills), 8)  # handles only
        self.assertEqual(visible_fills[0], interior)  # visible: interior tint accepts the mouse
        self.assertEqual(len(visible_fills), 9)


if __name__ == "__main__":
    unittest.main()
