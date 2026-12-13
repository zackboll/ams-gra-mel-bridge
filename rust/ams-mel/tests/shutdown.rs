use ams_mel::{shutdown, ErrorKind, Session};
use std::path::Path;

// This integration test has a separate process: shutdown is irreversible.
#[test]
fn shutdown_refuses_new_opens_and_waits_for_existing_owners() {
    let dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR").expect("mock provider directory");
    let path = Path::new(&dir).join("libmock_ir_provider.so");
    let session = Session::open(&path, "shutdown", "").expect("mock session");
    assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert!(matches!(
        Session::open(&path, "shutdown", ""),
        Err(ref e) if e.kind() == &ErrorKind::LibraryLoadFailed
    ));
    session.close().expect("close after timeout");
    ams_mel_rf::shutdown(10_000).expect("RF shutdown sees the same fence");
    shutdown(0).expect("repeat successful shutdown");
}
