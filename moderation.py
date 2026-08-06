import base64
import logging
import os
from dataclasses import dataclass

from openai import OpenAI, OpenAIError

logger = logging.getLogger(__name__)


class ModerationUnavailable(RuntimeError):
    """Raised when an upload cannot be safely screened."""


@dataclass(frozen=True)
class ModerationDecision:
    allowed: bool
    sexual_score: float = 0.0
    reason: str | None = None


def moderate_artwork(image, title, description, *, enabled=True, threshold=0.25):
    """Screen an uploaded artwork before it is written to disk.

    Both the image and listing text are checked. The stream is rewound before
    returning so the caller can safely save an approved upload.
    """
    if not enabled:
        return ModerationDecision(allowed=True)
    if not os.getenv("OPENAI_API_KEY"):
        raise ModerationUnavailable("OPENAI_API_KEY is not configured")

    try:
        moderation_input = [
            {"type": "text", "text": f"Artwork title: {title}\nDescription: {description}"}
        ]
        if image is not None:
            payload = base64.b64encode(image.read()).decode("ascii")
            mime_type = image.mimetype or "image/jpeg"
            moderation_input.append(
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{payload}"}}
            )
        client = OpenAI(timeout=15.0, max_retries=1)
        response = client.moderations.create(
            model="omni-moderation-latest",
            input=moderation_input,
        )
        result = response.results[0]
        sexual_score = float(result.category_scores.sexual)
        rejected = bool(result.categories.sexual) or sexual_score >= threshold
        return ModerationDecision(
            allowed=not rejected,
            sexual_score=sexual_score,
            reason="sexual_content" if rejected else None,
        )
    except (OpenAIError, ValueError, IndexError, AttributeError) as error:
        logger.warning("Artwork moderation failed: %s", error)
        raise ModerationUnavailable("The moderation service could not screen this upload") from error
    finally:
        if image is not None:
            image.seek(0)
