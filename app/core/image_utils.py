import base64
from pathlib import Path
from typing import Optional
from stl import mesh

class ImageUtils:

    def encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as f:
            return base64.standard_b64encode(f.read()).decode("utf-8")

    def build_image_message(self, image_path: str, role: str) -> dict:
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": self._get_media_type(image_path),
                "data": self.encode_image(image_path),
            },
            # Note for Claude about this image
            "role_hint": role
        }

    # ── STL Processing ──────────────────────────────

    def extract_stl_properties(self, stl_path: str) -> Optional[dict]:
        try:

            m = mesh.Mesh.from_file(stl_path)

            x = float(m.x.max() - m.x.min())
            y = float(m.y.max() - m.y.min())
            z = float(m.z.max() - m.z.min())

            h_w = round(y / x, 2) if x else 1.0
            d_w = round(z / x, 2) if x else 1.0

            return {
                "height_to_width_ratio": h_w,
                "depth_to_width_ratio":  d_w,
                "shape_profile":         self._classify_shape(h_w),
                "flatness":              self._classify_flatness(d_w),
                "detail_level":          self._classify_detail(len(m.vectors))
            }
        except Exception as e:
            print(f"STL processing failed for {stl_path}: {e}")
            return None

    def format_stl_context(self, stl_path: str) -> str:
        props = self.extract_stl_properties(stl_path)
        if not props:
            return ""

        return f"""
[3D_MODEL_ANALYSIS]
Shape profile: {props['shape_profile']}
Flatness: {props['flatness']}
Detail level: {props['detail_level']}
Height-to-width ratio: {props['height_to_width_ratio']}
Depth-to-width ratio: {props['depth_to_width_ratio']}
Note: ratios are scale-independent proportions only.
Actual size must be confirmed by user.
[3D_MODEL_ANALYSIS_END]
"""

    def _classify_shape(self, h_w: float) -> str:
        if h_w > 1.5:
            return "tall_vertical"
        elif h_w < 0.67:
            return "wide_horizontal"
        return "balanced"

    def _classify_flatness(self, d_w: float) -> str:
        if d_w < 0.3:
            return "very_flat"
        elif d_w < 0.6:
            return "moderate_depth"
        return "three_dimensional"

    def _classify_detail(self, triangle_count: int) -> str:
        if triangle_count < 500:
            return "simple"
        elif triangle_count < 2000:
            return "moderate"
        return "detailed"

    def _get_media_type(self, image_path: str) -> str:
        suffix = Path(image_path).suffix.lower()
        return {
            ".jpg":  "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png":  "image/png",
            ".gif":  "image/gif",
            ".webp": "image/webp"
        }.get(suffix, "image/jpeg")
