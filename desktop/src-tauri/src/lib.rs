//! Propelo Desktop's shell: the windows, the tray, the global shortcut, and the only door to the local runtime.
//!
//! The page that shows the chat never learns the runtime's address or token. It asks the shell (`rt`, `rt_stream`),
//! and the shell forwards the request to 127.0.0.1 with the token it made for this launch. API keys are handled by
//! the runtime and the operating system's credential store; they do not pass through here except on their way in.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use futures_util::StreamExt;
use serde_json::{json, Value};
use tauri::ipc::Channel;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{AppHandle, Emitter, LogicalSize, Manager, PhysicalPosition, RunEvent, State, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_global_shortcut::{GlobalShortcutExt, ShortcutState};

mod mic;
mod notch;
mod wake;

const SHORTCUT: &str = "CmdOrCtrl+Shift+Space";

struct Rt {
    token: String,
    port: Mutex<Option<u16>>,
    child: Mutex<Option<Child>>,
    client: reqwest::Client,
    started: Instant,
    runtime_ready_ms: Mutex<Option<u64>>,
    shortcut_ok: Mutex<bool>,
    quitting: AtomicBool,
    restarts: Mutex<Vec<Instant>>,
    runtime_error: Mutex<Option<String>>,
}

/// The microphone, while it is open.
struct Ears(Mutex<Option<mic::Recording>>);

impl Rt {
    fn base(&self) -> Result<String, String> {
        match *self.port.lock().unwrap() {
            Some(p) => Ok(format!("http://127.0.0.1:{p}")),
            None => Err("starting".into()),
        }
    }
}

/// Where the runtime is in its life, so the window can wait for a slow start but not for one that has failed.
fn runtime_state(state: &Rt) -> &'static str {
    if state.port.lock().unwrap().is_some() {
        return "ready";
    }
    if state.runtime_error.lock().unwrap().is_some() {
        return "failed"; // it said why; starting it again would say the same
    }
    match state.child.lock().unwrap().as_mut() {
        None => "missing",
        Some(child) => match child.try_wait() {
            Ok(None) => "starting",
            _ => "exited",
        },
    }
}

fn new_token() -> String {
    let mut b = [0u8; 32];
    getrandom::getrandom(&mut b).expect("the operating system's random source");
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn runtime_command(app: &AppHandle) -> Result<Command, String> {
    // Development only: run the runtime from source, e.g. PROPELO_RUNTIME_DEV="python3 -m propelo.desktop".
    #[cfg(debug_assertions)]
    if let Ok(dev) = std::env::var("PROPELO_RUNTIME_DEV") {
        let mut parts = dev.split_whitespace();
        let mut c = Command::new(parts.next().ok_or("PROPELO_RUNTIME_DEV is empty")?);
        c.args(parts);
        return Ok(c);
    }
    // The runtime ships as a folder inside the app (runtime/), next to the files it needs. Nothing is unpacked or
    // downloaded when the app starts.
    let name = if cfg!(windows) { "propelo-runtime.exe" } else { "propelo-runtime" };
    let mut places = Vec::new();
    if let Ok(res) = app.path().resource_dir() {
        places.push(res.join("runtime").join(name));
    }
    if let Some(dir) = std::env::current_exe().ok().and_then(|e| e.parent().map(|d| d.to_path_buf())) {
        places.push(dir.join("runtime").join(name));
        places.push(dir.join("..").join("Resources").join("runtime").join(name));
    }
    match places.iter().find(|p| p.is_file()) {
        Some(path) => Ok(Command::new(path)),
        None => Err(format!("the runtime is missing from the app ({})", places.first().map(|p| p.display().to_string()).unwrap_or_default())),
    }
}

fn start_runtime(app: &AppHandle) -> Result<(), String> {
    let state: State<Rt> = app.state();
    let data_dir = app.path().app_data_dir().map_err(|e| e.to_string())?;
    std::fs::create_dir_all(&data_dir).map_err(|e| e.to_string())?;
    let mut cmd = runtime_command(app)?;
    cmd.arg("--data-dir").arg(&data_dir).env("PROPELO_DESKTOP_TOKEN", &state.token)
        // The runtime watches this pipe: when the shell goes away, for any reason, the pipe closes and it stops.
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let mut child = cmd.spawn().map_err(|e| format!("couldn't start the runtime: {e}"))?;
    let out = child.stdout.take().ok_or("no output from the runtime")?;
    *state.child.lock().unwrap() = Some(child);
    let handle = app.clone();
    std::thread::spawn(move || {
        for line in BufReader::new(out).lines().map_while(Result::ok) {
            if let Some(rest) = line.strip_prefix("PROPELO_RUNTIME ") {
                if let Ok(v) = serde_json::from_str::<Value>(rest) {
                    if let Some(p) = v.get("port").and_then(Value::as_u64) {
                        let state: State<Rt> = handle.state();
                        *state.port.lock().unwrap() = Some(p as u16);
                        let ms = state.started.elapsed().as_millis() as u64;
                        *state.runtime_ready_ms.lock().unwrap() = Some(ms);
                        if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
                            // For the build check: lets it tell a slow runtime from a window that never loaded.
                            let _ = std::fs::write(format!("{path}.runtime"), ms.to_string());
                        }
                    }
                }
            } else if let Some(rest) = line.strip_prefix("PROPELO_RUNTIME_ERROR ") {
                let why = serde_json::from_str::<Value>(rest).ok().and_then(|v| v.get("error").and_then(Value::as_str).map(String::from));
                *handle.state::<Rt>().runtime_error.lock().unwrap() = why;
            }
        }
        runtime_ended(&handle);
    });
    Ok(())
}

/// The runtime's output has closed, so it is gone. Unless Propelo is quitting, start it again: chats are on disk, and
/// a window that can't answer is worse than a second's pause. After three tries in a minute it stays down and says so.
fn runtime_ended(app: &AppHandle) {
    let state: State<Rt> = app.state();
    *state.port.lock().unwrap() = None;
    if state.quitting.load(Ordering::SeqCst) || state.runtime_error.lock().unwrap().is_some() {
        return;
    }
    {
        let mut tries = state.restarts.lock().unwrap();
        tries.retain(|t| t.elapsed() < Duration::from_secs(60));
        if tries.len() >= 3 {
            return;
        }
        tries.push(Instant::now());
    }
    if let Some(mut old) = state.child.lock().unwrap().take() {
        let _ = old.kill();
        let _ = old.wait();
    }
    if let Err(e) = start_runtime(app) {
        eprintln!("Propelo: {e}");
    }
}

fn stop_runtime(app: &AppHandle) {
    let state: State<Rt> = app.state();
    state.quitting.store(true, Ordering::SeqCst);
    let port = *state.port.lock().unwrap();
    if let Some(p) = port {
        // Ask it to finish cleanly; a plain socket, because the async client can't be used while the app shuts down.
        if let Ok(mut s) = TcpStream::connect_timeout(&([127, 0, 0, 1], p).into(), Duration::from_millis(400)) {
            let _ = s.set_read_timeout(Some(Duration::from_millis(600)));
            let req = format!("POST /v1/shutdown HTTP/1.1\r\nHost: 127.0.0.1:{p}\r\nAuthorization: Bearer {}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", state.token);
            let _ = s.write_all(req.as_bytes());
            let mut buf = [0u8; 256];
            let _ = s.read(&mut buf);
        }
    }
    let taken = state.child.lock().unwrap().take();
    if let Some(mut child) = taken {
        drop(child.stdin.take()); // closes the pipe the runtime watches
        let deadline = Instant::now() + Duration::from_millis(1500);
        loop {
            match child.try_wait() {
                Ok(Some(_)) => break,
                Ok(None) if Instant::now() < deadline => std::thread::sleep(Duration::from_millis(50)),
                _ => {
                    let _ = child.kill();
                    let _ = child.wait();
                    break;
                }
            }
        }
    }
}

/// One request to the runtime. Only its /v1 API can be reached, and only with a relative path.
#[tauri::command]
async fn rt(state: State<'_, Rt>, method: String, path: String, body: Option<Value>) -> Result<Value, String> {
    if !path.starts_with("/v1/") {
        return Err("bad path".into());
    }
    let m = reqwest::Method::from_bytes(method.as_bytes()).map_err(|e| e.to_string())?;
    let mut req = state.client.request(m, format!("{}{}", state.base()?, path)).bearer_auth(&state.token);
    if let Some(b) = body {
        req = req.json(&b);
    }
    let resp = req.send().await.map_err(|e| e.to_string())?;
    let status = resp.status().as_u16();
    let body: Value = resp.json().await.unwrap_or_else(|_| json!({}));
    Ok(json!({ "status": status, "body": body }))
}

/// A streamed reply: each server-sent event is passed to the page as it arrives.
#[tauri::command]
async fn rt_stream(state: State<'_, Rt>, path: String, body: Value, on_event: Channel<Value>) -> Result<Value, String> {
    if !path.starts_with("/v1/") {
        return Err("bad path".into());
    }
    let resp = state.client.post(format!("{}{}", state.base()?, path)).bearer_auth(&state.token).json(&body)
        .send().await.map_err(|e| e.to_string())?;
    let status = resp.status().as_u16();
    let is_stream = resp.headers().get("content-type").and_then(|v| v.to_str().ok()).map(|v| v.contains("event-stream")).unwrap_or(false);
    if !is_stream {
        let body: Value = resp.json().await.unwrap_or_else(|_| json!({}));
        return Ok(json!({ "status": status, "body": body }));
    }
    let mut stream = resp.bytes_stream();
    let mut buf: Vec<u8> = Vec::new();
    let mut last: Option<Value> = None;
    while let Some(chunk) = stream.next().await {
        let chunk = match chunk {
            Ok(c) => c,
            Err(_) => break, // the runtime closed the connection; the page marks the reply as ended early
        };
        buf.extend_from_slice(&chunk);
        while let Some(pos) = buf.windows(2).position(|w| w == b"\n\n") {
            let block: Vec<u8> = buf.drain(..pos + 2).collect();
            let text = String::from_utf8_lossy(&block);
            let (mut event, mut data) = (None, None);
            for line in text.lines() {
                if let Some(v) = line.strip_prefix("event: ") {
                    event = Some(v.to_string());
                } else if let Some(v) = line.strip_prefix("data: ") {
                    data = serde_json::from_str::<Value>(v).ok();
                }
            }
            if let (Some(e), Some(d)) = (event, data) {
                if e == "done" {
                    last = Some(d.clone());
                }
                let _ = on_event.send(json!({ "event": e, "data": d }));
            }
        }
    }
    // The page can hear that this call is over before it hears the last event, so how the reply ended is said here too.
    Ok(json!({ "status": 200, "body": { "done": last } }))
}

#[tauri::command]
fn app_info(app: AppHandle, state: State<'_, Rt>) -> Value {
    json!({
        "version": app.package_info().version.to_string(),
        "shortcut": if cfg!(target_os = "macos") { "Command+Shift+Space" } else { "Ctrl+Shift+Space" },
        "shortcutOk": *state.shortcut_ok.lock().unwrap(),
        "wake": if !wake::supported() { Value::Null } else if cfg!(target_os = "macos") { json!("Command") } else { json!("Ctrl") },
        "platform": std::env::consts::OS,
        "elapsedMs": state.started.elapsed().as_millis() as u64,
        "runtime": runtime_state(&state),
        "runtimeError": *state.runtime_error.lock().unwrap(),
        // Set only by the build check, which points the page at a stand-in provider for one test chat.
        "smokeUpstream": std::env::var("PROPELO_SMOKE_UPSTREAM").ok(),
    })
}

#[tauri::command]
fn open_main(app: AppHandle, conversation: Option<String>, place: Option<Value>) {
    if let Some(q) = app.get_webview_window("quick") {
        let _ = q.hide();
    }
    show_main(&app);
    if let Some(id) = conversation {
        let _ = app.emit_to("main", "open-conversation", id);
    }
    if let Some(place) = place {
        let _ = app.emit_to("main", "open-place", place);
    }
}

#[tauri::command]
fn hide_quick(app: AppHandle) {
    if let Some(q) = app.get_webview_window("quick") {
        let _ = q.hide();
    }
}

/// The helper is as tall as what it is saying, so it never covers more of the screen than it needs.
#[tauri::command]
fn fit_quick(app: AppHandle, height: f64) {
    if let Some(q) = app.get_webview_window("quick") {
        let _ = q.set_size(LogicalSize::new(QUICK.0, height.clamp(120.0, QUICK.1)));
        keep_on_screen(&q);
    }
}

/// Whether tapping Command (Ctrl on Windows) wakes Propelo. The page says so at the start and when it is changed.
#[tauri::command]
fn set_wake(on: bool) {
    wake::ON.store(on, Ordering::Relaxed);
}

/// Opens the microphone. How loud it is goes to the windows as it happens, so the person can see that they are heard.
fn listen(app: &AppHandle) -> Result<(), String> {
    let ears: State<Ears> = app.state();
    let mut open = ears.0.lock().unwrap();
    if open.is_some() {
        return Err("I'm already listening.".into());
    }
    let to = app.clone();
    *open = Some(mic::Recording::start(move |level, seconds| {
        let _ = to.emit("mic-level", json!({ "level": level, "seconds": seconds }));
    })?);
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        // The speech model is loaded while the person talks, so the words come sooner.
        let state: State<Rt> = app.state();
        if let Ok(base) = state.base() {
            let _ = state.client.post(format!("{base}/v1/voice/warm")).bearer_auth(&state.token).json(&json!({})).send().await;
        }
    });
    Ok(())
}

/// Closes the microphone and asks the local runtime for the words. The recording goes to 127.0.0.1 and nowhere else.
async fn words(app: AppHandle) -> Result<Value, String> {
    let taken = app.state::<Ears>().0.lock().unwrap().take();
    let open = taken.ok_or("I wasn't listening.")?;
    let sound = match tauri::async_runtime::spawn_blocking(move || open.finish()).await.map_err(|e| e.to_string())? {
        mic::Heard::Sound(s) => s,
        mic::Heard::Nothing if cfg!(target_os = "macos") => {
            return Err("Your Mac isn't letting Propelo hear you. Allow it in System Settings, Privacy & Security, Microphone.".into())
        }
        mic::Heard::Nothing => return Err("Your microphone is silent. Check that it isn't muted, and that Windows lets apps use it.".into()),
    };
    let state: State<Rt> = app.state();
    let resp = state.client.post(format!("{}/v1/voice/hear", state.base()?)).bearer_auth(&state.token).header("Content-Type", "audio/wav")
        .body(sound).send().await.map_err(|e| e.to_string())?;
    let good = resp.status().is_success();
    let body: Value = resp.json().await.unwrap_or_else(|_| json!({}));
    if good { Ok(body) } else { Err(body.get("error").and_then(Value::as_str).unwrap_or("That didn't work.").to_string()) }
}

#[tauri::command(async)]
fn mic_start(app: AppHandle) -> Result<(), String> {
    listen(&app)
}

#[tauri::command]
async fn mic_stop(app: AppHandle, keep: bool) -> Result<Value, String> {
    if keep {
        return words(app).await;
    }
    if let Some(open) = app.state::<Ears>().0.lock().unwrap().take() {
        open.forget();
    }
    Ok(Value::Null)
}

/// Whether holding the wake key talks to Propelo. The page says so once the speech model is ready.
/// `async` keeps it off the main thread: on Windows, a window made while the page waits for its answer there never comes.
#[tauri::command(async)]
fn set_talk(app: AppHandle, on: bool) {
    wake::TALK.store(on && wake::supported(), Ordering::Relaxed);
    if on {
        let _ = notch::window(&app); // ready before it is needed, so the first words aren't waited for
    }
}

/// Whether the notch is there at all. Turned off, its window is gone, unless talking needs it.
#[tauri::command(async)]
fn set_notch(app: AppHandle, on: bool) {
    if on {
        let _ = notch::window(&app);
    } else if !wake::TALK.load(Ordering::Relaxed) {
        notch::close(&app);
    }
    let _ = app.emit_to(notch::NAME, "notch-on", on);
}

#[tauri::command]
fn notch_shape(app: AppHandle) -> Value {
    let mut shape = notch::camera().doc();
    // While the person is in the main window it shows the same things there, so the notch stays small.
    shape["front"] = json!(app.get_webview_window("main").is_some_and(|w| w.is_focused().unwrap_or(false)));
    shape
}

#[tauri::command]
fn fit_notch(app: AppHandle, width: f64, height: f64) {
    notch::fit(&app, width, height);
}

/// Typing in the notch: only then does it take the keyboard.
#[tauri::command]
fn notch_keys(app: AppHandle, on: bool) {
    notch::keys(&app, on);
}

/// The page says when it is open, so that Escape closes it.
#[tauri::command]
fn notch_open(on: bool) {
    notch::OPEN.store(on, Ordering::Relaxed);
}

/// Holding the key: each press is dealt with in order, on a thread of its own, so a slow microphone never blocks the watch.
fn talking(app: AppHandle) -> std::sync::mpsc::Sender<wake::Press> {
    let (send, get) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        let tell = |v: Value| {
            let _ = app.emit_to(notch::NAME, "talk", v);
        };
        let mut open = false;
        for p in get {
            match p {
                wake::Press::Hold => {
                    tell(json!({ "state": "listening" }));
                    match listen(&app) {
                        Ok(()) => open = true,
                        Err(e) => tell(json!({ "state": "sorry", "text": e })),
                    }
                }
                wake::Press::Release if open => {
                    open = false;
                    tell(json!({ "state": "writing" }));
                    match tauri::async_runtime::block_on(words(app.clone())) {
                        Ok(v) => tell(json!({ "state": "heard", "heard": v })),
                        Err(e) => tell(json!({ "state": "sorry", "text": e })),
                    }
                }
                wake::Press::Never => {
                    open = false;
                    if let Some(r) = app.state::<Ears>().0.lock().unwrap().take() {
                        r.forget();
                    }
                    tell(json!({ "state": "never" }));
                }
                _ => {}
            }
        }
    });
    send
}

/// Exports go to the Downloads folder, under a name that can't leave it and never overwrites a file.
#[tauri::command]
fn save_text(app: AppHandle, name: String, text: String) -> Result<String, String> {
    let dir = app.path().download_dir().map_err(|e| e.to_string())?;
    let clean: String = name.chars().filter(|c| c.is_alphanumeric() || matches!(c, ' ' | '-' | '_' | '.')).collect();
    let clean = clean.trim_matches(|c| c == '.' || c == ' ').to_string();
    let clean = if clean.is_empty() { "propelo-export.txt".to_string() } else { clean };
    let (stem, ext) = match clean.rsplit_once('.') {
        Some((s, e)) if !s.is_empty() => (s.to_string(), format!(".{e}")),
        _ => (clean.clone(), String::new()),
    };
    let mut path: PathBuf = dir.join(&clean);
    let mut n = 1;
    while path.exists() {
        n += 1;
        path = dir.join(format!("{stem} ({n}){ext}"));
    }
    std::fs::write(&path, text).map_err(|e| e.to_string())?;
    Ok(path.display().to_string())
}

/// The page calls this once it has reached the runtime and drawn itself. The build check uses it as proof that
/// the installed app really starts: it writes a small report when PROPELO_SMOKE_FILE names a file.
#[tauri::command]
fn ui_ready(state: State<'_, Rt>, quick: bool, report: Option<Value>, ready_ms: Option<u64>, notch: Option<Value>) {
    if let Some(shape) = notch {
        if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
            let _ = std::fs::write(format!("{path}.notch"), shape.to_string());
        }
        return;
    }
    if quick {
        if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
            let _ = std::fs::write(format!("{path}.helper"), "1");
        }
        return;
    }
    if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
        let report = json!({
            "ok": true,
            // From the app's first instruction to a drawn window that has reached the runtime. The test chat the
            // build check runs afterwards is timed separately, so it doesn't count as start-up.
            "startupMs": ready_ms.unwrap_or(state.started.elapsed().as_millis() as u64),
            "runtimeReadyMs": *state.runtime_ready_ms.lock().unwrap(),
            "afterTestChatMs": state.started.elapsed().as_millis() as u64,
            "shortcutOk": *state.shortcut_ok.lock().unwrap(),
            "pid": std::process::id(),
            "runtimePid": state.child.lock().unwrap().as_ref().map(|c| c.id()),
            "chat": report,
        });
        let _ = std::fs::write(path, report.to_string());
    }
}

fn show_main(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
    }
}

/// The helper's width, and the tallest it gets.
const QUICK: (f64, f64) = (440.0, 560.0);

/// Beside the pointer, the way a person leaning over would look at the same thing. Worked out from the pointer and not
/// from where the window says it is: a window that hasn't been shown yet doesn't know.
fn beside_pointer(app: &AppHandle, q: &WebviewWindow) {
    match app.cursor_position() {
        Ok(at) => put(q, at.x as i32 + 16, at.y as i32 + 16),
        Err(_) => {
            let _ = q.center();
        }
    }
}

fn keep_on_screen(q: &WebviewWindow) {
    if let (true, Ok(at)) = (q.is_visible().unwrap_or(false), q.outer_position()) {
        put(q, at.x, at.y);
    }
}

/// Puts the helper there, or as near as fits on that screen.
fn put(q: &WebviewWindow, x: i32, y: i32) {
    let screens = q.available_monitors().unwrap_or_default();
    let on = screens.iter().find(|m| {
        let (p, s) = (m.position(), m.size());
        x >= p.x && x < p.x + s.width as i32 && y >= p.y && y < p.y + s.height as i32
    });
    let (mut x, mut y) = (x, y);
    if let Some(m) = on.or(screens.first()) {
        let (area, scale) = (m.work_area(), m.scale_factor());
        let tall = q.outer_size().map(|s| s.height as i32).unwrap_or(0).max((260.0 * scale) as i32);
        let (left, top) = (area.position.x, area.position.y);
        x = x.min(left + area.size.width as i32 - (QUICK.0 * scale) as i32 - 8).max(left + 8);
        y = y.min(top + area.size.height as i32 - tall - 8).max(top + 8);
    }
    let _ = q.set_position(PhysicalPosition::new(x, y));
}

fn toggle_quick(app: &AppHandle) {
    if let Some(q) = app.get_webview_window("quick") {
        if q.is_visible().unwrap_or(false) {
            let _ = q.hide();
        } else {
            beside_pointer(app, &q);
            let _ = q.show();
            let _ = q.set_focus();
            let _ = q.emit("quick-shown", ());
        }
        return;
    }
    let built = WebviewWindowBuilder::new(app, "quick", WebviewUrl::App("index.html?quick=1".into()))
        .title("Ask Propelo").inner_size(QUICK.0, 300.0).resizable(false).decorations(false).transparent(true).shadow(false)
        .always_on_top(true).skip_taskbar(true).visible_on_all_workspaces(true).visible(false).build();
    if let Ok(q) = built {
        beside_pointer(app, &q);
        let _ = q.show();
        beside_pointer(app, &q); // some systems choose a place of their own the first time a window is shown
        let _ = q.set_focus();
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let state = Rt {
        token: new_token(),
        port: Mutex::new(None),
        child: Mutex::new(None),
        client: reqwest::Client::builder().no_proxy().connect_timeout(Duration::from_secs(5)).build().expect("http client"),
        started: Instant::now(),
        runtime_ready_ms: Mutex::new(None),
        shortcut_ok: Mutex::new(false),
        quitting: AtomicBool::new(false),
        restarts: Mutex::new(Vec::new()),
        runtime_error: Mutex::new(None),
    };
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show_main(app)))
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _shortcut, event| {
                    if event.state() == ShortcutState::Pressed {
                        toggle_quick(app);
                    }
                })
                .build(),
        )
        .manage(state)
        .manage(Ears(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![rt, rt_stream, app_info, open_main, hide_quick, fit_quick, set_wake, set_talk, set_notch, notch_shape, notch_keys, notch_open, fit_notch, mic_start, mic_stop, save_text, ui_ready])
        .setup(|app| {
            let handle = app.handle().clone();
            if let Err(e) = start_runtime(&handle) {
                eprintln!("Propelo: {e}");
            }
            // Another app may already own the shortcut. That is reported in Settings, not treated as a failure.
            let ok = app.global_shortcut().register(SHORTCUT).is_ok();
            *app.state::<Rt>().shortcut_ok.lock().unwrap() = ok;

            let woken = handle.clone();
            let talk = talking(handle.clone());
            wake::start(move |press| {
                if press != wake::Press::Tap {
                    let _ = talk.send(press);
                    return;
                }
                if let Ok(path) = std::env::var("PROPELO_SMOKE_FILE") {
                    let _ = std::fs::write(format!("{path}.woke"), "1"); // the build check tapped the key for real
                }
                let app = woken.clone();
                let _ = woken.run_on_main_thread(move || toggle_quick(&app));
            });

            let open = MenuItem::with_id(app, "open", "Open Propelo", true, None::<&str>)?;
            let quick = MenuItem::with_id(app, "quick", "Quick question", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit Propelo", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quick, &quit])?;
            let mut tray = TrayIconBuilder::with_id("propelo").tooltip("Propelo").menu(&menu).on_menu_event(|app, e| match e.id().as_ref() {
                "open" => show_main(app),
                "quick" => toggle_quick(app),
                "quit" => app.exit(0),
                _ => {}
            });
            if let Some(icon) = app.default_window_icon() {
                tray = tray.icon(icon.clone());
            }
            let _ = tray.build(app); // a desktop without a tray still gets the window and the shortcut
            Ok(())
        })
        .on_window_event(|window, event| {
            // While Command wakes Propelo, closing the main window only puts it away: the icon stays in the menu bar or
            // the notification area, and Quit is there. With that turned off, closing quits everything.
            if window.label() == "main" {
                if let WindowEvent::CloseRequested { api, .. } = event {
                    if wake::supported() && wake::ON.load(Ordering::Relaxed) {
                        api.prevent_close();
                        let _ = window.hide();
                    } else {
                        window.app_handle().exit(0);
                    }
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("Propelo could not start");
    app.run(|app, event| match event {
        RunEvent::Exit => stop_runtime(app),
        #[cfg(target_os = "macos")]
        RunEvent::Reopen { .. } => show_main(app), // its icon in the Dock was clicked
        _ => {}
    });
}
