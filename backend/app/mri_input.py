from struct import Struct
from typing import TYPE_CHECKING, Literal

from .baseline import BASELINE_METADATA

if TYPE_CHECKING:
    from numpy import ndarray


class UploadError(ValueError):
    def __init__(self, status_code: Literal[400, 413, 415, 422], detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# Restrict the native decoder to the dataset's classic RGB strip layout.
# The optional metadata tags below carry text or resolution, not image pointers.
_ALLOWED_TAGS = {
    256, 257, 258, 259, 262, 270, 273, 274, 277, 278, 279,
    282, 283, 284, 296, 305, 306, 315, 317, 339,
}
_TYPE_WIDTHS = {2: 1, 3: 2, 4: 4, 5: 8}
_LIST_TAGS = {258, 273, 279, 339}


def _malformed() -> UploadError:
    return UploadError(400, "Malformed or corrupted TIFF")


def _preflight_tiff(data: bytes) -> None:
    if not data:
        raise UploadError(400, "Empty upload")
    endian = {b"II": "<", b"MM": ">"}.get(data[:2])
    if endian is None:
        raise UploadError(415, "Unsupported file format; expected TIFF")

    short = Struct(endian + "H")
    long = Struct(endian + "I")
    entry = Struct(endian + "HHI4s")
    if len(data) < 4:
        raise _malformed()
    magic = short.unpack_from(data, 2)[0]
    if magic == 43:
        raise UploadError(415, "BigTIFF is unsupported")
    if magic != 42:
        raise UploadError(415, "Unsupported file format; expected TIFF")
    if len(data) < 8:
        raise _malformed()

    directory = long.unpack_from(data, 4)[0]
    if not 8 <= directory <= len(data) - 2:
        raise _malformed()
    count = short.unpack_from(data, directory)[0]
    end = directory + 2 + count * entry.size
    if count == 0 or end + 4 > len(data):
        raise _malformed()
    next_directory = long.unpack_from(data, end)[0]
    if next_directory:
        if not 8 <= next_directory <= len(data) - 2:
            raise _malformed()
        raise UploadError(415, "Multipage TIFF is unsupported")

    values: dict[int, tuple[int, ...]] = {}
    occupied = [(0, 8), (directory, end + 4)]
    for tag, field_type, field_count, inline in entry.iter_unpack(data[directory + 2:end]):
        if tag not in _ALLOWED_TAGS:
            raise UploadError(415, "Unsupported TIFF tag or layout")
        width = _TYPE_WIDTHS.get(field_type)
        if width is None or field_count == 0 or tag in values:
            raise _malformed()
        field_size = field_count * width
        if field_size > 4:
            offset = long.unpack(inline)[0]
            if offset < 8 or offset + field_size > len(data):
                raise _malformed()
            occupied.append((offset, offset + field_size))
        else:
            offset = None

        if tag in {270, 305, 306, 315, 282, 283}:
            expected_type = 5 if tag in {282, 283} else 2
            if field_type != expected_type or (expected_type == 5 and field_count != 1):
                raise _malformed()
            values[tag] = ()
            continue

        if field_type not in (3, 4):
            raise _malformed()
        if field_count > (256 if tag in _LIST_TAGS else 1):
            raise _malformed()
        field = inline[:field_size] if offset is None else data[offset:offset + field_size]
        item_struct = short if field_type == 3 else long
        values[tag] = tuple(item[0] for item in item_struct.iter_unpack(field))

    height, width, channels = BASELINE_METADATA.input_contract.shape
    if not {256, 257, 262, 273, 279}.issubset(values):
        raise _malformed()
    if (values[257], values[256], values.get(277, (1,))) != ((height,), (width,), (channels,)):
        raise UploadError(422, "Expected a 256 x 256 image with 3 channels")
    if values.get(258) != (8,) * channels or values.get(339, (1,) * channels) != (1,) * channels:
        raise UploadError(422, "Expected uint8 TIFF samples")

    compression = values.get(259, (1,))[0]
    predictor = values.get(317, (1,))[0]
    if (
        values[262] != (2,) or values.get(284, (1,)) != (1,)
        or values.get(274, (1,)) != (1,)
        or compression not in (1, 5)
        or predictor not in ((1,) if compression == 1 else (1, 2))
    ):
        raise UploadError(415, "Unsupported TIFF tag or layout")

    rows_per_strip = values.get(278, (height,))[0]
    if not 1 <= rows_per_strip <= height:
        raise UploadError(415, "Unsupported TIFF tag or layout")
    strip_count = (height + rows_per_strip - 1) // rows_per_strip
    offsets, sizes = values[273], values[279]
    if len(offsets) != strip_count or len(sizes) != strip_count:
        raise _malformed()
    for index, (offset, size) in enumerate(zip(offsets, sizes, strict=True)):
        expected_rows = min(rows_per_strip, height - index * rows_per_strip)
        if size == 0 or offset < 8 or offset + size > len(data):
            raise _malformed()
        # Dataset writers may pad the final strip up to RowsPerStrip.
        if compression == 1 and size not in (
            expected_rows * width * channels, rows_per_strip * width * channels
        ):
            raise _malformed()
        occupied.append((offset, offset + size))

    occupied.sort()
    if any(left[1] > right[0] for left, right in zip(occupied, occupied[1:])):
        raise _malformed()


def decode_mri_tiff(data: bytes, max_bytes: int) -> "ndarray":
    if len(data) > max_bytes:
        raise UploadError(413, "Upload exceeds the configured file size limit")
    _preflight_tiff(data)

    import cv2
    import numpy as np

    try:
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    except cv2.error:
        raise _malformed() from None
    if image is None:
        raise _malformed()
    contract = BASELINE_METADATA.input_contract
    if image.shape != contract.shape or image.dtype.name != contract.dtype:
        raise UploadError(422, "Decoded image does not match the baseline input contract")
    return image
