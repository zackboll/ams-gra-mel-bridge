#!/usr/bin/env python3
"""Register standalone host storage on the compiled IR Scheduling mock."""

import os
from pathlib import Path

from ams_mel import BufferFlag, ComponentLocation, SchedulingConfig, Session, UciId


def main() -> None:
    mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = SchedulingConfig.new(
        UciId(bytes(range(16)), "mock Scheduling"),
        UciId(bytes(range(16, 32)), "mock platform"),
        ComponentLocation(0.0, 0.0, 0.0, "mock station", "mock system"),
    )
    with Session.open(mock, "registration020-normal", "") as session:
        with session.open_scheduling_channel(config) as channel:
            with session.open_host_buffer(16, context=-20) as buffer:
                with channel.channel_view() as view:
                    payload = bytes(range(16))
                    buffer.write_storage(0, payload)
                    buffer.set_flags((BufferFlag.HOST,))
                    view.register_buffer(buffer)
                    # Scheduling permits Enable with a known registration.
                    channel.enable()
                    view.disable()
                    view.unregister_buffer(buffer)
                    if buffer.read_storage(0, 16) != payload:
                        raise RuntimeError("the host storage did not round-trip")
    print("Scheduling Buffer unregistered; host storage verified")


if __name__ == "__main__":
    main()
