//! Waking Propelo with Command (Control on Windows) by itself: a tap opens it, holding it down is talking to it.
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
/// Held alone this long, it means "listen". Longer than a tap, and longer than people pause inside a shortcut.
const HOLD: Duration = Duration::from_millis(450);
const LOOK_EVERY: Duration = Duration::from_millis(20);

pub static ON: AtomicBool = AtomicBool::new(false);
/// Whether holding the key talks. On only while the person wants it and the speech model is on this computer.
pub static TALK: AtomicBool = AtomicBool::new(false);

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Press {
    Nothing,
    Tap,
    /// The key has been held alone long enough: start listening.
    Hold,
    /// It was let go: turn it into words.
    Release,
    /// It became a shortcut after all: forget what was heard.
    Never,
}

#[cfg_attr(target_os = "linux", allow(dead_code))]
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Held {
    Nothing,
    OnlyWake,
    Others,
}

/// How many keys and buttons have been pressed so far, and how often something was scrolled. Counts, never which.
#[derive(Clone, Copy, PartialEq, Debug, Default)]
pub struct Others {
    pub presses: u32,
    pub scrolls: u32,
}

/// A tap is: the wake key goes down alone, nothing else is pressed or clicked, and it comes up again quickly. Talking is
/// the same, but it stays down. Scrolling while talking is fine; pressing another key is not, that is a shortcut.
#[derive(Default)]
pub struct Watch {
    since: Option<(Instant, Others)>,
    talking: bool,
    spoiled: bool,
}

impl Watch {
    pub fn look(&mut self, now: Instant, held: Held, others: Others, talk: bool) -> Press {
        match (held, self.since) {
            (Held::OnlyWake, None) if !self.spoiled => {
                self.since = Some((now, others));
                Press::Nothing
            }
            (Held::OnlyWake, Some((at, was))) => {
                if others.presses != was.presses || !self.talking && others != was {
                    self.spoil()
                } else if talk && !self.talking && now.duration_since(at) >= HOLD {
                    self.talking = true;
                    Press::Hold
                } else {
                    Press::Nothing
                }
            }
            (Held::Others, _) => self.spoil(),
            (Held::Nothing, Some((at, was))) => {
                self.since = None;
                if std::mem::take(&mut self.talking) {
                    if others.presses == was.presses { Press::Release } else { Press::Never }
                } else if others == was && now.duration_since(at) <= TAP {
                    Press::Tap
                } else {
                    Press::Nothing
                }
            }
            (Held::Nothing, None) => {
                self.spoiled = false;
                Press::Nothing
            }
            _ => Press::Nothing,
        }
    }

    /// Until every modifier is up again, this press belongs to a shortcut.
    fn spoil(&mut self) -> Press {
        self.since = None;
        self.spoiled = true;
        if std::mem::take(&mut self.talking) { Press::Never } else { Press::Nothing }
    }
}

#[cfg(target_os = "macos")]
mod system {
    use super::{Held, Others};
    // Both only read counters and flags the window server already keeps. Neither returns a key.
    #[link(name = "ApplicationServices", kind = "framework")]
    extern "C" {
        fn CGEventSourceFlagsState(state: i32) -> u64;
        fn CGEventSourceCounterForEventType(state: i32, kind: u32) -> u32;
    }
    const SESSION: i32 = 0;
    const COMMAND: u64 = 0x0010_0000;
    const REST: u64 = 0x0002_0000 | 0x0004_0000 | 0x0008_0000 | 0x0080_0000; // shift, control, option, fn
    const PRESSES: [u32; 4] = [10, 1, 3, 25]; // key down, left, right and other mouse down
    const SCROLL: u32 = 22;

    pub fn read() -> (Held, Others) {
        // SAFETY: both take plain numbers, keep nothing and can be called from any thread.
        unsafe {
            let flags = CGEventSourceFlagsState(SESSION);
            let held = match (flags & COMMAND != 0, flags & REST != 0) {
                (true, false) => Held::OnlyWake,
                (_, true) => Held::Others,
                _ => Held::Nothing,
            };
            let presses = PRESSES.iter().fold(0u32, |n, k| n.wrapping_add(CGEventSourceCounterForEventType(SESSION, *k)));
            (held, Others { presses, scrolls: CGEventSourceCounterForEventType(SESSION, SCROLL) })
        }
    }
}

#[cfg(target_os = "windows")]
mod system {
    use super::{Held, Others};
    #[link(name = "user32")]
    extern "system" {
        fn GetAsyncKeyState(key: i32) -> i16;
    }
    const CONTROL: [i32; 3] = [0x11, 0xA2, 0xA3]; // Ctrl, and its left and right keys

    pub fn read() -> (Held, Others) {
        // SAFETY: takes a number, returns a number, keeps nothing.
        let down = |k: i32| unsafe { GetAsyncKeyState(k) } as u16 & 0x8000 != 0;
        if !down(CONTROL[0]) {
            // Any key counts here only as "something is still held", which keeps a shortcut from ending as a tap.
            let modifier = [0x10, 0x12, 0x5B, 0x5C].into_iter().any(down);
            return (if modifier { Held::Others } else { Held::Nothing }, Others::default());
        }
        // While Ctrl is down, is anything else? Which key it is never leaves this line.
        let others = (1..=0xFE).any(|k| !CONTROL.contains(&k) && down(k));
        (if others { Held::Others } else { Held::OnlyWake }, Others::default())
    }
}

#[cfg(not(any(target_os = "macos", target_os = "windows")))]
mod system {
    pub fn read() -> (super::Held, super::Others) {
        (super::Held::Nothing, super::Others::default())
    }
}

pub fn supported() -> bool {
    cfg!(any(target_os = "macos", target_os = "windows"))
}

/// Watches for as long as the app runs, and does nothing while the person has this turned off.
pub fn start(pressed: impl Fn(Press) + Send + 'static) {
    if !supported() {
        return;
    }
    std::thread::spawn(move || {
        let mut watch = Watch::default();
        loop {
            let talk = TALK.load(Ordering::Relaxed);
            if !ON.load(Ordering::Relaxed) && !talk {
                watch = Watch::default();
                std::thread::sleep(Duration::from_millis(400));
                continue;
            }
            let (held, others) = system::read();
            match watch.look(Instant::now(), held, others, talk) {
                Press::Nothing => {}
                Press::Tap if !ON.load(Ordering::Relaxed) => {}
                p => pressed(p),
            }
            std::thread::sleep(LOOK_EVERY);
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use Held::{Nothing, OnlyWake};

    /// Each step: milliseconds since the last one, what is held, how many other presses there have been.
    fn all(steps: &[(u64, Held, u32)], talk: bool) -> Vec<Press> {
        let (mut w, mut t) = (Watch::default(), Instant::now());
        steps.iter().map(|(ms, held, n)| { t += Duration::from_millis(*ms); w.look(t, *held, Others { presses: *n, scrolls: 0 }, talk) }).filter(|p| *p != Press::Nothing).collect()
    }
    fn taps(steps: &[(u64, Held, u32)]) -> usize {
        let (a, b) = (all(steps, false), all(steps, true));
        assert_eq!(a, b, "a tap is the same with talking on or off");
        a.len()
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
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, Held::Others, 0), (40, OnlyWake, 0), (40, Nothing, 0)]), 0, "Command with Shift");
        assert_eq!(taps(&[(0, Held::Others, 0), (40, OnlyWake, 0), (40, Nothing, 0)]), 0, "Option first, then Command");
        assert_eq!(taps(&[(0, OnlyWake, 0), (40, OnlyWake, 1), (40, OnlyWake, 1), (40, Nothing, 1), (40, Nothing, 1), (40, OnlyWake, 1), (40, Nothing, 1)]), 1, "a real tap after a shortcut");
    }

    #[test]
    fn holding_it_down_does_not_wake() {
        assert_eq!(taps(&[(0, OnlyWake, 0), (400, OnlyWake, 0), (20, Nothing, 0)]), 0);
    }

    #[test]
    fn holding_it_alone_is_talking_until_it_is_let_go() {
        let talk = [(0, OnlyWake, 3), (440, OnlyWake, 3), (20, OnlyWake, 3), (4000, OnlyWake, 3), (20, Nothing, 3), (20, Nothing, 3)];
        assert_eq!(all(&talk, true), [Press::Hold, Press::Release]);
        assert_eq!(all(&talk, false), [], "nothing listens while it is turned off");
        assert_eq!(all(&[(0, OnlyWake, 0), (460, OnlyWake, 0), (900, OnlyWake, 1), (20, OnlyWake, 1), (600, OnlyWake, 1), (20, Nothing, 1)], true), [Press::Hold, Press::Never], "a slow Command with C");
        assert_eq!(all(&[(0, OnlyWake, 0), (460, OnlyWake, 0), (100, Held::Others, 0), (20, Nothing, 0)], true), [Press::Hold, Press::Never], "Shift came after");
        assert_eq!(all(&[(0, OnlyWake, 0), (460, OnlyWake, 0), (100, Nothing, 1)], true), [Press::Hold, Press::Never], "a letter pressed between two looks");
        assert_eq!(all(&[(0, OnlyWake, 0), (100, OnlyWake, 1), (800, OnlyWake, 1), (20, Nothing, 1)], true), [], "a shortcut held down");
    }

    #[test]
    fn scrolling_while_talking_is_fine() {
        let (mut w, t) = (Watch::default(), Instant::now());
        let at = |ms: u64| t + Duration::from_millis(ms);
        let n = |scrolls| super::Others { presses: 0, scrolls };
        assert_eq!(w.look(at(0), OnlyWake, n(0), true), Press::Nothing);
        assert_eq!(w.look(at(460), OnlyWake, n(0), true), Press::Hold);
        assert_eq!(w.look(at(900), OnlyWake, n(9), true), Press::Nothing);
        assert_eq!(w.look(at(1500), Nothing, n(12), true), Press::Release);
    }
}
