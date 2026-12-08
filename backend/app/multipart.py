from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request
from python_multipart.multipart import parse_options_header
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .mri_input import UploadError

MULTIPART_OVERHEAD_BYTES = 64 * 1024


class SingleFileParser(MultiPartParser):
    complete = False

    def on_end(self) -> None:
        self.complete = True


@asynccontextmanager
async def multipart_upload(request: Request, max_bytes: int) -> AsyncIterator[UploadFile]:
    media_type, _ = parse_options_header(request.headers.get("content-type", ""))
    if media_type.lower() != b"multipart/form-data":
        raise UploadError(415, "Expected multipart/form-data")
    request_limit = max_bytes + MULTIPART_OVERHEAD_BYTES
    declared_size = request.headers.get("content-length")
    if declared_size is not None:
        if not declared_size.isascii() or not declared_size.isdecimal() or len(declared_size) > 20:
            raise UploadError(400, "Invalid Content-Length")
        if int(declared_size) > request_limit:
            raise UploadError(413, "Multipart request exceeds the configured size limit")

    # Count actual ASGI bytes, including chunked uploads, before parsing or spooling.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > request_limit:
            raise UploadError(413, "Multipart request exceeds the configured size limit")
        body.extend(chunk)

    async def checked_stream() -> AsyncIterator[bytes]:
        yield bytes(body)
        # Raise inside Starlette's parser so it also closes unfinished uploads.
        if not parser.complete:
            raise MultiPartException("Incomplete multipart body")

    parser = SingleFileParser(request.headers, checked_stream(), max_files=1, max_fields=0)
    try:
        form = await parser.parse()
    except MultiPartException:
        raise UploadError(400, "Malformed multipart body; expected one file field") from None
    body.clear()
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise UploadError(422, "Expected an uploaded file in the file field")
        yield upload
    finally:
        await form.close()
