//! The microphone. It is open only between a press and a release: while the person holds the key, or between two presses
//! of the microphone button. The sound is kept in memory, handed to the local runtime as one recording, and dropped.
//! The page never gets it, and no file is written.

/// What the speech models listen to: one channel, 16,000 a second.
pub const RATE: u32 = 16_000;
/// Longer than this and it stops by itself, so a stuck key can't record a whole evening.
#[cfg_attr(target_os = "linux", allow(dead_code))]
pub const MOST_SECONDS: usize = 300;

/// How many channels a sound had, mixed down to one.
fn mono(x: &[f32], channels: usize) -> impl Iterator<Item = f32> + '_ {
    x.chunks(channels.max(1)).map(|c| c.iter().sum::<f32>() / c.len() as f32)
}

/// From the microphone's own rate to 16,000 a second. Everything above what 16,000 can carry is filtered out first,
/// because it would come back as a noise that was never there.
fn resample(x: &[f32], from: u32) -> Vec<f32> {
    if from == RATE || x.is_empty() {
        return x.to_vec();
    }
    let step = f64::from(from) / f64::from(RATE);
    let cut = (1.0 / step).min(1.0) * 0.94; // as a part of the microphone's own half rate
    let wide = (24.0 / cut).ceil() as i64;
    (0..(x.len() as f64 / step) as usize)
        .map(|n| {
            let at = n as f64 * step;
            let mid = at.floor() as i64;
            let (mut sum, mut all) = (0.0f64, 0.0f64);
            for k in (mid - wide).max(0)..=(mid + wide).min(x.len() as i64 - 1) {
                let d = k as f64 - at;
                let a = std::f64::consts::PI * d * cut;
                let sinc = if a.abs() < 1e-9 { 1.0 } else { a.sin() / a };
                let w = sinc * (0.5 + 0.5 * (std::f64::consts::PI * d / (wide as f64 + 1.0)).cos());
                sum += w * f64::from(x[k as usize]);
                all += w;
            }
            if all.abs() < 1e-9 { 0.0 } else { (sum / all) as f32 }
        })
        .collect()
}

/// A recording as the runtime reads it: a plain WAV.
fn wav(x: &[f32]) -> Vec<u8> {
    let n = (x.len() * 2) as u32;
    let mut out = Vec::with_capacity(44 + n as usize);
    out.extend_from_slice(b"RIFF");
    out.extend_from_slice(&(36 + n).to_le_bytes());
    out.extend_from_slice(b"WAVEfmt ");
    out.extend_from_slice(&16u32.to_le_bytes());
    out.extend_from_slice(&1u16.to_le_bytes()); // plain numbers
    out.extend_from_slice(&1u16.to_le_bytes()); // one channel
    out.extend_from_slice(&RATE.to_le_bytes());
    out.extend_from_slice(&(RATE * 2).to_le_bytes());
    out.extend_from_slice(&2u16.to_le_bytes());
    out.extend_from_slice(&16u16.to_le_bytes());
    out.extend_from_slice(b"data");
    out.extend_from_slice(&n.to_le_bytes());
    for s in x {
        out.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes());
    }
    out
}

/// What came of a recording.
#[cfg_attr(target_os = "linux", allow(dead_code))]
pub enum Heard {
    Sound(Vec<u8>),
    /// Not one sample was anything but zero: the system is keeping the microphone from us.
    Nothing,
}

#[cfg(any(target_os = "macos", target_os = "windows", feature = "linux-mic"))]
mod device {
    use super::{mono, resample, wav, Heard, MOST_SECONDS};
    use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
    use cpal::{FromSample, Sample, SampleFormat, SizedSample};
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::sync::{mpsc, Arc, Mutex};
    use std::thread::JoinHandle;
    use std::time::{Duration, Instant};

    pub struct Recording {
        stop: Arc<AtomicBool>,
        thread: JoinHandle<(Vec<f32>, u32)>,
    }

    fn open<T>(device: &cpal::Device, config: &cpal::StreamConfig, into: Arc<Mutex<Vec<f32>>>, broke: Arc<AtomicBool>) -> Result<cpal::Stream, cpal::BuildStreamError>
    where
        T: SizedSample,
        f32: FromSample<T>,
    {
        let channels = usize::from(config.channels);
        let most = config.sample_rate.0 as usize * MOST_SECONDS;
        device.build_input_stream(
            config,
            move |data: &[T], _| {
                let mut all = into.lock().unwrap();
                if all.len() < most {
                    let x: Vec<f32> = data.iter().map(|s| f32::from_sample(*s)).collect();
                    all.extend(mono(&x, channels));
                }
            },
            move |_| broke.store(true, Ordering::Relaxed),
            None,
        )
    }

    impl Recording {
        /// Opens the microphone the person chose in their system's settings. `level` hears how loud it is, and for how long
        /// it has been open, about twenty times a second. The first time ever, a Mac asks the person whether that is all right.
        pub fn start(level: impl Fn(f32, f32) + Send + 'static) -> Result<Self, String> {
            let stop = Arc::new(AtomicBool::new(false));
            let (tell, told) = mpsc::channel::<Result<(), String>>();
            let halt = stop.clone();
            // The system's sound objects have to stay on the thread that made them, so all of it happens there.
            let thread = std::thread::spawn(move || {
                let sound = Arc::new(Mutex::new(Vec::<f32>::new()));
                let broke = Arc::new(AtomicBool::new(false));
                let made = (|| {
                    let device = cpal::default_host().default_input_device().ok_or("I can't find a microphone on this computer.")?;
                    let picked = device.default_input_config().map_err(|_| "I couldn't open the microphone. Another app may be using it.")?;
                    let config: cpal::StreamConfig = picked.clone().into();
                    let (s, b) = (sound.clone(), broke.clone());
                    let stream = match picked.sample_format() {
                        SampleFormat::F32 => open::<f32>(&device, &config, s, b),
                        SampleFormat::I16 => open::<i16>(&device, &config, s, b),
                        SampleFormat::U16 => open::<u16>(&device, &config, s, b),
                        SampleFormat::I32 => open::<i32>(&device, &config, s, b),
                        _ => return Err("This microphone records in a form Propelo can't read."),
                    }
                    .map_err(|_| "I couldn't open the microphone. Another app may be using it.")?;
                    stream.play().map_err(|_| "The microphone didn't start.")?;
                    Ok::<_, &str>((stream, config.sample_rate.0))
                })();
                let (stream, rate) = match made {
                    Ok(x) => x,
                    Err(e) => {
                        let _ = tell.send(Err(e.into()));
                        return (Vec::new(), super::RATE);
                    }
                };
                let _ = tell.send(Ok(()));
                let (began, mut seen) = (Instant::now(), 0usize);
                while !halt.load(Ordering::Relaxed) && !broke.load(Ordering::Relaxed) && began.elapsed().as_secs() < MOST_SECONDS as u64 {
                    std::thread::sleep(Duration::from_millis(50));
                    let all = sound.lock().unwrap();
                    let new = &all[seen.min(all.len())..];
                    let loud = (new.iter().map(|s| s * s).sum::<f32>() / new.len().max(1) as f32).sqrt();
                    seen = all.len();
                    drop(all);
                    level((loud * 7.0).min(1.0), began.elapsed().as_secs_f32());
                }
                drop(stream);
                let out = std::mem::take(&mut *sound.lock().unwrap());
                (out, rate)
            });
            match told.recv_timeout(Duration::from_secs(8)) {
                Ok(Ok(())) => Ok(Self { stop, thread }),
                Ok(Err(e)) => Err(e),
                Err(_) => {
                    stop.store(true, Ordering::Relaxed);
                    Err("The microphone didn't answer.".into())
                }
            }
        }

        pub fn finish(self) -> Heard {
            self.stop.store(true, Ordering::Relaxed);
            let (x, rate) = self.thread.join().unwrap_or_default();
            if !x.is_empty() && x.iter().all(|s| *s == 0.0) {
                return Heard::Nothing;
            }
            Heard::Sound(wav(&resample(&x, rate)))
        }

        /// The person changed their mind: nothing is kept, and nothing is turned into words.
        pub fn forget(self) {
            self.stop.store(true, Ordering::Relaxed);
        }
    }
}

#[cfg(not(any(target_os = "macos", target_os = "windows", feature = "linux-mic")))]
mod device {
    pub struct Recording;
    impl Recording {
        pub fn start(_: impl Fn(f32, f32) + Send + 'static) -> Result<Self, String> {
            Err("Talking works on a Mac or a Windows computer.".into())
        }
        pub fn finish(self) -> super::Heard {
            super::Heard::Sound(super::wav(&super::resample(&super::mono(&[], 1).collect::<Vec<_>>(), super::RATE)))
        }
        pub fn forget(self) {}
    }
}

pub use device::Recording;

#[cfg(test)]
mod tests {
    use super::*;

    fn tone(hz: f64, rate: u32, seconds: f64) -> Vec<f32> {
        (0..(f64::from(rate) * seconds) as usize).map(|n| (n as f64 * hz * 2.0 * std::f64::consts::PI / f64::from(rate)).sin() as f32 * 0.5).collect()
    }

    fn loud(x: &[f32]) -> f32 {
        let mid = &x[x.len() / 4..x.len() * 3 / 4];
        (mid.iter().map(|s| s * s).sum::<f32>() / mid.len() as f32).sqrt()
    }

    #[test]
    fn speech_keeps_its_length_and_loudness_from_any_microphone() {
        for rate in [8_000, 16_000, 22_050, 44_100, 48_000, 96_000] {
            let y = resample(&tone(440.0, rate, 1.0), rate);
            assert!((y.len() as i64 - 16_000).abs() <= 2, "{rate}: {}", y.len());
            assert!((loud(&y) - 0.3535).abs() < 0.01, "{rate}: {}", loud(&y));
            let same = y.iter().zip(tone(440.0, RATE, 1.0)).skip(200).take(15_000).all(|(a, b)| (a - b).abs() < 0.02);
            assert!(same, "{rate}: the tone changed");
        }
    }

    #[test]
    fn what_is_too_high_to_carry_goes_and_does_not_come_back_as_noise() {
        assert!(loud(&resample(&tone(11_000.0, 48_000, 1.0), 48_000)) < 0.004);
        assert!(loud(&resample(&tone(9_500.0, 44_100, 1.0), 44_100)) < 0.004);
    }

    #[test]
    fn two_channels_become_one_and_the_file_says_what_it_is() {
        assert_eq!(mono(&[0.2, 0.4, -1.0, 1.0], 2).map(|x| (x * 10.0).round() as i32).collect::<Vec<_>>(), [3, 0]);
        let w = wav(&[0.0, 1.0, -2.0]);
        assert_eq!((&w[..4], &w[8..16], w.len()), (&b"RIFF"[..], &b"WAVEfmt "[..], 50));
        assert_eq!(&w[44..], &[0, 0, 0xFF, 0x7F, 0x01, 0x80]);
    }
}
