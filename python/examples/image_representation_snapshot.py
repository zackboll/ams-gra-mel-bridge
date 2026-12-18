#!/usr/bin/env python3
"""Copy synthetic Mono12 bytes and inspect the representation after teardown."""

import os
from pathlib import Path

from ams_mel import common, ir


def main() -> None:
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = ir.ImageConfig.new(
        common.UciId(bytes(range(16)), "image"),
        common.UciId(bytes(range(240, 256)), "platform"),
        common.ComponentLocation(0, 0, 0, "station", "mock"),
        buffer_count=1, buffer_size=12, queue_capacity=2,
    )
    agreement = ir.ImageAcquisitionAgreement(
        ir.PixelStorageProfile.TIGHT_U16, 12, ir.PixelByteOrder.BIG, ir.PixelBitAlignment.MSB,
    )
    with ir.Session.open(provider, "registration020-acquisition-u12-pixel-exact", "") as session:
        with session.open_image_stream_with_agreement(config, agreement) as image:
            image.start()
            snapshot = image.receive_representation_snapshot(1000)
    common.shutdown(5000)

    representation = snapshot.representation
    if (representation != ir.ImageRepresentation(agreement, 6) or snapshot.bits_per_pixel != 16
            or snapshot.pixels != bytes(range(32, 44))):
        raise RuntimeError("unexpected mock representation or byte payload")
    print(f"{snapshot.width}x{snapshot.height} Mono{representation.admitted.bit_depth} "
          f"after cleanup: {snapshot.pixels.hex()}")


if __name__ == "__main__":
    main()
