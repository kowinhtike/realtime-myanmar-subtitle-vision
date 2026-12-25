#!/usr/bin/env python3
"""Persistent on-screen watcher frame.

A small borderless floating window that frames the region being captured.
The interior is filled with an almost invisible tint (6/255) so the whole
rectangle accepts the mouse: press anywhere inside it and drag to move the
frame. The 8 handles resize it.

    drag inside the rectangle     move the frame (across any monitors)
    drag a handle                 resize it
    click the floating COLOUR row cycle the subtitle colour preset (Auto / White / Yellow) live
    click GET on the COLOUR row   pick the subtitle colour from the screen with the eyedropper loupe
    click the floating STYLE row  switch the subtitle style: Line / Phrase (live, no restart)
    click the floating OCR row    switch the OCR engine: မြန်မာ (BurVision) / English (Apple Vision)
    click the floating READ pill  switch reading on/off (green = reading, amber = paused)
    click RECT on that pill       show/hide the rectangle overlay (hidden = fully invisible, clicks pass through)
    click Latest Subtitle on it   clear old / misread text and start fresh for the next subtitle
    drag the READ pill            move it anywhere on any monitor (position saved in toggle.json)
    Esc                           stop the program

The frame is vivid while the mouse cursor is on it and moving/dragging and
fades to a faint 0.25 opacity 3 seconds after the cursor stops moving on it
(or leaves). The RECT switch at the bottom of the floating pill hides the
rectangle completely (opacity 0, the window ignores mouse events, so clicks go
straight through to the video) and shows it again — capture keeps reading the
same region either way. The Latest Subtitle row at the bottom of the pill clears old /
misread text from the tank and speaker so the next subtitle starts fresh. The COLOUR row at
the very top sets which subtitle colour the Burmese OCR looks for: its left part cycles
Auto -> White -> Yellow, GET opens the macOS colour loupe (NSColorSampler) to click a
subtitle on screen and use that colour; the watcher prints "[color] subtitle colour ..." and
the control panel saves radio.json — no restart. The STYLE row below it switches the subtitle
style (Line | Phrase) live: the watcher prints "[style] subtitle style ..." and the control
panel saves radio.json — no restart. The OCR
row below it switches the OCR engine between မြန်မာ (BurVision) and English (Apple Vision):
the watcher prints "[ocr] engine ..." and the control panel saves the setting and restarts
the watcher with the other engine (keeping the READ state).
Dragging or resizing keeps the frame vivid.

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
    NSColorSpace,
    NSCursor,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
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
from Foundation import NSString

from panel_core import normalize_colour

BORDER = 3  # window edge -> captured region inset (px)
HANDLE = 9
MIN_SIZE = 24
DEFAULT_W = 900
DEFAULT_H = 160
ALPHA_BRIGHT = 0.95  # hover / just-moved: clearly visible
ALPHA_DIM = 0.25  # idle: barely-there outline over the video
ALPHA_HIDDEN = 0.0  # RECT switch off: fully invisible (and clicks pass through)
FADE_AFTER = 3.0  # seconds after the cursor stops moving on the frame -> 0.25
HOVER_PAD = 8.0  # extra px around the frame that still counts as hovering
BORDER_W = 2.0  # border line width
# Almost invisible interior tint: fully transparent pixels let the mouse pass through to
# the video, but the frame is moved by dragging INSIDE the rectangle, so the whole interior
# has to accept the mouse. 6/255 (~2.3%) is invisible over video and does not affect OCR.
FILL_ALPHA = 6.0 / 255.0

# Floating READ toggle button (a small pill next to the frame): click = READ on/off, drag = move.
# Top row: the subtitle colour row (cycle Auto / White / Yellow on the left, GET = eyedropper on
# the right). Below it: the subtitle style switch (Line / Phrase). Below that: the OCR engine
# switch (မြန်မာ / English). Below READ: a RECT switch (show/hide the rectangle overlay) and a
# "Latest Subtitle" row (clear old / misread text and start fresh).
TOGGLE_W = 116  # window width (px)
TOGGLE_COLOUR_H = 24  # top row: subtitle colour (preset cycle + GET eyedropper)
TOGGLE_STYLE_H = 24  # second row: subtitle style switch (Line | Phrase)
TOGGLE_OCR_H = 24  # third row: OCR engine switch (မြန်မာ | English)
TOGGLE_ROW_H = 38  # READ row: LED + READ + switch
TOGGLE_RECT_H = 24  # RECT row: RECT icon + label + small switch
TOGGLE_RESET_H = 24  # bottom row: bin icon + "Latest Subtitle"
TOGGLE_H = (TOGGLE_COLOUR_H + TOGGLE_STYLE_H + TOGGLE_OCR_H + TOGGLE_ROW_H + TOGGLE_RECT_H
            + TOGGLE_RESET_H)  # whole container height (158 px)
TOGGLE_RADIUS = 12.0  # container corner radius
TOGGLE_MARGIN = 24  # default gap from the screen's bottom-right corner
TOGGLE_DRAG_SLOP = 3.0  # px of pointer movement before a press counts as a drag (not a click)
TOGGLE_MIN_VISIBLE = 16  # px of the button that must stay on some display while dragging
TOGGLE_ON_RGB = (0.0, 0.90, 0.60)  # green = reading
TOGGLE_OFF_RGB = (1.0, 0.70, 0.33)  # amber = paused
RECT_ON_RGB = (0.0, 1.0, 0.55)  # same green as the frame border = rectangle shown
RESET_RGB = (1.0, 0.45, 0.50)  # soft red = Latest Subtitle (clears old text)
OCR_ACTIVE_RGB = (0.0, 0.90, 0.60)  # green = active OCR engine segment
OCR_TEXT_RGB = (0.016, 0.082, 0.055)  # dark text on the active segment (#04150e)
OCR_LABELS = (("burmese", "မြန်မာ"), ("english", "English"))  # left | right segment
STYLE_LABELS = (("line", "Line"), ("stream", "Phrase"))  # left | right
STYLE_ACTIVE_RGB = OCR_ACTIVE_RGB  # green = active subtitle style segment
STYLE_TEXT_RGB = OCR_TEXT_RGB
COLOUR_CYCLE = ("auto", "white", "yellow")  # left part of the COLOUR row cycles these presets
COLOUR_GET_W = 36.0  # GET (eyedropper) button width on the right of the COLOUR row
COLOUR_GET_RGB = (1.0, 0.82, 0.40)  # gold = GET (pick the subtitle colour from the screen)
COLOUR_GET_TEXT_RGB = (0.10, 0.07, 0.02)
COLOUR_SWATCH = {"auto": ("#ffffff", "#ffe000"), "white": ("#ffffff",), "yellow": ("#ffe000",)}


def next_colour(colour) -> str:
    """Next preset for the pill COLOUR row: auto -> white -> yellow -> auto (picked #hex -> auto)."""
    colour = normalize_colour(colour)
    if colour in COLOUR_CYCLE:
        return COLOUR_CYCLE[(COLOUR_CYCLE.index(colour) + 1) % len(COLOUR_CYCLE)]
    return "auto"


def _hex_to_rgb(colour: str) -> tuple[float, float, float]:
    """'#rrggbb' -> (r, g, b) floats 0..1 for NSColor."""
    return tuple(int(colour[i : i + 2], 16) / 255.0 for i in (1, 3, 5))


def _nscolor_to_hex(color) -> str | None:
    """NSColor from the screen loupe -> '#rrggbb' (sRGB); None when it cannot be read."""
    try:
        rgb = color.colorUsingColorSpace_(NSColorSpace.sRGBColorSpace())
        if rgb is None:
            rgb = color
        r = int(round(min(max(float(rgb.redComponent()), 0.0), 1.0) * 255.0))
        g = int(round(min(max(float(rgb.greenComponent()), 0.0), 1.0) * 255.0))
        b = int(round(min(max(float(rgb.blueComponent()), 0.0), 1.0) * 255.0))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return None


class _FrameWindow(NSWindow):
    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


class _KeepOnTop(NSObject):
    """Timer target: re-asserts the overlay windows above fullscreen Spaces.

    macOS can leave an auxiliary overlay behind after a fullscreen app exits
    and re-enters its Space; re-ordering the windows to the front every second
    brings them back on top. Windows are ordered in list order, so the last
    one (the READ toggle) stays above the frame.
    """

    def initWithWindows_(self, windows):
        self = objc.super(_KeepOnTop, self).init()
        if self is None:
            return None
        self._windows = list(windows)
        return self

    def initWithWindow_(self, window):
        return self.initWithWindows_([window])

    def tick_(self, timer):
        for window in self._windows:
            if window is None:
                continue
            try:
                window.setLevel_(NSScreenSaverWindowLevel)
                window.orderFrontRegardless()
            except Exception:
                pass


class _ReadSync(NSObject):
    """Timer target: keeps the READ button in sync with the gate state.

    The gate can also be changed from outside the button (stdin "read on" /
    "read off" from the web API or the Tk panel), so poll it a few times a second.
    Also polls the frame's eyedropper request (stdin "pick" from the panel's GET COLOUR
    button), so the colour loupe always opens on the main thread.
    """

    def initWithView_frame_(self, view, frame):
        self = objc.super(_ReadSync, self).init()
        if self is None:
            return None
        self._view = view
        self._frame = frame
        return self

    def initWithView_(self, view):
        return self.initWithView_frame_(view, None)

    def tick_(self, timer):
        view = self._view
        if view is None:
            return
        try:
            view.sync()
        except Exception:
            pass
        frame = self._frame
        if frame is not None:
            try:
                frame._poll_pick()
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


def _on_some_screen(x, y, w, h, margin=48):
    """True when the Cocoa-space rect (x, y, w, h) overlaps any display by at least `margin` px."""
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


def _screen_for_rect(x, y, w, h):
    """Cocoa-space frame (sx, sy, sw, sh) of the screen overlapping the rect most, or None."""
    best, best_area = None, 0.0
    try:
        for screen in NSScreen.screens():
            f = screen.frame()
            sx, sy, sw, sh = float(f.origin.x), float(f.origin.y), float(f.size.width), float(f.size.height)
            ix = min(x + w, sx + sw) - max(x, sx)
            iy = min(y + h, sy + sh) - max(y, sy)
            if ix > 0 and iy > 0 and ix * iy > best_area:
                best, best_area = (sx, sy, sw, sh), ix * iy
    except Exception:
        return None
    return best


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
        self.rect_enabled = True  # RECT switch on the floating pill: False = rectangle hidden
        self._dirty = False  # window moved/resized during this press
        return self

    def set_rect_enabled(self, on):
        """Show/hide the rectangle overlay (RECT switch on the floating pill)."""
        on = bool(on)
        self.rect_enabled = on
        if on:
            self.last_active = time.monotonic()
            self.alpha = ALPHA_BRIGHT  # comes back bright, then fades to the faint outline
        else:
            self.mode = None
            self.alpha = ALPHA_HIDDEN
        self.setNeedsDisplay_(True)

    def note_hover(self, inside, moved, now):
        """Vivid while moving/dragging on the frame; 0.25 after 3 s still or on leave; 0 when hidden."""
        if not self.rect_enabled:
            want = ALPHA_HIDDEN  # RECT switch off: stays invisible, clicks pass through
        elif inside and (moved or self.mode is not None):
            self.last_active = now
            want = ALPHA_BRIGHT
        elif self.mode is not None:
            want = ALPHA_BRIGHT  # dragging / resizing never dims
        elif inside and now - self.last_active <= FADE_AFTER:
            want = ALPHA_BRIGHT
        else:
            want = ALPHA_DIM  # idle / cursor left: faint outline so the frame can be found again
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
        if not self.rect_enabled:
            return  # rectangle hidden: the window ignores mouse events anyway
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


class ReadToggleView(NSView):
    """The floating container, six rows from top to bottom: subtitle colour (preset cycle + GET
    eyedropper), subtitle style switch (Line | Phrase), OCR engine switch (မြန်မာ | English),
    READ on/off, RECT show/hide, and "Latest Subtitle" (clear old / misread text and start fresh).

    Click the left part of the COLOUR row to cycle the subtitle colour preset (Auto -> White ->
    Yellow), GET on its right to open the eyedropper loupe and pick a subtitle colour on screen;
    click the style row to switch the subtitle style live (line / stream);
    click the OCR row to switch the OCR engine between မြန်မာ (BurVision) and English (Apple Vision);
    click the READ row to switch reading on/off (green = reading, amber = paused);
    click the RECT row to show/hide the rectangle overlay (green = shown, grey = hidden);
    click the Latest Subtitle row to wipe old / misread text from the tank and speaker;
    drag anywhere on the container to move it. The view never fades — it stays visible
    so colour, style, OCR, READ, the rectangle and Latest Subtitle can always be used.
    """

    def initWithFrame_(self, frame):
        self = objc.super(ReadToggleView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.on = False  # READ state (green when True)
        self.rect_on = True  # rectangle overlay shown (green when True)
        self.ocr = "burmese"  # active OCR engine: "burmese" | "english"
        self.style = "line"  # active subtitle style: "line" | "stream"
        self.colour = "auto"  # subtitle colour: "auto" | "white" | "yellow" | "#rrggbb"
        self.read_state = None  # callable() -> bool, polled by sync()
        self.style_state = None  # callable() -> str, polled by sync()
        self.colour_state = None  # callable() -> str, polled by sync()
        self.on_toggle = None  # callback() on a click on the READ row
        self.on_rect_toggle = None  # callback() on a click on the RECT row
        self.on_reset = None  # callback() on a click on the "Latest Subtitle" row
        self.on_ocr = None  # callback(mode) on a click on the OCR row ("burmese" | "english")
        self.on_style = None  # callback(style) on a click on the STYLE row ("line" | "stream")
        self.on_colour = None  # callback(colour) on a click on the COLOUR row preset part
        self.on_colour_pick = None  # callback() on a click on GET (eyedropper) on the COLOUR row
        self.on_change = None  # callback() after the container was dragged to a new place
        self.on_escape = None  # callback() on Esc
        self.mode = None  # "press" while the mouse is down on the button
        self._row = "read"  # row where the press started: "colour" | "style" | "ocr" | "read" | "rect" | "reset"
        self._ocr_pick = "burmese"  # segment clicked on the OCR row
        self._style_pick = "line"  # segment clicked on the STYLE row
        self._colour_pick = "cycle"  # part clicked on the COLOUR row: "cycle" | "pick"
        self.grab = (0.0, 0.0)  # last mouse position in screen coords (Cocoa)
        self._press = (0.0, 0.0)  # where the press started
        self._dirty = False  # the button was dragged during this press
        return self

    # ---- state ------------------------------------------------------------
    def set_on(self, on):
        on = bool(on)
        if on != self.on:
            self.on = on
            self.setNeedsDisplay_(True)

    def set_rect_on(self, on):
        on = bool(on)
        if on != self.rect_on:
            self.rect_on = on
            self.setNeedsDisplay_(True)

    def set_ocr(self, mode):
        mode = "english" if str(mode) == "english" else "burmese"
        if mode != self.ocr:
            self.ocr = mode
            self.setNeedsDisplay_(True)

    def set_style(self, style):
        style = str(style or "").strip().lower()
        if style not in ("line", "stream"):
            style = "line"
        if style != self.style:
            self.style = style
            self.setNeedsDisplay_(True)

    def set_colour(self, colour):
        colour = normalize_colour(colour)
        if colour != self.colour:
            self.colour = colour
            self.setNeedsDisplay_(True)

    def sync(self):
        """Update the look from the gate / style / colour state (all can change via stdin too)."""
        if self.read_state is not None:
            self.set_on(bool(self.read_state()))
        if self.style_state is not None:
            try:
                self.set_style(self.style_state())
            except Exception:
                pass
        if self.colour_state is not None:
            try:
                self.set_colour(self.colour_state())
            except Exception:
                pass

    # ---- mouse / keys -----------------------------------------------------
    def acceptsFirstResponder(self):
        return True

    def acceptsFirstMouse_(self, event):
        return True  # a click works even while another app (e.g. the video player) is active

    def mouseDown_(self, event):
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        # rows from the bottom: Latest Subtitle (0..24), RECT (24..48), READ (48..86),
        # OCR (86..110), STYLE (110..134), COLOUR (134..158)
        y = float(point.y)
        rect_top = float(TOGGLE_RESET_H + TOGGLE_RECT_H)
        read_top = rect_top + TOGGLE_ROW_H
        ocr_top = read_top + TOGGLE_OCR_H
        style_top = ocr_top + TOGGLE_STYLE_H
        if y < float(TOGGLE_RESET_H):
            self._row = "reset"
        elif y < rect_top:
            self._row = "rect"
        elif y < read_top:
            self._row = "read"
        elif y < ocr_top:
            self._row = "ocr"
            # left half = မြန်မာ (BurVision), right half = English (Apple Vision)
            self._ocr_pick = "burmese" if float(point.x) < float(TOGGLE_W) / 2.0 else "english"
        elif y < style_top:
            self._row = "style"
            # halves: Line | Phrase
            segment = float(TOGGLE_W) / float(len(STYLE_LABELS))
            idx = int(float(point.x) / segment)
            idx = min(max(idx, 0), len(STYLE_LABELS) - 1)
            self._style_pick = STYLE_LABELS[idx][0]
        else:
            self._row = "colour"
            # left part cycles the preset (Auto -> White -> Yellow); GET on the right = eyedropper
            self._colour_pick = "pick" if float(point.x) >= float(TOGGLE_W) - 10.0 - COLOUR_GET_W - 2.0 else "cycle"
        screen = self.window().convertPointToScreen_(event.locationInWindow())
        self.grab = (float(screen.x), float(screen.y))
        self._press = self.grab
        self.mode = "press"
        self._dirty = False

    def mouseDragged_(self, event):
        if self.mode is None:
            return
        screen = self.window().convertPointToScreen_(event.locationInWindow())
        sx, sy = float(screen.x), float(screen.y)
        if not self._dirty:
            # a click toggles; only movement past the slop turns the press into a drag
            if abs(sx - self._press[0]) < TOGGLE_DRAG_SLOP and abs(sy - self._press[1]) < TOGGLE_DRAG_SLOP:
                return
            self._dirty = True
            self.grab = self._press
            try:
                NSCursor.closedHandCursor().set()
            except Exception:
                pass
        dx, dy = sx - self.grab[0], sy - self.grab[1]
        self.grab = (sx, sy)
        window = self.window()
        f = window.frame()
        x0, y0 = float(f.origin.x), float(f.origin.y)
        w, h = float(f.size.width), float(f.size.height)
        if _on_some_screen(x0 + dx, y0 + dy, w, h, TOGGLE_MIN_VISIBLE):
            window.setFrame_display_(NSMakeRect(x0 + dx, y0 + dy, w, h), True)

    def mouseUp_(self, event):
        mode, dirty = self.mode, self._dirty
        row = self._row
        self.mode = None
        self._dirty = False
        if mode is None:
            return
        if dirty:
            try:
                NSCursor.arrowCursor().set()
            except Exception:
                pass
            if self.on_change is not None:
                self.on_change()
        elif row == "ocr":
            pick = self._ocr_pick
            if self.on_ocr is not None:
                self.on_ocr(pick)
            else:
                self.set_ocr(pick)
        elif row == "style":
            pick = self._style_pick
            if self.on_style is not None:
                self.on_style(pick)
            else:
                self.set_style(pick)
        elif row == "colour":
            if self._colour_pick == "pick":
                if self.on_colour_pick is not None:
                    self.on_colour_pick()
            else:
                nxt = next_colour(self.colour)
                self.set_colour(nxt)  # optimistic: repeated clicks keep cycling even before sync
                if self.on_colour is not None:
                    self.on_colour(nxt)
        elif row == "reset":
            if self.on_reset is not None:
                self.on_reset()
        elif row == "rect":
            if self.on_rect_toggle is not None:
                self.on_rect_toggle()
            else:
                self.set_rect_on(not self.rect_on)
        else:
            if self.on_toggle is not None:
                self.on_toggle()
            else:
                self.set_on(not self.on)
            self.sync()

    def keyDown_(self, event):
        if event.keyCode() == 53 and self.on_escape is not None:  # Esc
            self.on_escape()

    # ---- drawing ----------------------------------------------------------
    def drawRect_(self, rect):
        w = float(self.bounds().size.width)
        h = float(self.bounds().size.height)
        on = bool(self.on)
        rect_on = bool(self.rect_on)
        ar, ag, ab = TOGGLE_ON_RGB if on else TOGGLE_OFF_RGB
        radius = float(TOGGLE_RADIUS)

        # container background + coloured border (accent = READ state)
        NSColor.colorWithCalibratedRed_green_blue_alpha_(0.07, 0.095, 0.135, 0.94).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(0.5, 0.5, w - 1.0, h - 1.0), radius, radius
        ).fill()
        NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 0.85).set()
        border = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(0.75, 0.75, w - 1.5, h - 1.5), radius, radius
        )
        border.setLineWidth_(1.5)
        border.stroke()

        # hairlines between COLOUR (top), STYLE, OCR, READ, RECT and Latest Subtitle (bottom)
        NSColor.colorWithCalibratedWhite_alpha_(1.0, 0.10).set()
        read_bottom = float(TOGGLE_RESET_H + TOGGLE_RECT_H)
        ocr_bottom = float(TOGGLE_RESET_H + TOGGLE_RECT_H + TOGGLE_ROW_H)
        style_bottom = ocr_bottom + TOGGLE_OCR_H
        colour_bottom = style_bottom + TOGGLE_STYLE_H
        NSBezierPath.fillRect_(NSMakeRect(10.0, colour_bottom - 0.5, w - 20.0, 1.0))
        NSBezierPath.fillRect_(NSMakeRect(10.0, style_bottom - 0.5, w - 20.0, 1.0))
        NSBezierPath.fillRect_(NSMakeRect(10.0, ocr_bottom - 0.5, w - 20.0, 1.0))
        NSBezierPath.fillRect_(NSMakeRect(10.0, read_bottom - 0.5, w - 20.0, 1.0))
        NSBezierPath.fillRect_(NSMakeRect(10.0, float(TOGGLE_RESET_H) - 0.5, w - 20.0, 1.0))

        # ---- READ row: LED + "READ" + switch ----
        ry = read_bottom
        NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 1.0).set()
        NSBezierPath.bezierPathWithOvalInRect_(
            NSMakeRect(13.0, ry + (TOGGLE_ROW_H - 8.0) / 2.0, 8.0, 8.0)
        ).fill()
        try:
            attrs = {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(12.0),
                NSForegroundColorAttributeName: NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 1.0),
            }
            label = NSString.stringWithString_("READ")
            size = label.sizeWithAttributes_(attrs)
            label.drawAtPoint_withAttributes_(
                NSMakePoint(27.0, ry + (TOGGLE_ROW_H - float(size.height)) / 2.0), attrs
            )
        except Exception:
            pass
        track_x, track_y, track_w, track_h = w - 12.0 - 34.0, ry + (TOGGLE_ROW_H - 20.0) / 2.0, 34.0, 20.0
        if on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 0.28).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.32, 0.75).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(track_x, track_y, track_w, track_h), track_h / 2.0, track_h / 2.0
        ).fill()
        NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 0.7).set()
        track = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(track_x + 0.6, track_y + 0.6, track_w - 1.2, track_h - 1.2),
            (track_h - 1.2) / 2.0, (track_h - 1.2) / 2.0
        )
        track.setLineWidth_(1.2)
        track.stroke()
        if on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(ar, ag, ab, 1.0).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.62, 1.0).set()
        knob_x = track_x + 2.0 + (14.0 if on else 0.0)
        NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(knob_x, track_y + 2.0, 16.0, 16.0)).fill()

        # ---- RECT row (middle): rectangle icon + "RECT" + small switch ----
        ry2 = float(TOGGLE_RESET_H)
        rr, rg, rb = RECT_ON_RGB
        if rect_on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(rr, rg, rb, 1.0).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.55, 0.9).set()
        icon = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(12.0, ry2 + (TOGGLE_RECT_H - 8.0) / 2.0, 12.0, 8.0), 2.0, 2.0
        )
        icon.setLineWidth_(1.2)
        icon.stroke()
        try:
            attrs2 = {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.5),
                NSForegroundColorAttributeName: (
                    NSColor.colorWithCalibratedRed_green_blue_alpha_(rr, rg, rb, 1.0)
                    if rect_on
                    else NSColor.colorWithCalibratedWhite_alpha_(0.62, 1.0)
                ),
            }
            label2 = NSString.stringWithString_("RECT")
            size2 = label2.sizeWithAttributes_(attrs2)
            label2.drawAtPoint_withAttributes_(
                NSMakePoint(29.0, ry2 + (TOGGLE_RECT_H - float(size2.height)) / 2.0), attrs2
            )
        except Exception:
            pass
        rtx, rty, rtw, rth = w - 12.0 - 26.0, ry2 + (TOGGLE_RECT_H - 14.0) / 2.0, 26.0, 14.0
        if rect_on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(rr, rg, rb, 0.28).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.32, 0.75).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(rtx, rty, rtw, rth), rth / 2.0, rth / 2.0
        ).fill()
        if rect_on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(rr, rg, rb, 0.7).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.45, 0.9).set()
        rtrack = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(rtx + 0.5, rty + 0.5, rtw - 1.0, rth - 1.0), (rth - 1.0) / 2.0, (rth - 1.0) / 2.0
        )
        rtrack.setLineWidth_(1.0)
        rtrack.stroke()
        if rect_on:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(rr, rg, rb, 1.0).set()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.62, 1.0).set()
        rknob_x = rtx + 1.0 + (10.0 if rect_on else 0.0)
        NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(rknob_x, rty + 1.0, 12.0, 12.0)).fill()

        # ---- Latest Subtitle row (bottom): bin icon + label (click = clear old / misread text) ----
        cr, cg, cb = RESET_RGB
        NSColor.colorWithCalibratedRed_green_blue_alpha_(cr, cg, cb, 1.0).set()
        NSBezierPath.fillRect_(NSMakeRect(11.0, 15.4, 13.0, 1.6))  # bin lid
        NSBezierPath.fillRect_(NSMakeRect(12.6, 7.0, 9.8, 7.6))  # bin body
        try:
            attrs3 = {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.5),
                NSForegroundColorAttributeName: NSColor.colorWithCalibratedRed_green_blue_alpha_(cr, cg, cb, 1.0),
            }
            label3 = NSString.stringWithString_("Latest Subtitle")
            size3 = label3.sizeWithAttributes_(attrs3)
            label3.drawAtPoint_withAttributes_(
                NSMakePoint(29.0, (TOGGLE_RESET_H - float(size3.height)) / 2.0), attrs3
            )
        except Exception:
            pass

        # ---- OCR row (top): segmented switch "မြန်မာ" | "English" ----
        ocr = "english" if str(self.ocr) == "english" else "burmese"
        seg_x, seg_w, seg_h = 10.0, w - 20.0, 18.0
        seg_y = ocr_bottom + (TOGGLE_OCR_H - seg_h) / 2.0
        half = seg_w / 2.0
        NSColor.colorWithCalibratedWhite_alpha_(0.18, 0.9).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(seg_x, seg_y, seg_w, seg_h), seg_h / 2.0, seg_h / 2.0
        ).fill()
        active_x = seg_x + (half if ocr == "english" else 0.0)
        orr, org, orb = OCR_ACTIVE_RGB
        NSColor.colorWithCalibratedRed_green_blue_alpha_(orr, org, orb, 0.88).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(active_x + 1.5, seg_y + 1.5, half - 3.0, seg_h - 3.0),
            (seg_h - 3.0) / 2.0, (seg_h - 3.0) / 2.0
        ).fill()
        for i, (key, text) in enumerate(OCR_LABELS):
            try:
                attrs4 = {
                    NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.5),
                    NSForegroundColorAttributeName: (
                        NSColor.colorWithCalibratedRed_green_blue_alpha_(OCR_TEXT_RGB[0], OCR_TEXT_RGB[1],
                                                                         OCR_TEXT_RGB[2], 1.0)
                        if key == ocr
                        else NSColor.colorWithCalibratedWhite_alpha_(0.62, 1.0)
                    ),
                }
                label4 = NSString.stringWithString_(text)
                size4 = label4.sizeWithAttributes_(attrs4)
                label4.drawAtPoint_withAttributes_(
                    NSMakePoint(seg_x + half * i + (half - float(size4.width)) / 2.0,
                                ocr_bottom + (TOGGLE_OCR_H - float(size4.height)) / 2.0),
                    attrs4,
                )
            except Exception:
                pass

        # ---- STYLE row (top): segmented switch "Line" | "Phrase" ----
        style = str(self.style) if str(self.style) in ("line", "stream") else "line"
        st_x, st_w, st_h = 10.0, w - 20.0, 18.0
        st_y = style_bottom + (TOGGLE_STYLE_H - st_h) / 2.0
        segment = st_w / float(len(STYLE_LABELS))
        NSColor.colorWithCalibratedWhite_alpha_(0.18, 0.9).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(st_x, st_y, st_w, st_h), st_h / 2.0, st_h / 2.0
        ).fill()
        active_idx = [key for key, _ in STYLE_LABELS].index(style)
        srr, srg, srb = STYLE_ACTIVE_RGB
        NSColor.colorWithCalibratedRed_green_blue_alpha_(srr, srg, srb, 0.88).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(st_x + segment * active_idx + 1.5, st_y + 1.5, segment - 3.0, st_h - 3.0),
            (st_h - 3.0) / 2.0, (st_h - 3.0) / 2.0
        ).fill()
        for i, (key, text) in enumerate(STYLE_LABELS):
            try:
                attrs5 = {
                    NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.5),
                    NSForegroundColorAttributeName: (
                        NSColor.colorWithCalibratedRed_green_blue_alpha_(STYLE_TEXT_RGB[0], STYLE_TEXT_RGB[1],
                                                                         STYLE_TEXT_RGB[2], 1.0)
                        if key == style
                        else NSColor.colorWithCalibratedWhite_alpha_(0.62, 1.0)
                    ),
                }
                label5 = NSString.stringWithString_(text)
                size5 = label5.sizeWithAttributes_(attrs5)
                label5.drawAtPoint_withAttributes_(
                    NSMakePoint(st_x + segment * i + (segment - float(size5.width)) / 2.0,
                                style_bottom + (TOGGLE_STYLE_H - float(size5.height)) / 2.0),
                    attrs5,
                )
            except Exception:
                pass

        # ---- COLOUR row (top): swatch dots + value (click = cycle preset) + GET (eyedropper) ----
        col = normalize_colour(self.colour)
        cy = colour_bottom + (TOGGLE_COLOUR_H - 18.0) / 2.0
        NSColor.colorWithCalibratedWhite_alpha_(0.18, 0.9).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(10.0, cy, w - 20.0, 18.0), 9.0, 9.0
        ).fill()
        dots = COLOUR_SWATCH.get(col, (col,))
        for i, hexv in enumerate(dots):
            dr, dg, db = _hex_to_rgb(hexv)
            NSColor.colorWithCalibratedRed_green_blue_alpha_(dr, dg, db, 1.0).set()
            NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(15.0 + i * 7.0, cy + 5.0, 8.0, 8.0)).fill()
        value_text = {"auto": "Auto", "white": "White", "yellow": "Yellow"}.get(col, col)
        try:
            attrs6 = {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.0 if value_text in ("Auto", "White", "Yellow")
                                                                  else 7.5),
                NSForegroundColorAttributeName: NSColor.colorWithCalibratedWhite_alpha_(0.82, 1.0),
            }
            label6 = NSString.stringWithString_(value_text)
            size6 = label6.sizeWithAttributes_(attrs6)
            label6.drawAtPoint_withAttributes_(
                NSMakePoint(35.0, colour_bottom + (TOGGLE_COLOUR_H - float(size6.height)) / 2.0), attrs6
            )
        except Exception:
            pass
        gx = w - 10.0 - COLOUR_GET_W
        gr, gg, gb = COLOUR_GET_RGB
        NSColor.colorWithCalibratedRed_green_blue_alpha_(gr, gg, gb, 0.92).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(gx, cy + 1.5, COLOUR_GET_W, 15.0), 7.5, 7.5
        ).fill()
        try:
            tr, tg, tb = COLOUR_GET_TEXT_RGB
            attrs7 = {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(8.0),
                NSForegroundColorAttributeName: NSColor.colorWithCalibratedRed_green_blue_alpha_(tr, tg, tb, 1.0),
            }
            label7 = NSString.stringWithString_("GET")
            size7 = label7.sizeWithAttributes_(attrs7)
            label7.drawAtPoint_withAttributes_(
                NSMakePoint(gx + (COLOUR_GET_W - float(size7.width)) / 2.0,
                            colour_bottom + (TOGGLE_COLOUR_H - float(size7.height)) / 2.0),
                attrs7,
            )
        except Exception:
            pass


class WatcherFrame:
    """Owns the floating frame window; run() blocks on the AppKit event loop."""

    def __init__(self, monitor: dict, main_height: float, initial: tuple[int, int, int, int] | None = None, on_change=None,
                 toggle_pos: tuple[int, int] | None = None, on_toggle=None, read_state=None, on_toggle_move=None,
                 rect_visible=None, on_rect_toggle=None, on_reset=None, ocr=None, on_ocr=None,
                 style=None, on_style=None, style_state=None,
                 colour=None, on_colour=None, colour_state=None, pick_request=None):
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
        # floating READ button: saved top-left position (global top-left px), click callback,
        # gate-state getter, position-saved callback
        self._toggle_pos = tuple(int(v) for v in toggle_pos) if toggle_pos is not None else None
        self._on_toggle_cb = on_toggle
        self._read_state = read_state
        self._on_toggle_move_cb = on_toggle_move
        # rectangle overlay shown/hidden by the RECT switch (None -> shown)
        self._rect_visible = True if rect_visible is None else bool(rect_visible)
        self._on_rect_toggle_cb = on_rect_toggle
        self._on_reset_cb = on_reset  # "Latest Subtitle": clear old / misread text
        # OCR engine switch row: current mode ("burmese" | "english") + change callback
        self._ocr = "english" if str(ocr) == "english" else "burmese"
        self._on_ocr_cb = on_ocr
        # subtitle style row (top): current style ("line" | "stream"), change callback,
        # getter polled by the view (a panel / stdin change keeps the pill in sync)
        self._style = str(style) if str(style) in ("line", "stream") else "line"
        self._on_style_cb = on_style
        self._style_state = style_state
        # COLOUR row (top): current subtitle colour, change callback, getter polled by the view,
        # and the eyedropper request event set by stdin "pick" (polled on the main thread)
        self._colour = normalize_colour(colour)
        self._on_colour_cb = on_colour
        self._colour_state = colour_state
        self._pick_request = pick_request
        self._sampler = None  # NSColorSampler while the loupe is open
        self._sampling = False
        self._toggle_window = None
        self._toggle_view = None
        self._toggle_keeper = None
        self._sync = None
        self._sync_timer = None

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

        # ---- floating READ button ----------------------------------------
        toggle_view = ReadToggleView.alloc().initWithFrame_(NSMakeRect(0, 0, TOGGLE_W, TOGGLE_H))
        toggle_view.on_toggle = self._on_toggle_click
        toggle_view.on_rect_toggle = self._on_rect_click
        toggle_view.on_reset = self._on_reset_click
        toggle_view.on_ocr = self._on_ocr_click
        toggle_view.on_style = self._on_style_click
        toggle_view.on_colour = self._on_colour_click
        toggle_view.on_colour_pick = self._on_colour_pick
        toggle_view.on_change = self._on_toggle_moved
        toggle_view.on_escape = self.stop
        toggle_view.read_state = self._read_state
        toggle_view.style_state = self._style_state
        toggle_view.colour_state = self._colour_state
        if self._read_state is not None:
            toggle_view.on = bool(self._read_state())
        toggle_view.rect_on = self._rect_visible
        toggle_view.ocr = self._ocr
        toggle_view.style = self._style
        toggle_view.colour = self._colour
        tx, ty = self._toggle_origin(win_x, win_y, win_w, win_h)
        toggle_window = _FrameWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(tx, ty, TOGGLE_W, TOGGLE_H),
            NSWindowStyleMaskBorderless,
            NSBackingStoreBuffered,
            False,
        )
        toggle_window.setLevel_(NSScreenSaverWindowLevel)
        toggle_window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        toggle_window.setHidesOnDeactivate_(False)
        toggle_window.setCanHide_(False)
        toggle_window.setOpaque_(False)
        toggle_window.setBackgroundColor_(NSColor.clearColor())
        toggle_window.setHasShadow_(False)
        toggle_window.setReleasedWhenClosed_(False)
        toggle_window.setContentView_(toggle_view)
        toggle_window.orderFrontRegardless()
        self._toggle_window = toggle_window
        self._toggle_view = toggle_view
        if not self._rect_visible:
            # saved as hidden: start with the rectangle invisible and click-through
            view.set_rect_enabled(False)
            try:
                window.setIgnoresMouseEvents_(True)
            except Exception:
                pass

        # keep both windows on top across Space / fullscreen transitions (toggle above the frame)
        keeper = _KeepOnTop.alloc().initWithWindows_([window, toggle_window])
        self._keeper = keeper
        self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.8, keeper, "tick:", None, True
        )
        # hover brighten / 3 s idle fade (frame only)
        hover = _HoverFade.alloc().initWithWindow_view_(window, view)
        self._hover = hover
        self._hover_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.1, hover, "tick:", None, True
        )
        # keep the READ button colour in sync with the gate (it can change via stdin too)
        # and poll the eyedropper request (stdin "pick") on the main thread
        sync = _ReadSync.alloc().initWithView_frame_(toggle_view, self)
        self._sync = sync
        self._sync_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.12, sync, "tick:", None, True
        )
        print(f"  [ocr] engine {self._ocr}", flush=True)
        app.run()
        for timer in (self._timer, self._hover_timer, self._sync_timer):
            if timer is not None:
                try:
                    timer.invalidate()
                except Exception:
                    pass
        self._timer = None
        self._hover_timer = None
        self._sync_timer = None
        try:
            toggle_window.orderOut_(None)
        except Exception:
            pass
        window.orderOut_(None)

    def _toggle_origin(self, frame_x, frame_y, frame_w, frame_h):
        """Cocoa bottom-left origin for the READ button: saved place if still on screen,
        otherwise the bottom-right corner of the screen the frame is on."""
        if self._toggle_pos is not None:
            px, ptop = self._toggle_pos
            cy = self.main_height - (ptop + TOGGLE_H)
            if _on_some_screen(px, cy, TOGGLE_W, TOGGLE_H, TOGGLE_MIN_VISIBLE):
                return float(px), float(cy)
        screen = _screen_for_rect(frame_x, frame_y, frame_w, frame_h)
        if screen is None:
            left, top, width, height = self._monitor_rect
            screen = (float(left), self.main_height - float(top + height), float(width), float(height))
        sx, sy, sw, sh = screen
        return sx + sw - TOGGLE_W - TOGGLE_MARGIN, sy + TOGGLE_MARGIN

    def _apply_rect_visible(self, on):
        """Show or hide the rectangle overlay (RECT switch). Hidden = invisible + click-through."""
        self._rect_visible = bool(on)
        view, window = self._view, self._window
        if view is not None:
            try:
                view.set_rect_enabled(self._rect_visible)
            except Exception:
                pass
        if window is not None:
            try:
                window.setIgnoresMouseEvents_(not self._rect_visible)
            except Exception:
                pass
        if self._toggle_view is not None:
            try:
                self._toggle_view.set_rect_on(self._rect_visible)
            except Exception:
                pass

    def _on_rect_click(self):
        """RECT switch click: flip rectangle visibility, log it and persist it."""
        on = not self._rect_visible
        self._apply_rect_visible(on)
        print(f"  [rect] rectangle {'shown' if on else 'hidden'}", flush=True)
        if self._on_rect_toggle_cb is not None:
            try:
                self._on_rect_toggle_cb(on)
            except Exception:
                pass

    def _on_reset_click(self):
        """Latest Subtitle click: clear old / misread text (the callback logs and clears)."""
        if self._on_reset_cb is not None:
            try:
                self._on_reset_cb()
            except Exception:
                pass

    def _on_ocr_click(self, mode):
        """OCR row click: switch between the Burmese (BurVision) and English (Apple Vision) engines.

        Prints "[ocr] engine ..." — the control panel saves the setting and restarts the
        watcher with the other engine (keeping the READ state).
        """
        mode = "english" if str(mode) == "english" else "burmese"
        if mode == self._ocr:
            return
        self._ocr = mode
        if self._toggle_view is not None:
            try:
                self._toggle_view.set_ocr(mode)
            except Exception:
                pass
        print(f"  [ocr] engine {mode}", flush=True)
        if self._on_ocr_cb is not None:
            try:
                self._on_ocr_cb(mode)
            except Exception:
                pass

    def _on_style_click(self, style):
        """STYLE row click: switch the subtitle style live (line / stream).

        No restart: the callback calls TextTank.set_style() (queue + repeat memory kept, READ
        unchanged). Prints "[style] subtitle style ..." so the control panel saves radio.json.
        """
        style = str(style or "").strip().lower()
        if style not in ("line", "stream"):
            return
        if style == self._style:
            return
        self._style = style
        if self._toggle_view is not None:
            try:
                self._toggle_view.set_style(style)
            except Exception:
                pass
        print(f"  [style] subtitle style {style}", flush=True)
        if self._on_style_cb is not None:
            try:
                self._on_style_cb(style)
            except Exception:
                pass

    def _set_colour_live(self, colour):
        """Apply a new subtitle colour live (preset cycle or eyedropper) and log it."""
        colour = normalize_colour(colour)
        self._colour = colour
        if self._toggle_view is not None:
            try:
                self._toggle_view.set_colour(colour)
            except Exception:
                pass
        print(f"  [color] subtitle colour {colour}", flush=True)
        if self._on_colour_cb is not None:
            try:
                self._on_colour_cb(colour)
            except Exception:
                pass

    def _on_colour_click(self, colour):
        """COLOUR row (left part) click: cycle the subtitle colour preset live (Auto/White/Yellow).

        No restart: the next OCR frame uses the new glyph mask (tank queue, repeat memory and
        READ state kept). Prints "[color] subtitle colour ..." so the control panel saves radio.json.
        """
        colour = normalize_colour(colour)
        if colour == self._colour:
            return
        self._set_colour_live(colour)

    def _on_colour_pick(self):
        """COLOUR row GET click: open the macOS colour loupe (NSColorSampler) to pick a subtitle."""
        self._show_sampler()

    def _poll_pick(self):
        """Main-thread poll: stdin "pick" (panel Get colour button) opens the eyedropper."""
        req = self._pick_request
        if req is not None and req.is_set():
            req.clear()
            self._show_sampler()

    def _show_sampler(self):
        """Show the system eyedropper loupe; the clicked pixel colour becomes the subtitle colour."""
        if self._sampling:
            return
        try:
            from AppKit import NSColorSampler
        except Exception as exc:
            print(f"  [color] eyedropper unavailable: {exc}", flush=True)
            return
        self._sampling = True
        try:
            sampler = NSColorSampler.alloc().init()
        except Exception as exc:
            self._sampling = False
            print(f"  [color] eyedropper failed: {exc}", flush=True)
            return
        self._sampler = sampler  # keep a reference while the loupe is open

        def _picked(color):
            self._sampling = False
            self._sampler = None
            if color is None:
                print("  [color] pick cancelled", flush=True)
                return
            picked = _nscolor_to_hex(color)
            if picked is None:
                print("  [color] pick failed: unreadable colour", flush=True)
                return
            self._set_colour_live(picked)

        try:
            sampler.showSamplerWithSelectionHandler_(_picked)
        except Exception as exc:
            self._sampling = False
            self._sampler = None
            print(f"  [color] eyedropper failed: {exc}", flush=True)

    def _on_toggle_click(self):
        if self._on_toggle_cb is not None:
            try:
                self._on_toggle_cb()
            except Exception:
                pass
        if self._toggle_view is not None:
            try:
                self._toggle_view.sync()
            except Exception:
                pass

    def _on_toggle_moved(self):
        window = self._toggle_window
        if window is None:
            return
        frame = window.frame()
        x = int(round(float(frame.origin.x)))
        top = int(round(self.main_height - (float(frame.origin.y) + float(frame.size.height))))
        with self._lock:
            self._toggle_pos = (x, top)
        print(f"  [toggle] READ button moved -> x={x} y={top}", flush=True)
        if self._on_toggle_move_cb is not None:
            try:
                self._on_toggle_move_cb((x, top))
            except Exception:
                pass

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
        for attr in ("_timer", "_hover_timer", "_sync_timer"):
            timer = getattr(self, attr)
            if timer is not None:
                try:
                    timer.invalidate()
                except Exception:
                    pass
                setattr(self, attr, None)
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
