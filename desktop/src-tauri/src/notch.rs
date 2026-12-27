//! The notch: a small black shape at the top of the screen, around the camera on a Mac that has one there, that shows
//! what Propelo is doing, when it needs the person, and that it is listening. It never takes the keyboard away from the
//! app the person is in. The page inside it (index.html?notch=1) decides how big it is; this file puts it in its place.
//!
//! The idea of using that space is NotchNook's and HeyClicky's. No code of theirs, or of the open source notch apps
//! (which are GPL), is used here.

use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};
use tauri::{AppHandle, Emitter, Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

pub const NAME: &str = "notch";

/// Whether the page has it open. Only then is Escape looked at, and only whether that one key is down.
pub static OPEN: AtomicBool = AtomicBool::new(false);
/// Whether the pointer was on it the last time anybody looked.
static ON: AtomicBool = AtomicBool::new(false);
/// How big the page last asked it to be, for when it moves to another screen.
static SIZE: Mutex<(f64, f64)> = Mutex::new((0.0, 0.0));

/// The space around the camera, in points. On any other screen: no notch, and a small tab is drawn instead.
#[derive(Clone, Copy, PartialEq, Debug, Default)]
pub struct Housing {
    pub real: bool,
    pub width: f64,
    pub height: f64,
}

impl Housing {
    pub fn doc(self) -> Value {
        json!({ "real": self.real, "width": self.width, "height": self.height })
    }
}

/// From what the system says about a screen: how far down the camera reaches, and how much of the top edge is free on each side of it.
#[cfg(any(target_os = "macos", test))]
fn housing(screen_width: f64, inset: f64, left: f64, right: f64) -> Housing {
    let width = screen_width - left - right;
    if inset > 0.0 && left > 0.0 && right > 0.0 && width > 40.0 && width < screen_width / 2.0 {
        Housing { real: true, width, height: inset }
    } else {
        Housing::default()
    }
}

#[cfg(target_os = "macos")]
mod place {
    use super::{housing, Housing};
    use objc2::rc::Retained;
    use objc2::runtime::NSObjectProtocol;
    use objc2::{sel, MainThreadMarker};
    use objc2_app_kit::{NSEvent, NSScreen, NSWindow, NSWindowCollectionBehavior};
    use objc2_foundation::{NSPoint, NSRect, NSSize};
    use std::sync::Mutex;
    use tauri::WebviewWindow;

    /// The corner of the screen it was called to by the pointer. Until then: the one with a camera, or with the menu bar.
    static CALLED: Mutex<Option<(f64, f64)>> = Mutex::new(None);
    #[link(name = "ApplicationServices", kind = "framework")]
    extern "C" {
        fn CGEventSourceKeyState(state: i32, key: u16) -> bool;
    }

    pub fn escape() -> bool {
        // SAFETY: takes two numbers and returns whether that one key is down. It keeps nothing.
        unsafe { CGEventSourceKeyState(0, 53) }
    }

    pub fn pointer() -> (f64, f64) {
        let p = NSEvent::mouseLocation();
        (p.x, p.y)
    }

    /// Where the pointer is, in points, from the middle of this screen's top edge.
    pub fn at(_: &WebviewWindow) -> Option<(f64, f64)> {
        let (s, _) = screen()?;
        let (f, (x, y)) = (s.frame(), pointer());
        Some((x - f.origin.x - f.size.width / 2.0, f.origin.y + f.size.height - y))
    }

    /// The pointer went to the middle of another screen's top edge: go there. Says whether it moved.
    pub fn called(_: &WebviewWindow) -> bool {
        let (Some(mtm), Some((now, _)), (x, y)) = (MainThreadMarker::new(), screen(), pointer()) else { return false };
        for s in NSScreen::screens(mtm).iter() {
            let f = s.frame();
            let near = y >= f.origin.y + f.size.height - 5.0 && y <= f.origin.y + f.size.height + 1.0 && (x - f.origin.x - f.size.width / 2.0).abs() < 130.0;
            if near && f.origin != now.frame().origin {
                *CALLED.lock().unwrap() = Some((f.origin.x, f.origin.y));
                return true;
            }
        }
        false
    }

    pub fn full_screen() -> bool {
        false // a Mac shows the notch's own space black then, and its windows keep to themselves
    }

    pub fn dress(_: &WebviewWindow) {}

    /// Above the menu bar, where the camera is, and below the system's own alerts.
    const LEVEL: isize = 27;

    fn of(s: &NSScreen) -> Housing {
        // A Mac older than macOS 12 has no camera there, and doesn't know the question.
        if !s.respondsToSelector(sel!(safeAreaInsets)) || !s.respondsToSelector(sel!(auxiliaryTopLeftArea)) {
            return Housing::default();
        }
        housing(s.frame().size.width, s.safeAreaInsets().top, s.auxiliaryTopLeftArea().size.width, s.auxiliaryTopRightArea().size.width)
    }

    /// The screen with a camera in it, or else the one with the menu bar.
    fn screen() -> Option<(Retained<NSScreen>, Housing)> {
        let all = NSScreen::screens(MainThreadMarker::new()?);
        if let Some(at) = *CALLED.lock().unwrap() {
            if let Some(s) = all.iter().find(|s| (s.frame().origin.x, s.frame().origin.y) == at) {
                let h = of(&s);
                return Some((s, h));
            }
        }
        let mut first = None;
        for s in all.iter() {
            let h = of(&s);
            if h.real {
                return Some((s, h));
            }
            first.get_or_insert(s);
        }
        first.map(|s| (s, Housing::default()))
    }

    pub fn camera() -> Housing {
        screen().map(|(_, h)| h).unwrap_or_default()
    }

    pub fn put(w: &WebviewWindow, width: f64, height: f64) {
        let (Ok(raw), Some((s, _))) = (w.ns_window(), screen()) else { return };
        if raw.is_null() {
            return;
        }
        // SAFETY: Tauri's own window, alive for as long as `w` is, used on the main thread (`screen` checked that).
        let ns = unsafe { &*raw.cast::<NSWindow>() };
        ns.setLevel(LEVEL);
        ns.setCollectionBehavior(NSWindowCollectionBehavior::CanJoinAllSpaces | NSWindowCollectionBehavior::Stationary | NSWindowCollectionBehavior::FullScreenAuxiliary | NSWindowCollectionBehavior::IgnoresCycle);
        let f = s.frame();
        let at = NSPoint::new((f.origin.x + (f.size.width - width) / 2.0).round(), f.origin.y + f.size.height - height);
        ns.setFrame_display(NSRect::new(at, NSSize::new(width, height)), true);
    }
}

#[cfg(not(target_os = "macos"))]
mod place {
    use super::Housing;
    use std::sync::Mutex;
    use tauri::{LogicalSize, Monitor, PhysicalPosition, WebviewWindow};

    /// The corner of the screen it was called to by the pointer. Until then: the main one.
    static CALLED: Mutex<Option<(i32, i32)>> = Mutex::new(None);

    #[cfg(target_os = "windows")]
    mod user {
        #[link(name = "user32")]
        extern "system" {
            pub fn GetAsyncKeyState(key: i32) -> i16;
            pub fn GetCursorPos(at: *mut [i32; 2]) -> i32;
            pub fn GetWindowLongPtrW(window: isize, what: i32) -> isize;
            pub fn SetWindowLongPtrW(window: isize, what: i32, to: isize) -> isize;
        }
        #[link(name = "shell32")]
        extern "system" {
            pub fn SHQueryUserNotificationState(state: *mut i32) -> i32;
        }
    }

    #[cfg(target_os = "windows")]
    pub fn escape() -> bool {
        // SAFETY: takes a number, returns a number, keeps nothing.
        unsafe { user::GetAsyncKeyState(0x1B) as u16 & 0x8000 != 0 }
    }

    #[cfg(target_os = "windows")]
    pub fn pointer() -> (f64, f64) {
        let mut at = [0i32; 2];
        // SAFETY: writes two numbers into the two we hand it.
        unsafe { user::GetCursorPos(&mut at) };
        (f64::from(at[0]), f64::from(at[1]))
    }

    /// A film, a game or a presentation fills the screen. Windows says so itself; nothing about it is read.
    #[cfg(target_os = "windows")]
    pub fn full_screen() -> bool {
        let mut state = 0i32;
        // SAFETY: writes one number into the one we hand it.
        unsafe { user::SHQueryUserNotificationState(&mut state) == 0 && (2..=4).contains(&state) }
    }

    /// Not a window to switch to: it stays out of Alt+Tab and off the taskbar.
    #[cfg(target_os = "windows")]
    pub fn dress(w: &WebviewWindow) {
        const EX_STYLE: i32 = -20;
        const TOOL: isize = 0x80;
        const APP: isize = 0x4_0000;
        if let Ok(h) = w.hwnd() {
            // SAFETY: our own window, alive for as long as `w` is.
            unsafe {
                let now = user::GetWindowLongPtrW(h.0 as isize, EX_STYLE);
                user::SetWindowLongPtrW(h.0 as isize, EX_STYLE, (now | TOOL) & !APP);
            }
        }
    }

    #[cfg(not(target_os = "windows"))]
    pub fn escape() -> bool {
        false
    }
    #[cfg(not(target_os = "windows"))]
    pub fn pointer() -> (f64, f64) {
        (0.0, 0.0)
    }
    #[cfg(not(target_os = "windows"))]
    pub fn full_screen() -> bool {
        false
    }
    #[cfg(not(target_os = "windows"))]
    pub fn dress(_: &WebviewWindow) {}

    fn screen(w: &WebviewWindow) -> Option<Monitor> {
        let all = w.available_monitors().ok()?;
        let called = *CALLED.lock().unwrap();
        called.and_then(|at| all.iter().find(|m| (m.position().x, m.position().y) == at).cloned())
            .or_else(|| w.primary_monitor().ok().flatten()).or_else(|| all.into_iter().next())
    }

    /// Where the pointer is, in points, from the middle of this screen's top edge.
    pub fn at(w: &WebviewWindow) -> Option<(f64, f64)> {
        let (m, (x, y)) = (screen(w)?, pointer());
        Some(((x - f64::from(m.position().x) - f64::from(m.size().width) / 2.0) / m.scale_factor(), (y - f64::from(m.position().y)) / m.scale_factor()))
    }

    /// The pointer went to the middle of another screen's top edge: go there. Says whether it moved.
    pub fn called(w: &WebviewWindow) -> bool {
        let (Some(now), Ok(all), (x, y)) = (screen(w), w.available_monitors(), pointer()) else { return false };
        for m in all {
            let (p, s, scale) = (m.position(), m.size(), m.scale_factor());
            let near = y >= f64::from(p.y) && y < f64::from(p.y) + 5.0 * scale && (x - f64::from(p.x) - f64::from(s.width) / 2.0).abs() < 130.0 * scale;
            if near && (p.x, p.y) != (now.position().x, now.position().y) {
                *CALLED.lock().unwrap() = Some((p.x, p.y));
                return true;
            }
        }
        false
    }

    pub fn camera() -> Housing {
        Housing::default()
    }

    pub fn put(w: &WebviewWindow, width: f64, height: f64) {
        if let Some(m) = screen(w) {
            let (p, s) = (m.position(), m.size());
            // On a screen with another scale the size has to be asked for again once it is there, so: place, size, place.
            let _ = w.set_position(PhysicalPosition::new(p.x + (f64::from(s.width) - width * m.scale_factor()) as i32 / 2, p.y));
            let _ = w.set_size(LogicalSize::new(width, height));
            // Some systems have a smallest window. The page draws from the middle, so the middle is what has to be right.
            let real = w.outer_size().map(|o| f64::from(o.width)).unwrap_or(width * m.scale_factor());
            let _ = w.set_position(PhysicalPosition::new(p.x + ((f64::from(s.width) - real) / 2.0) as i32, p.y));
        }
    }
}

pub fn camera() -> Housing {
    place::camera()
}

/// Two windows can ask for it in the same moment, and there is only one.
static MAKING: Mutex<()> = Mutex::new(());

/// The window, made the first time it is needed and kept after that. It starts hidden and out of the way.
/// Never call it on the main thread: on Windows that stops the whole app (found by the build check on 27 December 2026).
pub fn window(app: &AppHandle) -> Option<WebviewWindow> {
    let _one = MAKING.lock().ok()?;
    if let Some(w) = app.get_webview_window(NAME) {
        return Some(w);
    }
    let w = WebviewWindowBuilder::new(app, NAME, WebviewUrl::App("index.html?notch=1".into()))
        .title("Propelo").inner_size(260.0, 40.0).min_inner_size(1.0, 1.0).resizable(false).decorations(false).transparent(true).shadow(false)
        .always_on_top(true).skip_taskbar(true).visible_on_all_workspaces(true)
        .focused(false).focusable(false).accept_first_mouse(true).visible(false).build().ok()?;
    let to = w.clone();
    let _ = app.run_on_main_thread(move || {
        place::dress(&to);
        place::put(&to, 260.0, 40.0);
    });
    follow(app.clone());
    Some(w)
}

/// The page says how big its shape is. Nothing outside the shape is covered, so clicks beside it still land where they should.
pub fn fit(app: &AppHandle, width: f64, height: f64) {
    *SIZE.lock().unwrap() = (width, height);
    if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
        let _ = std::fs::write(format!("{path}.notchsize"), json!([width, height]).to_string()); // the build check points at it and watches it open
    }
    if let Some(w) = app.get_webview_window(NAME) {
        if width < 1.0 || height < 1.0 {
            let _ = w.hide();
            return;
        }
        // At rest without a camera it is a sliver over somebody's browser tabs: every click goes through it.
        let _ = w.set_ignore_cursor_events(height <= 14.0);
        place::put(&w, width.clamp(30.0, 700.0), height.clamp(6.0, 680.0));
        if !w.is_visible().unwrap_or(false) {
            let _ = w.show();
            place::put(&w, width.clamp(30.0, 700.0), height.clamp(6.0, 680.0)); // some systems move a window the first time it is shown
        }
    }
}

/// The person wants to type in it: for that long it takes the keyboard, and gives it back after.
pub fn keys(app: &AppHandle, on: bool) {
    if let Some(w) = app.get_webview_window(NAME) {
        let _ = w.set_focusable(on);
        place::dress(&w); // changing one of these can put the others back
        if on {
            let _ = w.set_focus();
        }
    }
}

/// While its window is there: goes to the screen whose top edge the pointer touches, notices Escape while it is open, and
/// keeps still while something fills the screen. It looks at the pointer's position, one key and one answer from the system.
fn follow(app: AppHandle) {
    std::thread::spawn(move || {
        let (mut last, mut down, mut quiet, mut asked) = ((0.0, 0.0), false, false, Instant::now());
        while let Some(w) = app.get_webview_window(NAME) {
            let open = OPEN.load(Ordering::Relaxed);
            std::thread::sleep(Duration::from_millis(if open { 40 } else { 90 }));
            let esc = open && place::escape();
            if esc && !down {
                let _ = app.emit_to(NAME, "notch-escape", ());
            }
            down = esc;
            if asked.elapsed() > Duration::from_secs(1) {
                asked = Instant::now();
                let full = place::full_screen();
                if full != quiet {
                    quiet = full;
                    let _ = app.emit_to(NAME, "notch-quiet", quiet);
                }
            }
            let at = place::pointer();
            if at != last {
                last = at;
                let to = app.clone();
                let _ = app.run_on_main_thread(move || {
                    if place::called(&w) {
                        let (x, y) = *SIZE.lock().unwrap();
                        if x >= 1.0 {
                            place::put(&w, x, y);
                        }
                        let _ = to.emit_to(NAME, "notch-moved", ());
                    }
                    // A Mac tells a window behind others nothing about the pointer, and a sliver lets it through. So the page
                    // hears from here when the pointer is on the notch, and where; and once, when it has left.
                    if let Some((x, y)) = place::at(&w) {
                        let (wide, tall) = *SIZE.lock().unwrap();
                        let on = wide >= 1.0 && x.abs() <= wide / 2.0 && (-1.0..=tall.max(10.0)).contains(&y);
                        if ON.swap(on, Ordering::Relaxed) || on {
                            let _ = to.emit_to(NAME, "notch-at", json!({ "on": on, "x": x, "y": y }));
                        }
                    }
                });
            }
        }
    });
}

pub fn close(app: &AppHandle) {
    if let Some(w) = app.get_webview_window(NAME) {
        let _ = w.close();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_camera_is_measured_from_the_free_space_beside_it() {
        // A 14-inch MacBook Pro says: 1512 wide, 32 down, 664 free on the left and 663 on the right.
        assert_eq!(housing(1512.0, 32.0, 664.0, 663.0), Housing { real: true, width: 185.0, height: 32.0 });
        assert_eq!(housing(1920.0, 0.0, 0.0, 0.0), Housing::default(), "a screen without one");
        assert_eq!(housing(1512.0, 32.0, 0.0, 0.0), Housing::default(), "a system that doesn't say how much is free");
    }
}
