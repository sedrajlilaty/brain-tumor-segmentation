import struct
from tempfile import SpooledTemporaryFile

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pytest

from backend.app.core.settings import Settings
from backend.app.main import create_app
from backend.app.mri_input import decode_mri_tiff
from backend.app.multipart import MULTIPART_OVERHEAD_BYTES

URL = "/api/v1/segmentation/validate"


@pytest.fixture
def client():
    with TestClient(create_app(Settings())) as test_client:
        yield test_client


def encode(shape=(256, 256, 3), dtype=np.uint8, compression=5):
    image = np.empty(shape, dtype)
    image[...] = (10, 20, 30) if len(shape) == 3 and shape[2] == 3 else 10
    ok, encoded = cv2.imencode(".tiff", image, [cv2.IMWRITE_TIFF_COMPRESSION, compression])
    assert ok
    return encoded.tobytes(), image


def test_valid_ignores_mime_and_unsafe_filename(client):
    data, original = encode()
    response = client.post(URL, files={"file": ("../../unsafe.exe", data, "application/pdf")})
    assert response.status_code == 200
    assert response.json() == {
        "status": "valid", "detected_format": "tiff", "height": 256, "width": 256,
        "channels": 3, "dtype": "uint8", "compatible": True,
    }
    np.testing.assert_array_equal(decode_mri_tiff(data, len(data)), original)


@pytest.mark.parametrize("data,status", [(b"", 400), (b"II*\x00bad", 400), (b"hello", 415)])
def test_invalid_contents(client, data, status):
    response = client.post(URL, files={"file": ("fake.tiff", data, "image/tiff")})
    assert response.status_code == status
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize(
    ("shape", "dtype"), [((255, 256, 3), np.uint8), ((256, 256), np.uint8), ((256, 256, 3), np.uint16)],
)
def test_incompatible_properties(client, shape, dtype):
    data, _ = encode(shape, dtype)
    assert client.post(URL, files={"file": ("test.tiff", data)}).status_code == 422


def test_corrupt_strip_bounds(client):
    data, _ = encode(compression=1)
    data = bytearray(data)
    directory = struct.unpack_from("<I", data, 4)[0]
    count = struct.unpack_from("<H", data, directory)[0]
    for offset in range(directory + 2, directory + 2 + count * 12, 12):
        if struct.unpack_from("<H", data, offset)[0] == 273:
            strip_table = struct.unpack_from("<I", data, offset + 8)[0]
            struct.pack_into("<I", data, strip_table, len(data) + 1)
            break
    assert client.post(URL, files={"file": ("corrupt.tiff", bytes(data))}).status_code == 400


def test_multipage(client):
    _, original = encode()
    ok, encoded = cv2.imencodemulti(".tiff", [original, original])
    assert ok
    response = client.post(URL, files={"file": ("multi.tiff", encoded.tobytes())})
    assert response.status_code == 415
    assert response.json()["detail"] == "Multipage TIFF is unsupported"


def test_excessive_dimensions_rejected_before_decode(client, monkeypatch):
    # Classic TIFF with a complete directory and an excessive width.
    tags = [(256, 2**31), (257, 256), (262, 2), (273, 8), (279, 1)]
    data = b"II" + struct.pack("<HIH", 42, 8, len(tags))
    data += b"".join(struct.pack("<HHII", tag, 4, 1, value) for tag, value in tags)
    data += struct.pack("<I", 0)

    def unexpected_decode(*args):
        pytest.fail("TIFF reached the native decoder")

    monkeypatch.setattr(cv2, "imdecode", unexpected_decode)
    assert client.post(URL, files={"file": ("large.tiff", data)}).status_code == 422


def test_request_and_file_limits_before_spooling(monkeypatch):
    import backend.app.multipart as multipart

    with TestClient(create_app(Settings(max_upload_bytes=16))) as client:
        response = client.post(URL, files={"file": ("test.tiff", b"x" * 17)})
        assert response.status_code == 413
        assert "file size" in response.json()["detail"]

        def unexpected_parse(*args, **kwargs):
            pytest.fail("Oversized request reached the multipart parser")

        monkeypatch.setattr(multipart.SingleFileParser, "parse", unexpected_parse)
        payload = b"x" * (16 + MULTIPART_OVERHEAD_BYTES + 1)
        headers = {"Content-Type": "multipart/form-data; boundary=test"}
        assert client.post(URL, content=payload, headers=headers).status_code == 413
        assert client.post(URL, content=iter([payload[:20], payload[20:]]), headers=headers).status_code == 413


def test_spooled_uploads_closed_after_success_and_failure(client, monkeypatch):
    import starlette.formparsers

    opened = []

    def track_spool(*args, **kwargs):
        kwargs["max_size"] = 1
        spool = SpooledTemporaryFile(*args, **kwargs)
        opened.append(spool)
        return spool

    monkeypatch.setattr(starlette.formparsers, "SpooledTemporaryFile", track_spool)
    data, _ = encode()
    for payload, status in [(data, 200), (b"bad content", 415)]:
        assert client.post(URL, files={"file": ("test.tiff", payload)}).status_code == status
        assert opened[-1].closed

    truncated = b'--test\r\nContent-Disposition: form-data; name="file"; filename="a.tiff"\r\n\r\ntruncated'
    response = client.post(
        URL, content=truncated, headers={"Content-Type": "multipart/form-data; boundary=test"}
    )
    assert response.status_code == 400
    assert len(opened) == 3 and all(spool.closed for spool in opened)


def test_upload_openapi_and_incorrect_envelopes(client):
    assert client.post(URL, content=b"raw TIFF").status_code == 415
    assert client.post(URL, files={"wrong": ("file", b"content")}).status_code == 422
    assert client.post(URL, files=[("file", ("one", b"a")), ("file", ("two", b"b"))]).status_code == 400
    operation = client.get("/openapi.json").json()["paths"][URL]["post"]
    file_schema = operation["requestBody"]["content"]["multipart/form-data"]["schema"]["properties"]["file"]
    assert file_schema == {"type": "string", "format": "binary"}
    assert {"200", "400", "413", "415", "422"} == operation["responses"].keys()


def test_uncompressed_final_strip_can_include_dataset_padding():
    width = height = 256
    rows_per_strip = 200
    strip_bytes = rows_per_strip * width * 3
    bits_offset = 8 + 2 * strip_bytes
    offsets_offset = bits_offset + 6
    counts_offset = offsets_offset + 8
    directory = counts_offset + 8
    tags = [
        (256, 3, 1, width), (257, 3, 1, height), (258, 3, 3, bits_offset),
        (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 2, offsets_offset),
        (277, 3, 1, 3), (278, 4, 1, rows_per_strip), (279, 4, 2, counts_offset),
    ]
    data = (
        b"II" + struct.pack("<HI", 42, directory)
        + bytes((30, 20, 10)) * (2 * rows_per_strip * width)
        + struct.pack("<3H4I", 8, 8, 8, 8, 8 + strip_bytes, strip_bytes, strip_bytes)
        + struct.pack("<H", len(tags))
        + b"".join(struct.pack("<HHII", *tag) for tag in tags)
        + struct.pack("<I", 0)
    )
    original = np.empty((height, width, 3), np.uint8)
    original[...] = (10, 20, 30)
    np.testing.assert_array_equal(decode_mri_tiff(data, len(data)), original)
