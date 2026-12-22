"""From a question in Home Assistant to a Camly check, and from its result to plain values."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import async_get_image
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import CamlyClient, CamlyError
from .const import EVENT_ANSWER, KIND_ASK, KIND_COUNT, KIND_READ


def language(hass: HomeAssistant) -> str:
    """Camly answers in English or French."""
    return "fr" if (hass.config.language or "").lower().startswith("fr") else "en"


def build_config(kind: str, question: str, *, lang: str = "en", threshold: float | None = None,
                 count: int = 1, unit: str = "") -> dict[str, Any]:
    """The agent configuration POST /v1/runs takes."""
    question = question.strip()
    if kind == KIND_COUNT:
        config: dict[str, Any] = {"type": "measure", "question": question, "measure": {"variable": "count", "unit": unit[:12]}}
    elif kind == KIND_READ:
        config = {"type": "read", "question": question}
    elif kind == "find":
        config = {"type": "find", "items": [{"description": question, "count": count}]}
    else:
        config = {"type": "event", "question": question}
    if threshold is not None:
        config["threshold"] = threshold
    if lang == "fr":
        config["language"] = "fr"
    return config


def summary(kind: str, run: dict[str, Any]) -> dict[str, Any]:
    """What an automation needs from a run: the answer first, then how sure and why."""
    result = run.get("result") or {}
    out: dict[str, Any] = {}
    if kind == KIND_COUNT:
        measurement = result.get("measurement") or {}
        value = measurement.get("value")
        out["value"] = int(value) if isinstance(value, float) and value.is_integer() else value
        if measurement.get("unit"):
            out["unit"] = measurement["unit"]
    elif kind == KIND_READ:
        out["text"] = result.get("text")
    elif kind == "find":
        item = (result.get("items") or [{}])[0]
        out.update(found=bool(result.get("flagged")), seen=item.get("seen"), wanted=item.get("wanted"))
    else:
        out["answer"] = bool(result.get("flagged"))
    out.update(
        flagged=bool(result.get("flagged")),
        confidence=result.get("confidence"),
        description=result.get("description"),
        run_id=run.get("id"),
        mode=run.get("mode"),
        cost_eur=(run.get("usage") or {}).get("cost_eur"),
    )
    return out


async def picture(hass: HomeAssistant, camera: str | None, image_file: str | None = None) -> bytes:
    """The picture to check: a camera's current one, or a file Home Assistant may read."""
    if image_file:
        if not hass.config.is_allowed_path(image_file):
            raise ServiceValidationError(f"{image_file} is outside the folders Home Assistant may read (allowlist_external_dirs).")

        def _read() -> bytes:
            with open(image_file, "rb") as handle:
                return handle.read()
        try:
            return await hass.async_add_executor_job(_read)
        except OSError as err:
            raise HomeAssistantError(f"{image_file} could not be read: {err}") from err
    if not camera:
        raise HomeAssistantError("Give a camera (entity_id) or a picture file (image_file).")
    try:
        image = await async_get_image(hass, camera, timeout=15)
    except HomeAssistantError as err:
        raise HomeAssistantError(f"No picture from {camera}: {err}") from err
    return image.content


async def ask(hass: HomeAssistant, client: CamlyClient, kind: str, question: str, *, camera: str | None,
              image_file: str | None = None, threshold: float | None = None, count: int = 1, unit: str = "",
              source: str = "service") -> dict[str, Any]:
    """Take the picture, run the check, fire camly_answer, and return the summary."""
    image = await picture(hass, camera, image_file)
    try:
        run = await client.check(build_config(kind, question, lang=language(hass), threshold=threshold, count=count, unit=unit), image)
    except CamlyError as err:
        raise HomeAssistantError(f"Camly: {err}") from err
    out = summary(kind, run)
    hass.bus.async_fire(EVENT_ANSWER, {"kind": kind, "question": question, "camera": camera, "source": source, **out})
    return out
