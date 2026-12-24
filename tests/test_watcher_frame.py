"""Regression tests for the overlay frame's hover-arm / pass-through logic.

Uses a fake NSEvent.mouseLocation and synthesized NSEvents dispatched directly to the
view on the main thread, so it never touches the real mouse cursor.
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
W, H = 456.0, 146.0  # window for region 450x140 (+ 2*BORDER)
ORIGIN = (100.0, 300.0)


class _Loc:
    def __init__(self, x, y):
        self.x, self.y = x, y


class _FakeNSEvent:
    @staticmethod
    def mouseLocation():
        return _Loc(FAKE["x"], FAKE["y"])


class FrameArmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_nsevent = wf.NSEvent
        wf.NSEvent = _FakeNSEvent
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

    def setUp(self):
        self.window.setFrame_display_(NSMakeRect(ORIGIN[0], ORIGIN[1], W, H), False)
        v = self.view
        v.mode = None
        v.armed = False
        v.border_since = None
        v.alpha = wf.ALPHA_DIM
        v.last_active = 0.0
        v.last_pos = None
        v._dirty = False
        self.changes.clear()

    # helpers ---------------------------------------------------------------
    def point_cursor_at_view(self, vx, vy):
        f = self.window.frame()
        FAKE["x"] = float(f.origin.x) + vx
        FAKE["y"] = float(f.origin.y) + float(f.size.height) - vy

    def event(self, kind, vx, vy):
        return NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
            kind, NSMakePoint(vx, H - vy), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
        )

    def origin(self):
        f = self.window.frame()
        return (round(float(f.origin.x)), round(float(f.origin.y)))

    # tests -----------------------------------------------------------------
    def test_in_border_band(self):
        v = self.view
        self.assertTrue(v.in_border_band(2, 70))
        self.assertTrue(v.in_border_band(250, 3))
        self.assertTrue(v.in_border_band(W - 2, 70))
        self.assertTrue(v.in_border_band(250, H - 2))
        self.assertFalse(v.in_border_band(30, 70))
        self.assertFalse(v.in_border_band(250, 70))

    def test_hover_tick_brightens_interior(self):
        self.point_cursor_at_view(250, 70)
        self.hover.tick_(None)
        self.assertEqual(self.view.alpha, wf.ALPHA_BRIGHT)
        self.assertFalse(self.view.armed)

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

    def test_armed_border_stays_bright(self):
        v = self.view
        v.armed = True
        v.note_hover(True, False, 500.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)

    def test_border_hover_one_second_arms(self):
        v = self.view
        v.check_arm(10.0, True)
        self.assertFalse(v.armed)
        v.check_arm(10.9, True)
        self.assertFalse(v.armed)
        v.check_arm(11.01, True)
        self.assertTrue(v.armed)

    def test_leaving_border_disarms(self):
        v = self.view
        v.check_arm(10.0, True)
        v.check_arm(11.1, True)
        self.assertTrue(v.armed)
        v.check_arm(11.2, False)
        self.assertFalse(v.armed)

    def test_short_hover_press_drag_does_nothing(self):
        v = self.view
        v.check_arm(10.0, True)
        v.check_arm(10.5, True)
        self.assertFalse(v.armed)
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 100, 3))
        self.assertIsNone(v.mode)
        for i in range(1, 21):
            v.mouseDragged_(self.event(NSEventTypeLeftMouseDragged, 100 + i, 3))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 120, 3))
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)

    def test_armed_press_drag_moves_frame(self):
        v = self.view
        v.check_arm(10.0, True)
        v.check_arm(11.1, True)
        self.assertTrue(v.armed)
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 100, 3))
        self.assertEqual(v.mode, ("move", None))
        sx0, sy0 = ORIGIN[0] + 100.0, ORIGIN[1] + H - 3.0  # cursor screen pos (cocoa) at press
        for i in range(1, 11):
            f = self.window.frame()
            lx, ly = (sx0 + i) - float(f.origin.x), sy0 - float(f.origin.y)
            ev = NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                NSEventTypeLeftMouseDragged, NSMakePoint(lx, ly), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
            )
            v.mouseDragged_(ev)
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 100, 3))
        self.assertEqual(self.origin(), (110, 300))
        self.assertEqual(len(self.changes), 1)
        self.assertIsNone(v.mode)

    def test_interior_press_is_ignored(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 250, 70))
        self.assertIsNone(v.mode)
        v.mouseDragged_(self.event(NSEventTypeLeftMouseDragged, 260, 80))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 260, 80))
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)

    def test_handle_press_is_resize(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 3, 3))  # nw handle centre
        self.assertEqual(v.mode, ("resize", "nw"))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 3, 3))


if __name__ == "__main__":
    unittest.main()
