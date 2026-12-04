"""Read one authenticated upload without unbounded request parsing."""

from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser


class UploadError(Exception):
    def __init__(self, status: int, code: str):
        self.status, self.code = status, code


class UploadLimit(MultiPartException):
    pass


async def read_upload(request, limit: int, media_types: set[str]) -> bytes:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    multipart = media_type == "multipart/form-data"
    if not multipart and media_type not in media_types:
        raise UploadError(415, "unsupported_media")
    body_limit = limit + 16384 if multipart else limit

    async def bounded():
        received = 0
        async for chunk in request.stream():
            received += len(chunk)
            if received > body_limit:
                raise UploadLimit("Upload exceeds the size limit.")
            yield chunk

    try:
        if not multipart:
            return b"".join([chunk async for chunk in bounded()])
        form = await MultiPartParser(request.headers, bounded(), max_files=1, max_fields=0).parse()
        try:
            upload = form.get("file")
            if not isinstance(upload, UploadFile):
                raise UploadError(422, "missing_file")
            data = await upload.read(limit + 1)
            if len(data) > limit:
                raise UploadLimit("Upload exceeds the size limit.")
            return data
        finally:
            await form.close()
    except UploadLimit:
        raise UploadError(413, "upload_too_large") from None
    except (MultiPartException, MultipartParseError):
        raise UploadError(422, "invalid_upload") from None
