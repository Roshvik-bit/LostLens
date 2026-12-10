import uuid
from pathlib import Path
from typing import Protocol

import httpx

from app.core.config import get_settings

ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGES_PER_REPORT = 5


class StorageError(Exception):
    """Raised when an image storage operation fails."""


def detect_image_mime(data: bytes) -> str | None:
    """Validate actual image content via magic bytes, not filename or declared MIME."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class StorageProvider(Protocol):
    def save(self, data: bytes, mime_type: str) -> str: ...
    def read(self, storage_path: str) -> bytes: ...
    def delete(self, storage_path: str) -> None: ...


class LocalStorageProvider:
    """Stores uploaded images in a private local directory outside frontend/public."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or (Path(__file__).resolve().parents[2] / "storage" / "uploads")
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, mime_type: str) -> str:
        ext = ALLOWED_IMAGE_TYPES[mime_type]
        object_key = f"{uuid.uuid4().hex}{ext}"
        target = self.base_dir / object_key
        target.write_bytes(data)
        return object_key

    def read(self, storage_path: str) -> bytes:
        safe_name = Path(storage_path).name
        target = self.base_dir / safe_name
        if not target.exists():
            raise FileNotFoundError(safe_name)
        return target.read_bytes()

    def delete(self, storage_path: str) -> None:
        safe_name = Path(storage_path).name
        target = self.base_dir / safe_name
        if target.exists():
            target.unlink()


class SupabaseStorageProvider:
    """Stores report images in a private Supabase Storage bucket using service-role auth."""

    def __init__(
        self,
        *,
        supabase_url: str,
        service_role_key: str,
        bucket: str = "lostlens-images",
        http_client: httpx.Client | None = None,
    ) -> None:
        self.supabase_url = supabase_url.rstrip("/")
        self.service_role_key = service_role_key
        self.bucket = bucket
        self._client = http_client or httpx.Client(timeout=15.0)

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.service_role_key}",
            "apikey": self.service_role_key,
        }
        if extra:
            headers.update(extra)
        return headers

    def save(self, data: bytes, mime_type: str) -> str:
        ext = ALLOWED_IMAGE_TYPES[mime_type]
        object_key = f"{uuid.uuid4().hex}{ext}"
        url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{object_key}"
        try:
            resp = self._client.post(
                url,
                content=data,
                headers=self._headers({"Content-Type": mime_type, "x-upsert": "false"}),
            )
        except httpx.HTTPError as exc:
            raise StorageError(f"Supabase upload transport error ({type(exc).__name__})") from exc
        if resp.status_code not in (200, 201):
            raise StorageError(f"Supabase upload failed ({resp.status_code})")
        return object_key

    def read(self, storage_path: str) -> bytes:
        safe_name = Path(storage_path).name
        url = f"{self.supabase_url}/storage/v1/object/authenticated/{self.bucket}/{safe_name}"
        try:
            resp = self._client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise StorageError(f"Supabase download transport error ({type(exc).__name__})") from exc
        body_text = (getattr(resp, "text", "") or "").lower()
        if resp.status_code == 404 or (
            resp.status_code == 400 and ("not_found" in body_text or "not found" in body_text)
        ):
            raise FileNotFoundError(safe_name)
        if resp.status_code != 200:
            raise StorageError(f"Supabase download failed ({resp.status_code})")
        return resp.content

    def create_signed_url(self, storage_path: str, expires_in: int = 120) -> str:
        safe_name = Path(storage_path).name
        url = f"{self.supabase_url}/storage/v1/object/sign/{self.bucket}/{safe_name}"
        try:
            resp = self._client.post(
                url,
                json={"expiresIn": expires_in},
                headers=self._headers({"Content-Type": "application/json"}),
            )
        except httpx.HTTPError as exc:
            raise StorageError(f"Supabase signed URL transport error ({type(exc).__name__})") from exc
        if resp.status_code != 200:
            raise StorageError(f"Supabase signed URL generation failed ({resp.status_code})")
        signed_path = resp.json().get("signedURL") or resp.json().get("signedUrl")
        if not signed_path:
            raise StorageError("Missing signedURL in Supabase response")
        if signed_path.startswith("http"):
            return signed_path
        return f"{self.supabase_url}/storage/v1{signed_path}"

    def delete(self, storage_path: str) -> None:
        safe_name = Path(storage_path).name
        url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{safe_name}"
        try:
            resp = self._client.delete(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise StorageError(f"Supabase delete transport error ({type(exc).__name__})") from exc
        if resp.status_code not in (200, 204, 404):
            raise StorageError(f"Supabase delete failed ({resp.status_code})")


def get_storage_provider() -> StorageProvider:
    settings = get_settings()
    mode = settings.storage_provider.lower()
    if mode == "supabase" or (
        mode == "auto" and settings.supabase_url and settings.supabase_service_role_key
    ):
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise StorageError("Supabase storage selected without credentials")
        return SupabaseStorageProvider(
            supabase_url=settings.supabase_url,
            service_role_key=settings.supabase_service_role_key,
            bucket=settings.supabase_storage_bucket,
        )
    return LocalStorageProvider()
