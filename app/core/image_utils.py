import base64
from pathlib import Path

class ImageUtils:

    def encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as f:
            return base64.standard_b64encode(f.read()).decode("utf-8")

    def build_image_message(self, image_path: str, role: str) -> dict:
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": self.encode_image(image_path),
            },
            # Note for Claude about this image
            "role_hint": role
        }
