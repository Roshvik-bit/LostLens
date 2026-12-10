from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.services.storage import (
    LocalStorageProvider,
    StorageError,
    SupabaseStorageProvider,
    get_storage_provider,
)


class _FakeHttpClient:
    def __init__(self) -> None:
        self.store: dict[str, bytes] = {}

    def post(self, url: str, content=None, json=None, headers=None):
        if "/object/sign/" in url:
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"signedURL": "/object/sign/lostlens-images/abc.png?token=sig123"},
            )
        key = url.rsplit("/", 1)[-1]
        self.store[key] = content
        return SimpleNamespace(status_code=200)

    def get(self, url: str, headers=None):
        key = url.rsplit("/", 1)[-1]
        if key not in self.store:
            return SimpleNamespace(status_code=404, content=b"")
        return SimpleNamespace(status_code=200, content=self.store[key])

    def delete(self, url: str, headers=None):
        key = url.rsplit("/", 1)[-1]
        self.store.pop(key, None)
        return SimpleNamespace(status_code=200)


def test_supabase_storage_provider_crud_and_signed_url() -> None:
    fake_http = _FakeHttpClient()
    provider = SupabaseStorageProvider(
        supabase_url="https://example.supabase.co",
        service_role_key="fake-service-role",
        bucket="lostlens-images",
        http_client=fake_http,  # type: ignore[arg-type]
    )
    key = provider.save(b"\x89PNG\r\n\x1a\n" + b"1234", "image/png")
    assert "/" not in key
    assert key.endswith(".png")
    assert provider.read(key).startswith(b"\x89PNG")

    signed = provider.create_signed_url(key, expires_in=120)
    assert signed.startswith("https://example.supabase.co/storage/v1/object/sign/")

    provider.delete(key)
    with pytest.raises(FileNotFoundError):
        provider.read(key)


def test_get_storage_provider_selection(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.storage.get_settings",
        lambda: Settings(storage_provider="local"),
    )
    assert isinstance(get_storage_provider(), LocalStorageProvider)

    monkeypatch.setattr(
        "app.services.storage.get_settings",
        lambda: Settings(
            storage_provider="supabase",
            supabase_url=None,
            supabase_service_role_key=None,
        ),
    )
    with pytest.raises(StorageError):
        get_storage_provider()


def test_image_retrieval_and_signed_url_require_auth() -> None:
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    img_id = uuid4()
    assert client.get(f"/api/v1/reports/images/{img_id}").status_code == 401
    assert client.get(f"/api/v1/reports/images/{img_id}/signed-url").status_code == 401


def test_supabase_storage_error_handling() -> None:
    class _FailingHttp:
        def post(self, *args, **kwargs):
            return SimpleNamespace(status_code=500, json=lambda: {})

        def get(self, *args, **kwargs):
            return SimpleNamespace(status_code=500, content=b"")

        def delete(self, *args, **kwargs):
            return SimpleNamespace(status_code=500)

    provider = SupabaseStorageProvider(
        supabase_url="https://example.supabase.co",
        service_role_key="fake-key",
        http_client=_FailingHttp(),  # type: ignore[arg-type]
    )
    with pytest.raises(StorageError):
        provider.save(b"\x89PNG\r\n\x1a\n" + b"1", "image/png")
    with pytest.raises(StorageError):
        provider.read("abc.png")
    with pytest.raises(StorageError):
        provider.create_signed_url("abc.png")
    with pytest.raises(StorageError):
        provider.delete("abc.png")
