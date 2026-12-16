use parking_lot::Mutex;
use pyo3::Python;
use std::future::Future;
use std::process;
use std::sync::{Arc, OnceLock};
use std::thread::{self, JoinHandle};
use tokio::runtime::Handle;
use tokio::sync::oneshot;
use tokio::task::JoinHandle as TokioJoinHandle;

/// Global `TokioThread` instance
static GLOBAL_TOKIO_THREAD: OnceLock<TokioThread> = OnceLock::new();

/// Get or initialize the global `TokioThread` instance
pub fn get_tokio_thread() -> &'static TokioThread {
    GLOBAL_TOKIO_THREAD.get_or_init(TokioThread::new)
}

/// A dedicated OS thread running a Tokio runtime with '`current_thread`' flavor.
///
/// This struct spawns an OS thread that creates a Tokio runtime and blocks on
/// `std::future::pending()` indefinitely. Futures can be spawned onto this runtime
/// from the main thread using the `spawn()` method.
pub struct TokioThread {
    handle: Arc<Handle>,
    running: Mutex<Option<(oneshot::Sender<()>, JoinHandle<()>)>>,
    pid: u32,
}

impl TokioThread {
    /// Creates a new `TokioThread` with a dedicated OS thread running a Tokio runtime.
    #[expect(
        clippy::expect_used,
        reason = "initialization-time panics; used with OnceLock::get_or_init which requires -> Self"
    )]
    pub fn new() -> Self {
        let (handle_tx, handle_rx) = std::sync::mpsc::channel::<Arc<Handle>>();
        let (shutdown_tx, shutdown_rx) = oneshot::channel::<()>();

        let thread = thread::spawn(move || {
            let rt = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .expect("Failed to create Tokio runtime");

            let handle = Arc::new(rt.handle().clone());

            // Send the handle to the main thread
            handle_tx
                .send(handle)
                .expect("Failed to send runtime handle");

            // Block on shutdown signal
            rt.block_on(async {
                let _ = shutdown_rx.await;
            });
        });

        let handle = handle_rx.recv().expect("Failed to receive runtime handle");

        TokioThread {
            handle,
            running: Mutex::new(Some((shutdown_tx, thread))),
            pid: process::id(),
        }
    }

    /// Spawns a future onto the Tokio runtime running on the dedicated thread.
    pub fn spawn<F>(&self, future: F) -> Option<TokioJoinHandle<F::Output>>
    where
        F: Future + Send + 'static,
        F::Output: Send + 'static,
    {
        let running = self.running.lock();
        running.as_ref().map(|_| self.handle.spawn(future))
    }

    pub fn shutdown(&self, py: Python<'_>) {
        if self.pid != process::id() {
            return;
        }
        let Some((shutdown_tx, thread)) = self.running.lock().take() else {
            return;
        };
        let _ = shutdown_tx.send(());
        py.detach(|| {
            let _ = thread.join();
        });
    }
}

impl Default for TokioThread {
    fn default() -> Self {
        Self::new()
    }
}
