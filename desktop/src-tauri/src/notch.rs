//! The notch: a small black shape at the top of the screen, around the camera on a Mac that has one there, that shows
//! what Propelo is doing, when it needs the person, and that it is listening. It never takes the keyboard away from the
//! app the person is in. The page inside it (index.html?notch=1) decides how big it is; this file puts it in its place.
//!
//! The idea of using that space is NotchNook's and HeyClicky's. No code of theirs, or of the open source notch apps
//! (which are GPL), is used here.

use serde_json::{json, Value};
use std::sync::Mutex;
use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

pub const NAME: &str = "notch";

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
    use objc2_app_kit::{NSScreen, NSWindow, NSWindowCollectionBehavior};
    use objc2_foundation::{NSPoint, NSRect, NSSize};
    use tauri::WebviewWindow;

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
    use tauri::{LogicalSize, PhysicalPosition, WebviewWindow};

    pub fn camera() -> Housing {
        Housing::default()
    }

    pub fn put(w: &WebviewWindow, width: f64, height: f64) {
        let _ = w.set_size(LogicalSize::new(width, height));
        if let Some(m) = w.primary_monitor().ok().flatten().or_else(|| w.available_monitors().ok()?.into_iter().next()) {
            let (p, s) = (m.position(), m.size());
            let _ = w.set_position(PhysicalPosition::new(p.x + (f64::from(s.width) - width * m.scale_factor()) as i32 / 2, p.y));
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
        .title("Propelo").inner_size(260.0, 40.0).resizable(false).decorations(false).transparent(true).shadow(false)
        .always_on_top(true).skip_taskbar(true).visible_on_all_workspaces(true)
        .focused(false).focusable(false).accept_first_mouse(true).visible(false).build().ok()?;
    let to = w.clone();
    let _ = app.run_on_main_thread(move || place::put(&to, 260.0, 40.0));
    Some(w)
}

/// The page says how big its shape is. Nothing outside the shape is covered, so clicks beside it still land where they should.
pub fn fit(app: &AppHandle, width: f64, height: f64) {
    if let Some(w) = app.get_webview_window(NAME) {
        if width < 1.0 || height < 1.0 {
            let _ = w.hide();
            return;
        }
        place::put(&w, width.clamp(60.0, 640.0), height.clamp(8.0, 520.0));
        if !w.is_visible().unwrap_or(false) {
            let _ = w.show();
            place::put(&w, width.clamp(60.0, 640.0), height.clamp(8.0, 520.0)); // some systems move a window the first time it is shown
        }
    }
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
