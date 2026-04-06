import os
import json
from anthropic import Anthropic
from app.core.image_utils import ImageUtils
from app.models.schemas import JewelrySpec

class LLMService:
    def __init__(self):
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.image_utils = ImageUtils()
        self.model = os.getenv("MODEL_NAME", "claude-sonnet-4-5")

    async def extract_spec(
        self,
        conversation_text: str,
        images: list[dict],
        mode: str,
    ) -> JewelrySpec:
        content = self._build_content(conversation_text, images, mode)

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,
            system=self._system_prompt(mode),
            messages=[{
                "role": "user",
                "content": content
            }]
        )

        raw = response.content[0].text
        print("=== Claude raw response ===")
        print(repr(raw))
        print("===========================")
        
        data = self._parse_response(raw)
        return JewelrySpec(**data)

    def _parse_response(self, raw: str) -> dict:
        # Strip whitespace
        raw = raw.strip()
        
        # Strip markdown code blocks
        if raw.startswith("```"):
            lines = raw.split("\n")
            # Remove first line (```json) and last line (```)
            raw = "\n".join(lines[1:-1])
        
        raw = raw.strip()
        
        if not raw:
            raise ValueError("Claude returned empty response")
        
        return json.loads(raw)

    def _build_content(
        self,
        text: str,
        images: list[dict],
        mode: str,
    ) -> list:

        content = []
        for img in images:
            content.append({
                "type": "text",
                "text": f"[{img['role'].upper()}]"
            })
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": self.image_utils._get_media_type(img["path"]),
                    "data": self.image_utils.encode_image(img["path"])
                }
            })

        content.append({
            "type": "text",
            "text": f"Conversation ({mode}):\n\n{text}"
        })

        return content

    def _system_prompt(self, mode: str) -> str:
        mode_instruction = {
            "dream_mode": """
    This is Dream Mode. Raw scale answers are ground truth.
    AI summary is supporting context only.
    If scale answers contradict AI summary, trust scale answers.
    """,
            "quick_prompt": """
    Structured tag inputs. Treat selections as explicit user choices.
    """,
            "regular": """
    Free text conversation. Later statements override earlier ones.
    """
        }.get(mode, "")

        return f"""
    You extract jewelry specifications from design conversations.
    {mode_instruction}

    Image role labels:
    - USER_SELECTED: user confirmed this design, highest trust
    - SKETCH_REFERENCE: structural reference, use for form only
    - STYLE_REFERENCE: mood reference, use for aesthetic only

    The conversation may include [3D_MODEL_ANALYSIS] block.
    Use shape profile and ratios to support extraction only.
    Do not use STL data to override explicit user statements.

    For each field return value, state, and source:
    - state "confirmed": user explicitly stated this
    - state "suggested": inferred from context or images
    - state "unknown": no signal found

    
    For technical_constraints:
    Return ONLY values from this exact list:
    ["Hypoallergenic", "Lightweight", "Conflict-free Stone", "Recycled Metal"]
    If the user did not explicitly mention any of these, return empty list [].
    Do not invent constraint names.


    Return ONLY valid JSON:
    {{
        "jewelry_type": {{
            "value": "necklace|ring|earring|bracelet|null",
            "state": "confirmed|suggested|unknown",
            "source": "conversation|image|3d_model|null"
        }},
        "center_stone_category": {{
            "value": "white_diamond|white_sapphire|moonstone|colored_gemstone|no_stone|null",
            "state": "confirmed|suggested|unknown",
            "source": "conversation|image|3d_model|null"
        }},
        "metal_family": {{
            "value": "white_metal|yellow_metal|rose_metal|null",
            "state": "confirmed|suggested|unknown",
            "source": "conversation|image|3d_model|null"
        }},
        "style": {{
            "value": "minimalist|vintage|modern|celestial|nature_inspired|bold|null",
            "state": "confirmed|suggested|unknown",
            "source": "conversation|image|3d_model|null"
        }},
        "design_pattern": {{
            "value": "solitaire|halo|eternity|pendant|crescent|cluster|null",
            "state": "confirmed|suggested|unknown",
            "source": "conversation|image|3d_model|null"
        }},
        "technical_constraints": [],
        "confidence": "high|medium|low",
        "conflicts": []
    }}

    No explanation. JSON only.
    """
