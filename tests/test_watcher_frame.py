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

if sys.platform != "darwin":  # the floating frame uses AppKit (macOS only, see docs/PLATFORMS.md)
    raise unittest.SkipTest("watcher_frame needs AppKit (macOS)")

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
        v.rect_enabled = True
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
        self.assertEqual(v.alpha, wf.ALPHA_DIM)  # stays a faint outline while the RECT switch is on
        v.note_hover(False, False, 120.0)
        self.assertEqual(v.alpha, wf.ALPHA_DIM)  # cursor left -> still faint outline

    def test_rect_hidden_forces_alpha_zero_and_ignores_hover(self):
        v = self.view
        v.note_hover(True, True, 100.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)
        v.set_rect_enabled(False)
        self.assertEqual(v.alpha, wf.ALPHA_HIDDEN)
        self.assertFalse(v.rect_enabled)
        v.note_hover(True, True, 101.0)  # cursor over the area never wakes a hidden rectangle
        self.assertEqual(v.alpha, wf.ALPHA_HIDDEN)
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 250, 70))  # clicks do nothing either
        self.assertIsNone(v.mode)
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 250, 70))
        self.assertEqual(len(self.changes), 0)

    def test_rect_shown_again_brightens_and_fades(self):
        import time
        v = self.view
        v.set_rect_enabled(False)
        self.assertEqual(v.alpha, wf.ALPHA_HIDDEN)
        v.set_rect_enabled(True)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)
        now = time.monotonic()
        v.note_hover(True, False, now + wf.FADE_AFTER + 1.0)
        self.assertEqual(v.alpha, wf.ALPHA_DIM)
        v.note_hover(True, True, now + wf.FADE_AFTER + 2.0)
        self.assertEqual(v.alpha, wf.ALPHA_BRIGHT)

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


class ReadToggleTests(unittest.TestCase):
    """Floating READ button: click = READ on/off, drag = move it (not a toggle)."""

    @classmethod
    def setUpClass(cls):
        cls._orig_nsevent = wf.NSEvent
        cls._orig_nscursor = wf.NSCursor
        wf.NSEvent = _FakeNSEvent
        wf.NSCursor = _FakeNSCursor
        cls.app = NSApplication.sharedApplication()
        cls.TW, cls.TH = float(wf.TOGGLE_W), float(wf.TOGGLE_H)
        cls.window = wf._FrameWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(ORIGIN[0], ORIGIN[1], cls.TW, cls.TH), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
        )
        cls.window.setOpaque_(False)
        cls.window.setBackgroundColor_(NSColor.clearColor())
        cls.window.setReleasedWhenClosed_(False)
        cls.view = wf.ReadToggleView.alloc().initWithFrame_(NSMakeRect(0, 0, cls.TW, cls.TH))
        cls.window.setContentView_(cls.view)

    @classmethod
    def tearDownClass(cls):
        cls.window.orderOut_(None)
        wf.NSEvent = cls._orig_nsevent
        wf.NSCursor = cls._orig_nscursor

    def setUp(self):
        self.window.setFrame_display_(NSMakeRect(ORIGIN[0], ORIGIN[1], self.TW, self.TH), False)
        v = self.view
        v.on = False
        v.rect_on = True
        v.ocr = "burmese"
        v.style = "line"
        v.colour = "auto"
        v.read_state = None
        v.style_state = None
        v.colour_state = None
        v.on_toggle = None
        v.on_rect_toggle = None
        v.on_reset = None
        v.on_ocr = None
        v.on_style = None
        v.on_colour = None
        v.on_colour_pick = None
        v.on_change = None
        v.on_escape = None
        v.mode = None
        v._row = "read"
        v._ocr_pick = "burmese"
        v._style_pick = "line"
        v._colour_pick = "cycle"
        v._dirty = False
        v.grab = (0.0, 0.0)
        v._press = (0.0, 0.0)
        self.toggles = []
        self.rect_toggles = []
        self.resets = []
        self.ocrs = []
        self.styles = []
        self.colours = []
        self.picks = []
        self.changes = []
        v.on_toggle = lambda: self.toggles.append(True)
        v.on_rect_toggle = lambda: self.rect_toggles.append(True)
        v.on_reset = lambda: self.resets.append(True)
        v.on_ocr = lambda mode: self.ocrs.append(mode)
        v.on_style = lambda style: self.styles.append(style)
        v.on_colour = lambda colour: self.colours.append(colour)
        v.on_colour_pick = lambda: self.picks.append(True)
        v.on_change = lambda: self.changes.append(self.origin())
        CURSOR["now"] = "arrow"

    def event(self, kind, vx, vy):
        return NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
            kind, NSMakePoint(vx, vy), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
        )

    def click(self, vx=60.0, vy=67.0):
        """Click on the READ row (view coords, y from the bottom; READ row = y 48..86)."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_rect(self, vx=60.0, vy=36.0):
        """Click on the RECT row in the middle of the container (y 24..48)."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_reset(self, vx=60.0, vy=12.0):
        """Click on the Latest Subtitle row at the bottom of the container (y 0..24)."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_ocr(self, vx=30.0, vy=98.0):
        """Click on the OCR row of the container (y 86..110).
        x < 58 = မြန်မာ (BurVision), x >= 58 = English (Apple Vision)."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_style(self, vx=19.0, vy=122.0):
        """Click on the STYLE row of the container (y 110..134).
        halves: x < 58 = Line, else Phrase."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_colour(self, vx=30.0, vy=146.0):
        """Click on the left part of the COLOUR row at the very top (y 134..158): cycle preset."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def click_colour_get(self, vx=92.0, vy=146.0):
        """Click on GET (eyedropper) on the right of the COLOUR row (y 134..158)."""
        self.view.mouseDown_(self.event(NSEventTypeLeftMouseDown, vx, vy))
        self.view.mouseUp_(self.event(NSEventTypeLeftMouseUp, vx, vy))

    def drag_by(self, v, start_vx, start_vy, dx, dy, steps=8):
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, start_vx, start_vy))
        f = self.window.frame()
        sx0 = float(f.origin.x) + start_vx
        sy0 = float(f.origin.y) + start_vy
        for i in range(1, steps + 1):
            f = self.window.frame()
            lx = (sx0 + dx * i / steps) - float(f.origin.x)
            ly = (sy0 + dy * i / steps) - float(f.origin.y)
            ev = NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                NSEventTypeLeftMouseDragged, NSMakePoint(lx, ly), 0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0
            )
            v.mouseDragged_(ev)
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, start_vx, start_vy))

    def origin(self):
        f = self.window.frame()
        return (round(float(f.origin.x)), round(float(f.origin.y)))

    def test_click_toggles_without_moving(self):
        self.click()
        self.assertEqual(len(self.toggles), 1)
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)
        self.assertIsNone(self.view.mode)

    def test_small_jitter_is_still_a_click(self):
        v = self.view
        v.mouseDown_(self.event(NSEventTypeLeftMouseDown, 60, 67))
        f = self.window.frame()
        sx0, sy0 = float(f.origin.x) + 60, float(f.origin.y) + 67
        v.mouseDragged_(NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
            NSEventTypeLeftMouseDragged, NSMakePoint(sx0 + 2 - float(f.origin.x), sy0 + 2 - float(f.origin.y)),
            0, 0.0, self.window.windowNumber(), None, 0, 1, 1.0))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 62, 69))
        self.assertEqual(len(self.toggles), 1)
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.changes), 0)

    def test_drag_moves_button_without_toggling(self):
        v = self.view
        self.drag_by(v, 60, 67, 40, 25, steps=1)
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(len(self.toggles), 0)  # dragging never toggles READ
        self.assertEqual(len(self.changes), 1)
        self.assertEqual(CURSOR["now"], "arrow")
        self.assertIsNone(v.mode)

    def test_drag_without_press_is_ignored(self):
        v = self.view
        v.mouseDragged_(self.event(NSEventTypeLeftMouseDragged, 80, 25))
        v.mouseUp_(self.event(NSEventTypeLeftMouseUp, 80, 25))
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(len(self.toggles), 0)
        self.assertEqual(len(self.changes), 0)

    # ---- RECT switch (bottom row) -----------------------------------------
    def test_rect_switch_click_toggles_rectangle_only(self):
        self.click_rect()
        self.assertEqual(self.rect_toggles, [True])
        self.assertEqual(self.toggles, [])  # READ not touched
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(self.changes, [])

    def test_rect_switch_without_callback_flips_its_own_state(self):
        v = self.view
        v.on_rect_toggle = None
        self.assertTrue(v.rect_on)
        self.click_rect()
        self.assertFalse(v.rect_on)
        self.click_rect()
        self.assertTrue(v.rect_on)
        self.assertEqual(self.toggles, [])

    def test_rect_row_drag_moves_without_toggling(self):
        v = self.view
        self.drag_by(v, 60, 12, 40, 25, steps=1)  # press on the RECT row and drag
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(len(self.changes), 1)

    def test_read_and_rect_rows_do_not_cross_trigger(self):
        self.click()  # READ row
        self.assertEqual(self.toggles, [True])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.click_rect()  # RECT row
        self.assertEqual(self.toggles, [True])
        self.assertEqual(self.rect_toggles, [True])
        self.assertEqual(self.resets, [])

    # ---- Latest Subtitle row (bottom) --------------------------------------
    def test_container_has_six_rows(self):
        self.assertEqual(wf.TOGGLE_H, wf.TOGGLE_COLOUR_H + wf.TOGGLE_STYLE_H + wf.TOGGLE_OCR_H
                         + wf.TOGGLE_ROW_H + wf.TOGGLE_RECT_H + wf.TOGGLE_RESET_H)
        self.assertEqual((wf.TOGGLE_W, wf.TOGGLE_H), (116, 158))
        # OCR row sits above READ (48..86): y 86..110
        self.assertEqual(wf.TOGGLE_RESET_H + wf.TOGGLE_RECT_H + wf.TOGGLE_ROW_H, 86)
        self.assertEqual(wf.TOGGLE_OCR_H, 24)
        # STYLE row: y 110..134
        self.assertEqual(wf.TOGGLE_RESET_H + wf.TOGGLE_RECT_H + wf.TOGGLE_ROW_H + wf.TOGGLE_OCR_H, 110)
        self.assertEqual(wf.TOGGLE_STYLE_H, 24)
        # COLOUR row is the very top: y 134..158
        self.assertEqual(wf.TOGGLE_RESET_H + wf.TOGGLE_RECT_H + wf.TOGGLE_ROW_H + wf.TOGGLE_OCR_H
                         + wf.TOGGLE_STYLE_H, 134)
        self.assertEqual(wf.TOGGLE_COLOUR_H, 24)

    def test_latest_subtitle_click_calls_reset_only(self):
        self.click_reset()
        self.assertEqual(self.resets, [True])
        self.assertEqual(self.toggles, [])  # READ not touched
        self.assertEqual(self.rect_toggles, [])  # RECT not touched
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(self.changes, [])

    def test_latest_subtitle_row_drag_moves_without_resetting(self):
        v = self.view
        self.drag_by(v, 60, 12, 40, 25, steps=1)  # press on the Latest Subtitle row and drag
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(self.resets, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(len(self.changes), 1)

    def test_reset_without_callback_is_harmless(self):
        v = self.view
        v.on_reset = None
        self.click_reset()
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.origin(), (100, 300))

    # ---- OCR engine switch row (top, above READ) ---------------------------
    def test_ocr_click_picks_left_burmese_and_right_english(self):
        self.click_ocr(vx=30.0, vy=98.0)  # left segment = မြန်မာ
        self.assertEqual(self.ocrs, ["burmese"])
        self.click_ocr(vx=86.0, vy=98.0)  # right segment = English
        self.assertEqual(self.ocrs, ["burmese", "english"])
        self.assertEqual(self.toggles, [])  # READ not touched
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(self.changes, [])

    def test_ocr_click_without_callback_sets_own_mode(self):
        v = self.view
        v.on_ocr = None
        self.assertEqual(v.ocr, "burmese")
        self.click_ocr(vx=86.0, vy=98.0)
        self.assertEqual(v.ocr, "english")
        self.click_ocr(vx=30.0, vy=98.0)
        self.assertEqual(v.ocr, "burmese")
        self.assertEqual(self.toggles, [])

    def test_ocr_row_drag_moves_without_switching(self):
        v = self.view
        self.drag_by(v, 30, 98, 40, 25, steps=1)  # press on the OCR row and drag
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(self.ocrs, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.assertEqual(len(self.changes), 1)

    def test_set_ocr_accepts_only_known_modes(self):
        v = self.view
        v.set_ocr("klingon")
        self.assertEqual(v.ocr, "burmese")
        v.set_ocr("english")
        self.assertEqual(v.ocr, "english")
        v.set_ocr("burmese")
        self.assertEqual(v.ocr, "burmese")

    def test_ocr_read_rect_reset_rows_do_not_cross_trigger(self):
        self.click_ocr(vx=86.0, vy=98.0)
        self.assertEqual(self.ocrs, ["english"])
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.click()  # READ row
        self.assertEqual(self.ocrs, ["english"])
        self.assertEqual(self.toggles, [True])

    # ---- STYLE switch row (very top, above OCR) ------------------------------
    def test_style_click_picks_halves_line_phrase(self):
        self.click_style(vx=30.0, vy=122.0)  # left half = Line
        self.assertEqual(self.styles, ["line"])
        self.click_style(vx=86.0, vy=122.0)  # right half = Phrase (stream)
        self.assertEqual(self.styles, ["line", "stream"])
        self.click_style(vx=57.0, vy=122.0)  # just left of the middle = Line again
        self.assertEqual(self.styles, ["line", "stream", "line"])
        self.assertEqual(self.ocrs, [])  # OCR not touched
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(self.changes, [])

    def test_style_click_without_callback_sets_own_style(self):
        v = self.view
        v.on_style = None
        self.assertEqual(v.style, "line")
        self.click_style(vx=86.0, vy=122.0)
        self.assertEqual(v.style, "stream")
        self.click_style(vx=30.0, vy=122.0)
        self.assertEqual(v.style, "line")
        self.assertEqual(self.toggles, [])

    def test_style_row_drag_moves_without_switching(self):
        v = self.view
        self.drag_by(v, 58, 122, 40, 25, steps=1)  # press on the STYLE row and drag
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(self.styles, [])
        self.assertEqual(self.ocrs, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(len(self.changes), 1)

    def test_set_style_accepts_only_known_styles(self):
        v = self.view
        v.set_style("stream")
        self.assertEqual(v.style, "stream")
        v.set_style("klingon")
        self.assertEqual(v.style, "line")  # unknown -> default Line
        v.set_style("stream")
        self.assertEqual(v.style, "stream")
        v.set_style("auto")  # removed style -> default Line
        self.assertEqual(v.style, "line")
        v.set_style("")
        self.assertEqual(v.style, "line")

    def test_sync_follows_style_state(self):
        v = self.view
        cur = ["line"]
        v.style_state = lambda: cur[0]
        v.sync()
        self.assertEqual(v.style, "line")
        cur[0] = "stream"  # changed from the panel / stdin: the poll timer calls sync()
        v.sync()
        self.assertEqual(v.style, "stream")

    # ---- COLOUR row (very top, above STYLE) ----------------------------------
    def test_colour_left_click_cycles_presets(self):
        self.click_colour(vx=30.0, vy=146.0)  # auto -> white
        self.assertEqual(self.colours, ["white"])
        self.click_colour(vx=30.0, vy=146.0)  # white -> yellow
        self.assertEqual(self.colours, ["white", "yellow"])
        self.click_colour(vx=30.0, vy=146.0)  # yellow -> auto
        self.assertEqual(self.colours, ["white", "yellow", "auto"])
        self.assertEqual(self.picks, [])  # GET not touched
        self.assertEqual(self.styles, [])
        self.assertEqual(self.ocrs, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(self.rect_toggles, [])
        self.assertEqual(self.resets, [])
        self.assertEqual(self.origin(), (100, 300))
        self.assertEqual(self.changes, [])

    def test_colour_get_click_calls_eyedropper_only(self):
        self.click_colour_get(vx=92.0, vy=146.0)
        self.assertEqual(self.picks, [True])
        self.assertEqual(self.colours, [])  # preset not cycled
        self.assertEqual(self.styles, [])
        self.assertEqual(self.origin(), (100, 300))

    def test_colour_click_without_callback_sets_own_colour(self):
        v = self.view
        v.on_colour = None
        self.assertEqual(v.colour, "auto")
        self.click_colour(vx=30.0, vy=146.0)
        self.assertEqual(v.colour, "white")
        self.click_colour(vx=30.0, vy=146.0)
        self.assertEqual(v.colour, "yellow")
        v.set_colour("#FFE000")  # picked from the screen -> next click goes back to Auto
        self.assertEqual(v.colour, "#ffe000")
        self.click_colour(vx=30.0, vy=146.0)
        self.assertEqual(v.colour, "auto")
        self.assertEqual(self.toggles, [])

    def test_colour_row_drag_moves_without_switching(self):
        v = self.view
        self.drag_by(v, 30, 146, 40, 25, steps=1)  # press on the COLOUR row and drag
        self.assertEqual(self.origin(), (140, 325))
        self.assertEqual(self.colours, [])
        self.assertEqual(self.picks, [])
        self.assertEqual(self.styles, [])
        self.assertEqual(self.toggles, [])
        self.assertEqual(len(self.changes), 1)

    def test_set_colour_normalises_and_rejects_unknown(self):
        v = self.view
        v.set_colour("yellow")
        self.assertEqual(v.colour, "yellow")
        v.set_colour("klingon")
        self.assertEqual(v.colour, "auto")  # unknown -> default Auto
        v.set_colour("#ABC")
        self.assertEqual(v.colour, "#aabbcc")
        v.set_colour("#FFe000")
        self.assertEqual(v.colour, "#ffe000")
        v.set_colour("")
        self.assertEqual(v.colour, "auto")

    def test_sync_follows_colour_state(self):
        v = self.view
        cur = ["auto"]
        v.colour_state = lambda: cur[0]
        v.sync()
        self.assertEqual(v.colour, "auto")
        cur[0] = "#ffe000"  # picked in the panel / changed from the pill: the poll timer calls sync()
        v.sync()
        self.assertEqual(v.colour, "#ffe000")

    def test_next_colour_cycles_and_leaves_custom_to_auto(self):
        self.assertEqual(wf.next_colour("auto"), "white")
        self.assertEqual(wf.next_colour("white"), "yellow")
        self.assertEqual(wf.next_colour("yellow"), "auto")
        self.assertEqual(wf.next_colour("#ffe000"), "auto")

    def test_nscolor_to_hex_converts_srgb(self):
        color = NSColor.colorWithCalibratedRed_green_blue_alpha_(0.96, 0.95, 0.62, 1.0)
        self.assertEqual(wf._nscolor_to_hex(color), "#f7f3ae")  # converted to sRGB, rounded
        self.assertEqual(wf._nscolor_to_hex(NSColor.colorWithCalibratedRed_green_blue_alpha_(1.0, 1.0, 1.0, 1.0)),
                         "#ffffff")
        self.assertIsNone(wf._nscolor_to_hex(object()))  # unreadable colour -> None

    def test_sync_follows_gate_and_click_flips_it(self):
        import threading

        gate = threading.Event()
        v = self.view
        v.read_state = gate.is_set
        v.on_toggle = lambda: gate.set() if not gate.is_set() else gate.clear()
        v.sync()
        self.assertFalse(v.on)  # paused (amber)
        self.click()
        self.assertTrue(gate.is_set())
        self.assertTrue(v.on)  # reading (green)
        self.click()
        self.assertFalse(gate.is_set())
        self.assertFalse(v.on)
        gate.set()  # changed from outside (stdin "read on"): the poll timer calls sync()
        v.sync()
        self.assertTrue(v.on)

    def test_escape_stops_the_watcher(self):
        escaped = []
        self.view.on_escape = lambda: escaped.append(True)

        class _Key:
            def __init__(self, code):
                self._code = code

            def keyCode(self):
                return self._code

        self.view.keyDown_(_Key(49))
        self.assertEqual(escaped, [])
        self.view.keyDown_(_Key(53))
        self.assertEqual(escaped, [True])

    def test_draw_off_and_on_colors_and_knob(self):
        rec = {"colors": [], "paths": [], "texts": [], "text_colors": []}

        class _C:
            def __init__(self, rgb, alpha):
                self.rgb, self.alpha = rgb, alpha

            def set(self):
                rec["colors"].append((self.rgb, self.alpha))

        class _ColorFactory:
            @staticmethod
            def colorWithCalibratedRed_green_blue_alpha_(r, g, b, a):
                return _C((round(r, 2), round(g, 2), round(b, 2)), a)

            @staticmethod
            def colorWithCalibratedWhite_alpha_(w, a):
                return _C(("w", round(w, 2)), a)

        class _Path:
            def fill(self):
                rec["paths"].append(("fill",))

            def stroke(self):
                rec["paths"].append(("stroke",))

            def setLineWidth_(self, width):
                pass

            @staticmethod
            def fillRect_(rect):
                rec["paths"].append(("rect", round(float(rect.size.width), 1), round(float(rect.size.height), 1)))

            @staticmethod
            def bezierPathWithRoundedRect_xRadius_yRadius_(rect, rx, ry):
                rec["paths"].append(("rounded", round(float(rect.size.width), 1), round(float(rect.size.height), 1)))
                return _Path()

            @staticmethod
            def bezierPathWithOvalInRect_(rect):
                rec["paths"].append(("oval", round(float(rect.origin.x), 1), round(float(rect.origin.y), 1),
                                     round(float(rect.size.width), 1)))
                return _Path()

        class _Font:
            @staticmethod
            def boldSystemFontOfSize_(size):
                return ("font", size)

        class _Size:
            width, height = 28.0, 14.0

        class _Label:
            def __init__(self, s="READ"):
                self.s = s

            def sizeWithAttributes_(self, attrs):
                return _Size()

            def drawAtPoint_withAttributes_(self, point, attrs):
                rec["texts"].append(self.s)
                rec["text_colors"].append((self.s, attrs[wf.NSForegroundColorAttributeName].rgb))

        class _NSString:
            @staticmethod
            def stringWithString_(s):
                return _Label(s)

        orig = (wf.NSColor, wf.NSBezierPath, wf.NSFont, wf.NSString)
        wf.NSColor, wf.NSBezierPath, wf.NSFont, wf.NSString = _ColorFactory, _Path, _Font, _NSString
        try:
            v = self.view
            v.on = False
            v.rect_on = True
            v.ocr = "burmese"
            v.style = "line"
            rec["colors"].clear(); rec["paths"].clear(); rec["texts"].clear(); rec["text_colors"].clear()
            v.drawRect_(NSMakeRect(0, 0, self.TW, self.TH))
            off = {"colors": list(rec["colors"]), "paths": list(rec["paths"]), "texts": list(rec["texts"]),
                   "text_colors": list(rec["text_colors"])}

            v.on = True
            rec["colors"].clear(); rec["paths"].clear(); rec["texts"].clear(); rec["text_colors"].clear()
            v.drawRect_(NSMakeRect(0, 0, self.TW, self.TH))
            on = {"colors": list(rec["colors"]), "paths": list(rec["paths"]), "texts": list(rec["texts"]),
                  "text_colors": list(rec["text_colors"])}

            v.on = False
            v.rect_on = False  # RECT switch off -> grey
            rec["colors"].clear(); rec["paths"].clear(); rec["texts"].clear(); rec["text_colors"].clear()
            v.drawRect_(NSMakeRect(0, 0, self.TW, self.TH))
            rect_off = {"colors": list(rec["colors"]), "paths": list(rec["paths"]), "texts": list(rec["texts"]),
                        "text_colors": list(rec["text_colors"])}

            v.rect_on = True
            v.ocr = "english"  # OCR switch: English segment highlighted
            rec["colors"].clear(); rec["paths"].clear(); rec["texts"].clear(); rec["text_colors"].clear()
            v.drawRect_(NSMakeRect(0, 0, self.TW, self.TH))
            ocr_en = {"colors": list(rec["colors"]), "paths": list(rec["paths"]), "texts": list(rec["texts"]),
                      "text_colors": list(rec["text_colors"])}

            v.ocr = "burmese"
            v.style = "stream"  # STYLE switch: Phrase segment highlighted
            rec["colors"].clear(); rec["paths"].clear(); rec["texts"].clear(); rec["text_colors"].clear()
            v.drawRect_(NSMakeRect(0, 0, self.TW, self.TH))
            style_stream = {"colors": list(rec["colors"]), "paths": list(rec["paths"]), "texts": list(rec["texts"]),
                            "text_colors": list(rec["text_colors"])}
        finally:
            wf.NSColor, wf.NSBezierPath, wf.NSFont, wf.NSString = orig
        self.assertIn(((1.0, 0.7, 0.33), 0.85), off["colors"])  # amber border = paused
        self.assertIn(((0.0, 0.9, 0.6), 0.85), on["colors"])  # green border = reading
        labels = ["READ", "RECT", "Latest Subtitle", "မြန်မာ", "English", "Line", "Phrase", "Auto", "GET"]
        self.assertEqual(off["texts"], labels)
        self.assertEqual(on["texts"], labels)
        off_ovals = [p for p in off["paths"] if p[0] == "oval"]
        on_ovals = [p for p in on["paths"] if p[0] == "oval"]
        # READ LED + READ knob + RECT knob + two colour dots (auto = white + yellow)
        self.assertEqual(len(off_ovals), 5)
        self.assertEqual(len(on_ovals), 5)
        self.assertEqual(off_ovals[0][2], 63.0)  # READ LED sits in the READ row (y 48..86)
        self.assertEqual(off_ovals[1][1], 72.0)  # READ knob left when off
        self.assertEqual(on_ovals[1][1], 86.0)  # READ knob slid right when on
        self.assertEqual(off_ovals[2][1], 89.0)  # RECT knob right when shown
        self.assertEqual(off_ovals[2][2], 30.0)  # RECT row is below READ (y 24..48)
        self.assertEqual(off_ovals[3][2], 142.0)  # colour dot in the COLOUR row (y 134..158)
        self.assertEqual(off_ovals[4][2], 142.0)
        self.assertIn(((0.0, 1.0, 0.55), 1.0), on["colors"])  # RECT shown = frame green
        self.assertIn((("w", 0.62), 1.0), rect_off["colors"])  # RECT hidden = grey knob
        self.assertNotIn(((0.0, 1.0, 0.55), 1.0), rect_off["colors"])
        self.assertIn(((1.0, 0.45, 0.5), 1.0), off["colors"])  # Latest Subtitle label/icon colour
        rect_off_ovals = [p for p in rect_off["paths"] if p[0] == "oval"]
        self.assertEqual(rect_off_ovals[2][1], 79.0)
        # hairline dividers between the six rows are drawn
        dividers = [p for p in off["paths"] if p[0] == "rect" and p[2] == 1.0]
        self.assertEqual(len(dividers), 5)
        # the bin icon (lid + body) is drawn in the Latest Subtitle row
        icon_rects = [p for p in off["paths"] if p[0] == "rect" and p[2] > 1.0]
        self.assertEqual(len(icon_rects), 2)
        # OCR row: segmented track + highlighted active segment, active label dark / inactive grey
        self.assertIn(("rounded", 96.0, 18.0), off["paths"])
        self.assertIn(("rounded", 45.0, 15.0), off["paths"])
        self.assertIn(((0.0, 0.9, 0.6), 0.88), off["colors"])  # active segment green
        self.assertIn(("မြန်မာ", (0.02, 0.08, 0.06)), off["text_colors"])
        self.assertIn(("English", ("w", 0.62)), off["text_colors"])
        self.assertIn(("English", (0.02, 0.08, 0.06)), ocr_en["text_colors"])
        self.assertIn(("မြန်မာ", ("w", 0.62)), ocr_en["text_colors"])
        # STYLE row: two segments (96 / 2 = 48 wide, active 45), Line active by default
        self.assertIn(("rounded", 45.0, 15.0), off["paths"])
        self.assertIn(("Line", (0.02, 0.08, 0.06)), off["text_colors"])
        self.assertIn(("Phrase", ("w", 0.62)), off["text_colors"])
        self.assertIn(("Phrase", (0.02, 0.08, 0.06)), style_stream["text_colors"])
        self.assertIn(("Line", ("w", 0.62)), style_stream["text_colors"])
        # COLOUR row: value label + gold GET button (36 px wide) with dark text
        self.assertIn(("rounded", 36.0, 15.0), off["paths"])
        self.assertIn(((1.0, 0.82, 0.4), 0.92), off["colors"])  # GET button gold
        self.assertIn(("Auto", ("w", 0.82)), off["text_colors"])
        self.assertIn(("GET", (0.1, 0.07, 0.02)), off["text_colors"])


class ToggleOriginTests(unittest.TestCase):
    """Position of the READ button: saved place if on screen, else bottom-right of the frame's screen."""

    MON = {"left": -373, "top": -1080, "width": 1920, "height": 1080}
    REGION = (-231, -259, 1546, 220)
    SCREEN = (-373.0, 956.0, 1920.0, 1080.0)

    def make(self, toggle_pos=None, **kw):
        return wf.WatcherFrame(self.MON, 956, initial=self.REGION, toggle_pos=toggle_pos, **kw)

    def test_default_is_bottom_right_of_the_frames_screen(self):
        import unittest.mock
        w = self.make()
        with unittest.mock.patch.object(wf, "_screen_for_rect", return_value=self.SCREEN):
            tx, ty = w._toggle_origin(0.0, 0.0, 10.0, 10.0)
        self.assertEqual((tx, ty), (1407.0, 980.0))  # sx+sw-W-24, sy+24 (Cocoa bottom-left)

    def test_saved_position_is_restored(self):
        import unittest.mock
        w = self.make(toggle_pos=(100, 50))  # global top-left px
        with unittest.mock.patch.object(wf, "_on_some_screen", return_value=True):
            tx, ty = w._toggle_origin(0.0, 0.0, 10.0, 10.0)
        self.assertEqual((tx, ty), (100.0, 748.0))  # 956 - (50 + TOGGLE_H=158)

    def test_off_screen_saved_position_falls_back(self):
        import unittest.mock
        w = self.make(toggle_pos=(99999, 99999))
        with unittest.mock.patch.object(wf, "_on_some_screen", return_value=False), \
                unittest.mock.patch.object(wf, "_screen_for_rect", return_value=self.SCREEN):
            tx, ty = w._toggle_origin(0.0, 0.0, 10.0, 10.0)
        self.assertEqual((tx, ty), (1407.0, 980.0))

    def test_moved_button_reports_and_saves_global_top_left(self):
        import contextlib
        import io
        saved = []

        class _O:
            x, y = 1407.0, 980.0

        class _S:
            width, height = float(wf.TOGGLE_W), float(wf.TOGGLE_H)

        class _F:
            origin, size = _O(), _S()

        class _Win:
            def frame(self):
                return _F()

        w = self.make(on_toggle_move=saved.append)
        w._toggle_window = _Win()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_toggle_moved()
        self.assertEqual(saved, [(1407, -182)])  # 956 - (980 + 158)
        self.assertEqual(w._toggle_pos, (1407, -182))
        self.assertIn("[toggle] READ button moved -> x=1407 y=-182", out.getvalue())

    # ---- COLOUR row callbacks / eyedropper ---------------------------------
    def test_colour_click_logs_and_reports_only_on_change(self):
        import contextlib
        import io
        picked = []
        w = self.make(colour="auto", on_colour=picked.append)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_colour_click("white")
            w._on_colour_click("white")  # unchanged -> nothing
            w._on_colour_click("yellow")
        self.assertEqual(picked, ["white", "yellow"])
        self.assertEqual(w._colour, "yellow")
        self.assertIn("[color] subtitle colour white", out.getvalue())
        self.assertIn("[color] subtitle colour yellow", out.getvalue())
        self.assertEqual(out.getvalue().count("[color] subtitle colour white"), 1)

    def test_eyedropper_result_becomes_the_colour(self):
        import contextlib
        import io
        picked = []
        w = self.make(colour="auto", on_colour=picked.append)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._set_colour_live("#FFe000")
        self.assertEqual(w._colour, "#ffe000")
        self.assertEqual(picked, ["#ffe000"])
        self.assertIn("[color] subtitle colour #ffe000", out.getvalue())

    def test_pick_request_opens_sampler_once_and_cancels_cleanly(self):
        import contextlib
        import io
        import threading
        import unittest.mock as mock
        req = threading.Event()
        w = self.make(pick_request=req)
        opened = []
        handlers = []

        class _Sampler:
            @classmethod
            def alloc(cls):
                return cls()

            def init(self):
                return self

            def showSamplerWithSelectionHandler_(self, handler):
                opened.append(True)
                handlers.append(handler)

        out = io.StringIO()
        with mock.patch("AppKit.NSColorSampler", _Sampler), contextlib.redirect_stdout(out):
            w._poll_pick()  # nothing requested
            self.assertEqual(opened, [])
            req.set()
            w._poll_pick()
            self.assertFalse(req.is_set())
            self.assertEqual(opened, [True])
            self.assertTrue(w._sampling)
            w._poll_pick()  # already sampling -> no second loupe
            self.assertEqual(len(opened), 1)
            handlers[0](None)  # Esc / cancel
            self.assertFalse(w._sampling)
        self.assertIn("[color] pick cancelled", out.getvalue())
        self.assertEqual(w._colour, "auto")

    def test_pick_request_with_colour_sets_it(self):
        import contextlib
        import io
        import threading
        import unittest.mock as mock
        req = threading.Event()
        picked = []
        w = self.make(pick_request=req, on_colour=picked.append)
        handlers = []

        class _Sampler:
            @classmethod
            def alloc(cls):
                return cls()

            def init(self):
                return self

            def showSamplerWithSelectionHandler_(self, handler):
                handlers.append(handler)

        out = io.StringIO()
        with mock.patch("AppKit.NSColorSampler", _Sampler), contextlib.redirect_stdout(out):
            req.set()
            w._poll_pick()
            handlers[0](NSColor.colorWithCalibratedRed_green_blue_alpha_(1.0, 0.9, 0.0, 1.0))
        self.assertEqual(w._colour, "#ffe800")  # calibrated yellow -> sRGB #ffe800
        self.assertEqual(picked, ["#ffe800"])
        self.assertIn("[color] subtitle colour #ffe800", out.getvalue())

    # ---- RECT switch (rectangle overlay show/hide) -------------------------
    def test_rect_switch_defaults_to_shown(self):
        w = self.make()
        self.assertTrue(w._rect_visible)

    def test_rect_click_hides_and_shows_and_reports(self):
        import contextlib
        import io
        saved = []
        w = self.make(rect_visible=True, on_rect_toggle=saved.append)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_rect_click()
        self.assertFalse(w._rect_visible)
        self.assertEqual(saved, [False])
        self.assertIn("[rect] rectangle hidden", out.getvalue())
        with contextlib.redirect_stdout(out):
            w._on_rect_click()
        self.assertTrue(w._rect_visible)
        self.assertEqual(saved, [False, True])
        self.assertIn("[rect] rectangle shown", out.getvalue())

    def test_saved_rect_hidden_is_restored(self):
        w = self.make(rect_visible=False)
        self.assertFalse(w._rect_visible)
        w2 = self.make(rect_visible=None)
        self.assertTrue(w2._rect_visible)  # not saved yet -> shown

    # ---- Latest Subtitle row ------------------------------------------------
    def test_reset_click_calls_the_callback(self):
        called = []
        w = self.make(on_reset=lambda: called.append(True))
        w._on_reset_click()
        self.assertEqual(called, [True])

    def test_reset_click_without_callback_is_harmless(self):
        w = self.make()
        w._on_reset_click()  # must not raise
        self.assertIsNone(w._on_reset_cb)

    # ---- OCR engine switch row (top, above READ) ----------------------------
    def test_ocr_defaults_to_burmese_and_unknown_falls_back(self):
        self.assertEqual(self.make()._ocr, "burmese")
        self.assertEqual(self.make(ocr="english")._ocr, "english")
        self.assertEqual(self.make(ocr="klingon")._ocr, "burmese")

    def test_ocr_click_switches_logs_and_reports(self):
        import contextlib
        import io
        switched = []
        w = self.make(ocr="burmese", on_ocr=switched.append)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_ocr_click("english")
        self.assertEqual(w._ocr, "english")
        self.assertEqual(switched, ["english"])
        self.assertIn("[ocr] engine english", out.getvalue())
        # clicking the already-active segment does nothing (no duplicate log / restart)
        with contextlib.redirect_stdout(out):
            w._on_ocr_click("english")
        self.assertEqual(switched, ["english"])
        self.assertEqual(out.getvalue().count("[ocr] engine english"), 1)
        with contextlib.redirect_stdout(out):
            w._on_ocr_click("burmese")
        self.assertEqual(w._ocr, "burmese")
        self.assertEqual(switched, ["english", "burmese"])
        self.assertIn("[ocr] engine burmese", out.getvalue())

    def test_ocr_click_without_callback_is_harmless(self):
        import contextlib
        import io
        w = self.make(ocr="burmese")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_ocr_click("english")  # must not raise
        self.assertEqual(w._ocr, "english")
        self.assertIsNone(w._on_ocr_cb)
        self.assertIn("[ocr] engine english", out.getvalue())

    # ---- STYLE switch row (very top, above OCR) -----------------------------
    def test_style_defaults_to_line_and_unknown_falls_back(self):
        self.assertEqual(self.make()._style, "line")
        self.assertEqual(self.make(style="stream")._style, "stream")
        self.assertEqual(self.make(style="klingon")._style, "line")
        self.assertEqual(self.make(style="auto")._style, "line")  # removed style -> Line

    def test_style_click_switches_logs_and_reports(self):
        import contextlib
        import io
        switched = []
        w = self.make(style="line", on_style=switched.append)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_style_click("stream")
        self.assertEqual(w._style, "stream")
        self.assertEqual(switched, ["stream"])
        self.assertIn("[style] subtitle style stream", out.getvalue())
        # clicking the already-active segment does nothing (no duplicate log)
        with contextlib.redirect_stdout(out):
            w._on_style_click("stream")
        self.assertEqual(switched, ["stream"])
        self.assertEqual(out.getvalue().count("[style] subtitle style stream"), 1)
        with contextlib.redirect_stdout(out):
            w._on_style_click("line")
        self.assertEqual(w._style, "line")
        self.assertEqual(switched, ["stream", "line"])
        self.assertIn("[style] subtitle style line", out.getvalue())
        with contextlib.redirect_stdout(out):
            w._on_style_click("klingon")
            w._on_style_click("auto")  # removed style is ignored too
        self.assertEqual(w._style, "line")
        self.assertEqual(switched, ["stream", "line"])

    def test_style_click_without_callback_is_harmless(self):
        import contextlib
        import io
        w = self.make(style="stream")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            w._on_style_click("line")  # must not raise
        self.assertEqual(w._style, "line")
        self.assertIsNone(w._on_style_cb)
        self.assertIn("[style] subtitle style line", out.getvalue())


class TogglePosFileTests(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        import tempfile
        from pathlib import Path
        import capture

        orig = capture.TOGGLE_FILE
        with tempfile.TemporaryDirectory() as tmp:
            capture.TOGGLE_FILE = Path(tmp) / "toggle.json"
            try:
                self.assertIsNone(capture.load_toggle_pos())
                self.assertIsNone(capture.load_rect_visible())
                capture.save_toggle_pos((1407, -62))
                self.assertEqual(capture.load_toggle_pos(), (1407, -62))
                self.assertIsNone(capture.load_rect_visible())
                capture.TOGGLE_FILE.write_text("{not json")
                self.assertIsNone(capture.load_toggle_pos())
                self.assertIsNone(capture.load_rect_visible())
            finally:
                capture.TOGGLE_FILE = orig

    def test_rect_visibility_is_saved_alongside_position(self):
        import tempfile
        from pathlib import Path
        import capture

        orig = capture.TOGGLE_FILE
        with tempfile.TemporaryDirectory() as tmp:
            capture.TOGGLE_FILE = Path(tmp) / "toggle.json"
            try:
                capture.save_rect_visible(False)  # no position yet
                self.assertFalse(capture.load_rect_visible())
                self.assertIsNone(capture.load_toggle_pos())
                capture.save_toggle_pos((1407, -86))
                self.assertEqual(capture.load_toggle_pos(), (1407, -86))
                self.assertFalse(capture.load_rect_visible())  # moving keeps the RECT state
                capture.save_rect_visible(True)
                self.assertTrue(capture.load_rect_visible())
                self.assertEqual(capture.load_toggle_pos(), (1407, -86))  # showing keeps the position
                capture.TOGGLE_FILE.write_text('{"rect": "yes"}')
                self.assertIsNone(capture.load_rect_visible())  # bad type -> default (shown)
            finally:
                capture.TOGGLE_FILE = orig


if __name__ == "__main__":
    unittest.main()
