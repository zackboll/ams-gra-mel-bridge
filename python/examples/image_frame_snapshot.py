#!/usr/bin/env python3
"""Copy a complete Mono8 frame with the compiled IR mock provider."""

import os
from pathlib import Path

from ams_mel import common, ir


def main() -> None:
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = ir.ImageConfig.new(
        common.UciId(bytes(range(16)), "image"),
        common.UciId(bytes(range(240, 256)), "platform"),
        common.ComponentLocation(0, 0, 0, "station", "mock"),
        buffer_count=3, buffer_size=64, queue_capacity=4,
    )
    with ir.Session.open(provider, "full-frame-rich", "") as session:
        with session.open_image_stream(config) as image:
            image.start()
            snapshot = image.receive_snapshot(1000)
    common.shutdown(5000)

    if snapshot.pixel_format is not ir.PixelFormat.MONO or snapshot.pixels != bytes(range(0xa0, 0xac)):
        raise RuntimeError("unexpected mock Mono8 frame")
    print(f"{snapshot.width}x{snapshot.height} Mono8 after cleanup: {snapshot.pixels.hex()}")


if __name__ == "__main__":
    main()
