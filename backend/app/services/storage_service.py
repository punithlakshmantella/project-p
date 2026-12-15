"""S3 object storage service with server-side encryption and short-lived presigned URLs."""

import hashlib
import hmac
import time
from typing import Any

from app.config import Settings


class StorageService:
    def __init__(self, s3_client: Any, settings: Settings, use_local_proxy: bool = False) -> None:
        self._s3 = s3_client
        self._settings = settings
        self._use_local_proxy = use_local_proxy

    def build_key(self, user_id: str, image_id: str, ext: str) -> str:
        return f"uploads/{user_id}/{image_id}.{ext}"

    def upload_image(self, key: str, data: bytes, content_type: str) -> None:
        self._s3.put_object(
            Bucket=self._settings.s3_bucket_name,
            Key=key,
            Body=data,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )

    def delete_image(self, key: str) -> None:
        self._s3.delete_object(Bucket=self._settings.s3_bucket_name, Key=key)

    def get_object_bytes(self, key: str) -> tuple[bytes, str]:
        resp = self._s3.get_object(Bucket=self._settings.s3_bucket_name, Key=key)
        return resp["Body"].read(), resp.get("ContentType", "application/octet-stream")

    def sign_proxy_token(self, key: str, exp: int) -> str:
        msg = f"{key}:{exp}".encode()
        secret = self._settings.jwt_secret_key.encode("utf-8")
        return hmac.new(secret, msg, hashlib.sha256).hexdigest()

    def verify_proxy_token(self, key: str, exp: int, sig: str) -> bool:
        if exp < int(time.time()):
            return False
        expected = self.sign_proxy_token(key, exp)
        return hmac.compare_digest(expected, sig)

    def get_presigned_url(self, key: str) -> str:
        if self._use_local_proxy:
            exp = int(time.time()) + self._settings.s3_presign_expiry_seconds
            sig = self.sign_proxy_token(key, exp)
            return f"/api/mock-s3?key={key}&exp={exp}&sig={sig}"
        return self._s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._settings.s3_bucket_name, "Key": key},
            ExpiresIn=self._settings.s3_presign_expiry_seconds,
        )
