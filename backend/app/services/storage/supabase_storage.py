import os
from pathlib import Path
from typing import Optional, Tuple
import httpx
from app.config.settings import settings

_LOCAL_UPLOAD_DIR = Path(__file__).resolve().parents[3] / "uploads"
_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "documents")
_STORAGE_TIMEOUT = 15.0


class SupabaseStorageService:
    """Uploads, downloads, and deletes raw files in Supabase Storage with 15s timeout and local fallback."""

    @staticmethod
    def _headers() -> dict:
        key = (settings.SUPABASE_SERVICE_ROLE_KEY or "").strip()
        return {
            "Authorization": f"Bearer {key}",
            "apikey": key,
        }

    @staticmethod
    def save_file(file_id: str, filename: str, content_bytes: bytes, content_type: str = "application/octet-stream") -> str:
        """Saves bytes to Supabase Storage (timeout=15s) or local uploads/ fallback. Returns storage_url."""
        safe_name = os.path.basename(filename or "document.bin")
        _LOCAL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        local_path = _LOCAL_UPLOAD_DIR / f"{file_id}_{safe_name}"
        local_path.write_bytes(content_bytes)

        base_url = (settings.SUPABASE_URL or "").strip().rstrip("/")
        service_key = (settings.SUPABASE_SERVICE_ROLE_KEY or "").strip()
        if base_url and service_key:
            object_path = f"{file_id}/{safe_name}"
            upload_url = f"{base_url}/storage/v1/object/{_STORAGE_BUCKET}/{object_path}"
            try:
                headers = {
                    **SupabaseStorageService._headers(),
                    "Content-Type": content_type or "application/octet-stream",
                    "x-upsert": "true",
                }
                with httpx.Client(timeout=_STORAGE_TIMEOUT) as client:
                    res = client.post(upload_url, content=content_bytes, headers=headers)
                    if res.status_code in (200, 201):
                        return f"supabase://{_STORAGE_BUCKET}/{object_path}"
                    print(f"[STORAGE WARNING] Supabase upload returned {res.status_code}: {res.text[:150]}")
            except Exception as err:
                print(f"[STORAGE WARNING] Supabase upload failed ({err}); using local copy.")

        return f"/storage/{file_id}_{safe_name}"

    @staticmethod
    def load_file(file_id: str, filename: str, storage_url: Optional[str]) -> Optional[bytes]:
        """Loads file bytes from local cache or Supabase Storage (timeout=15s)."""
        safe_name = os.path.basename(filename or "document.bin")
        local_path = _LOCAL_UPLOAD_DIR / f"{file_id}_{safe_name}"
        if local_path.exists():
            return local_path.read_bytes()

        if storage_url and storage_url.startswith("supabase://"):
            rest = storage_url[len("supabase://"):]
            base_url = (settings.SUPABASE_URL or "").strip().rstrip("/")
            if base_url and settings.SUPABASE_SERVICE_ROLE_KEY:
                download_url = f"{base_url}/storage/v1/object/{rest}"
                try:
                    with httpx.Client(timeout=_STORAGE_TIMEOUT) as client:
                        res = client.get(download_url, headers=SupabaseStorageService._headers())
                        if res.status_code == 200:
                            return res.content
                except Exception as err:
                    print(f"[STORAGE WARNING] Supabase download failed: {err}")
        return None

    @staticmethod
    def delete_file(file_id: str, filename: str, storage_url: Optional[str]) -> None:
        """Removes file from local uploads/ and Supabase Storage (timeout=10s)."""
        safe_name = os.path.basename(filename or "document.bin")
        local_path = _LOCAL_UPLOAD_DIR / f"{file_id}_{safe_name}"
        if local_path.exists():
            try:
                local_path.unlink()
            except Exception:
                pass

        if storage_url and storage_url.startswith("supabase://"):
            rest = storage_url[len("supabase://"):]
            base_url = (settings.SUPABASE_URL or "").strip().rstrip("/")
            if base_url and settings.SUPABASE_SERVICE_ROLE_KEY:
                del_url = f"{base_url}/storage/v1/object/{rest}"
                try:
                    with httpx.Client(timeout=10.0) as client:
                        client.delete(del_url, headers=SupabaseStorageService._headers())
                except Exception as err:
                    print(f"[STORAGE WARNING] Supabase delete failed: {err}")
