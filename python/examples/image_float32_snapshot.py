#!/usr/bin/env python3
"""Copy synthetic binary32 bytes and use them after all native owners close."""

import argparse
import os
from pathlib import Path

from ams_mel import common, ir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--byte-order", choices=("little", "big"), default="little")
    order = ir.PixelByteOrder[parser.parse_args().byte_order.upper()]
    suffix = "binary32" if order is ir.PixelByteOrder.LITTLE else "big"
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    config = ir.ImageConfig.new(
        common.UciId(bytes(range(16)), "image"),
        common.UciId(bytes(range(240, 256)), "platform"),
        common.ComponentLocation(0, 0, 0, "station", "mock"),
        buffer_count=1, buffer_size=49, queue_capacity=2,
    )
    agreement = ir.ImageAcquisitionAgreement(
        profile=ir.PixelStorageProfile.TIGHT_F32, bit_depth=32,
        byte_order=order, alignment=ir.PixelBitAlignment.FULL,
    )
    # This mock queues one frame synchronously at Start.
    with ir.Session.open(provider, f"registration020-acquisition-f32-pixel-{suffix}", "") as session:
        with session.open_image_stream_with_agreement(config, agreement) as image:
            image.start()
            image.stop()
            frames = []
            while True:
                try:
                    frames.append(image.receive_representation_snapshot(0))
                except common.MelError as error:
                    if error.kind is not common.ErrorKind.STREAM_STOPPED:
                        raise
                    break
    common.shutdown(5000)

    snapshot, = frames
    representation = snapshot.representation
    if (representation != ir.ImageRepresentation(agreement, snapshot.width * 4)
            or (snapshot.width, snapshot.height, snapshot.bits_per_pixel, snapshot.number_of_bands) != (4, 3, 32, 1)
            or snapshot.pixel_format is not ir.PixelFormat.MONO
            or len(snapshot.pixels) != snapshot.width * snapshot.height * 4):
        raise RuntimeError("unexpected mock representation or payload size")
    print(f"{snapshot.width}x{snapshot.height} Float32 {order.name} after cleanup: {snapshot.pixels.hex()}")


if __name__ == "__main__":
    main()
