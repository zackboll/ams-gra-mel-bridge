#!/usr/bin/env python3
"""Receive a synthetic StackedImage header and use it after native cleanup."""

import os
from pathlib import Path

from ams_mel import common, ir


def main() -> None:
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = ir.StackedConfig(
        common.UciId(bytes(range(16)), "stack channel"),
        common.UciId(bytes(range(240, 256)), "platform"),
        common.ComponentLocation(0, 0, 0, "station", "mock"),
    )
    with ir.Session.open(provider, "stack-listener:rich", "") as session:
        with session.open_stacked_channel_with_listener(config, 2) as channel:
            with channel.channel_view() as view, session.open_host_buffer(32, 17) as buffer:
                with view.open_comms_metadata(1) as metadata:
                    view.register_buffer(buffer)
                    try:
                        channel.enable()
                        view.disable()
                        headers = []
                        while True:
                            try:
                                headers.append(channel.receive_header(0))
                            except common.MelError as error:
                                if error.kind is not common.ErrorKind.STREAM_STOPPED:
                                    raise
                                break
                        report = metadata.receive(0)
                    finally:
                        view.disable()
                        view.unregister_buffer(buffer)
    common.shutdown(5000)

    header, = headers
    if header.stack_id != 17 or report != ir.CommsTestReport(0xABCDEF01, 0xFEDCBA98):
        raise RuntimeError("unexpected synthetic header or communication report")
    print(f"Stack {header.stack_id} after cleanup: {header.activity_id.descriptive_label}")


if __name__ == "__main__":
    main()
