//! Waking Propelo by tapping Command (Control on Windows) by itself.
//!
//! The usual way to do this is a keyboard hook, which sees every key a person types and on a Mac needs the Input
//! Monitoring permission. Propelo doesn't want either. It asks the system two questions a few dozen times a second:
//! is that one key down, and has the count of other key presses and clicks changed. The answers say nothing about
//! what was typed, and need no permission. The idea of a helper that wakes from one key comes from Clicky (MIT,
//! github.com/farzaa/clicky); this is our own code for it.

use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

/// Longer than this and the key was being held for a shortcut the person then thought better of.
const TAP: Duration = Duration::from_millis(350);
const LOOK_EVERY: Duration = Duration::from_millis(20);

pub static ON: AtomicBool = AtomicBool::new(false);

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Held {
    Nothing,
    OnlyWake,
    Others,
}

/// A tap is: the wake key goes down alone, nothing else is pressed or clicked, and it comes up again quickly.
#[derive(Default)]
pub struct Watch {
    since: Option<(Instant, u32)>,
    spoiled: bool,
}

impl Watch {
    pub fn look(&mut self, now: Instant, held: Held, others: u32) -> bool {
        match (held, self.since) {
            (Held::OnlyWake, None) if !self.spoiled => {
                self.since = Some((now, others));
                false
            }
            (Held::OnlyWake, Some((_, was))) => {
                if others != was {
                    self.spoil();
                }
                false
            }
            (Held::Others, _) => {
                self.spoil();
                false
            }
            (Held::Nothing, Some((at, was))) => {
                self.since = None;
                others == was && now.duration_since(at) <= TAP
            }
            (Held::Nothing, None) => {
                self.spoiled = false;
                false
            }
            _ => false,
        }
    }

    /// Until every modifier is up again, this press belongs to a shortcut.
    fn spoil(&mut self) {
        self.since = None;
        self.spoiled = true;
    }
}

#[cfg(target_os = "macos")]
mod system {
    use super::Held;
    // Both only read counters and flags the window server already keeps. Neither returns a key.
    #[link(name = "ApplicationServices", kind = "framework")]
    extern "C" {
        fn CGEventSourceFlagsState(state: i32) -> u64;
        fn CGEventSourceCounterForEventType(state: i32, kind: u32) -> u32;
    }
    const SESSION: i32 = 0;
    const COMMAND: u64 = 0x0010_0000;
    const REST: u64 = 0x0002_0000 | 0x0004_0000 | 0x0008_0000 | 0x0080_0000; // shift, control, option, fn
    const PRESSES: [u32; 5] = [10, 1, 3, 25, 22]; // key down, left, right and other mouse down, scroll

    pub fn read() -> (Held, u32) {
        // SAFETY: both take plain numbers, keep nothing and can be called from any thread.
        unsafe {
            let flags = CGEventSourceFlagsState(SESSION);
            let held = match (flags & COMMAND != 0, flags & REST != 0) {
                (true, false) => Held::OnlyWake,
                (_, true) => Held::Others,
                _ => Held::Nothing,
            };
            (held, PRESSES.iter().fold(0u32, |n, k| n.wrapping_add(CGEventSourceCounterForEventType(SESSION, *k))))
        }
    }
}

#[cfg(target_os = "windows")]
mod system {
    use super::Held;
    #[link(name = "user32")]
    extern "system" {
        fn GetAsyncKeyState(key: i32) -> i16;
    }
    const CONTROL: [i32; 3] = [0x11, 0xA2, 0xA3]; // Ctrl, and its left and right keys

    pub fn read() -> (Held, u32) {
        // SAFETY: takes a number, returns a number, keeps nothing.
        let down = |k: i32| unsafe { GetAsyncKeyState(k) } as u16 & 0x8000 != 0;
        if !down(CONTROL[0]) {
            // Any key counts here only as "something is still held", which keeps a shortcut from ending as a tap.
            let modifier = [0x10, 0x12, 0x5B, 0x5C].into_iter().any(down);
            return (if modifier { Held::Others } else { Held::Nothing }, 0);
        }
        // While Ctrl is down, is anything else? Which key it is never leaves this line.
        let others = (1..=0xFE).any(|k| !CONTROL.contains(&k) && down(k));
        (if others { Held::Others } else { Held::OnlyWake }, 0)
    }
}

#[cfg(not(any(target_os = "macos", target_os = "windows")))]
mod system {
    pub fn read() -> (super::Held, u32) {
        (super::Held::Nothing, 0)
    }
}

pub fn supported() -> bool {
    cfg!(any(target_os = "macos", target_os = "windows"))
}

/// Watches for as long as the app runs, and does nothing while the person has this turned off.
pub fn start(woken: impl Fn() + Send + 'static) {
    if !supported() {
        return;
    }
    std::thread::spawn(move || {
        let mut watch = Watch::default();
        loop {
            if !ON.load(Ordering::Relaxed) {
                watch = Watch::default();
                std::thread::sleep(Duration::from_millis(400));
                continue;
            }
            let (held, others) = system::read();
            if watch.look(Instant::now(), held, others) {
                woken();
            }
            std::thread::sleep(LOOK_EVERY);
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use Held::*;

    /// Each step: milliseconds since the last one, what is held, how many other presses there have been.
    fn taps(steps: &[(u64, Held, u32)]) -> usize {
        let (mut w, mut t) = (Watch::default(), Instant::now());
        steps.iter().filter(|(ms, held, n)| { t += Duration::from_millis(*ms); w.look(t, *held, *n) }).count()
    }

    #[test]
    fn a_quick_press_alone_wakes() {
        assert_eq!(taps(&[(0, Nothing, 5), (20, OnlyWake, 5), (90, OnlyWake, 5), (20, Nothing, 5)]), 1);
        assert_eq!(taps(&[(0, OnlyWake, 0), (60, Nothing, 0), (200, OnlyWake, 0), (60, Nothing, 0)]), 2);
    }

    #[test]
    fn shortcuts_and_clicks_never_wake() {
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, OnlyWake, 1), (40, Nothing, 1)]), 0, "Command with C");
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, Nothing, 1)]), 0, "a letter pressed between two looks");
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, Others, 0), (40, OnlyWake, 0), (40, Nothing, 0)]), 0, "Command with Shift");
        assert_eq!(taps(&[(0, Others, 0), (40, OnlyWake, 0), (40, Nothing, 0)]), 0, "Option first, then Command");
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, OnlyWake, 1), (40, OnlyWake, 1), (40, Nothing, 1), (40, Nothing, 1), (40, OnlyWake, 1), (40, Nothing, 1)]), 1, "a real tap after a shortcut");
    }

    #[test]
    fn holding_it_down_does_not_wake() {
        assert_eq!(taps(&[(0, OnlyWake, 0), (400, OnlyWake, 0), (20, Nothing, 0)]), 0);
    }
}
