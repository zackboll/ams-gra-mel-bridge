#!/usr/bin/env python3
"""Receive and release one opaque Image checkout from the compiled IR mock."""

import os
from pathlib import Path

from ams_mel import (
    ChannelOperationError,
    CommandReturn,
    ComponentLocation,
    ErrorKind,
    ImageControlConfig,
    ReturnCompleted,
    Session,
    UciId,
)


def main() -> None:
    mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = ImageControlConfig(
        UciId(bytes(range(16)), "mock Image"),
        UciId(bytes(range(16, 32)), "mock platform"),
        ComponentLocation(0.0, 0.0, 0.0, "mock station", "mock system"),
    )
    with Session.open(mock, "checkout021-normal", "") as session:
        image = session.open_image_control(config)  # control-only: no pixel buffers
        # One-shot installation, before the first Start: 2 queued, 3 outstanding.
        receiver = image.open_checkout_receiver(2, 3)
        view = image.channel_view()
        buffer = session.open_host_buffer(16, context=-20)  # application-owned storage
        view.register_buffer(buffer)
        image.start()  # explicit; installing the receiver never starts the Image

        # This compiled mock deliberately delivers onImage during KeepAlive.
        # Real cameras need not deliver any image in response to KeepAlive.
        trigger = view.send_keepalive()
        try:
            if trigger.wait(1000) != ReturnCompleted(CommandReturn.SUCCESS):
                raise RuntimeError("mock KeepAlive failed")
        finally:
            trigger.close()
        lease = receiver.receive(1000)  # opaque release obligation, not pixels
        if receiver.counters().checkouts_accepted != 1:
            raise RuntimeError("expected one accepted checkout")

        view.disable()
        try:
            view.unregister_buffer(buffer)
        except ChannelOperationError as error:  # an outstanding lease blocks unregister
            if error.kind is not ErrorKind.PROVIDER_FAILED:
                raise
        else:
            raise RuntimeError("unregister succeeded while a lease was outstanding")
        lease.close()  # explicit release; raises CheckoutReleaseError on failure
        if receiver.counters().releases_succeeded != 1:
            raise RuntimeError("expected one successful release")
        receiver.close()  # take counters first; Close drains anything still queued
        view.unregister_buffer(buffer)
        buffer.close()
        image.close()
        view.close()
    print("checkout released; application Buffer unregistered")


if __name__ == "__main__":
    main()
