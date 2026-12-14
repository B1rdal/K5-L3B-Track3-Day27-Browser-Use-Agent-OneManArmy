"""Read a structured model response as optional evidence."""
from typing import Any, Callable, Mapping


def call_json(tools: Mapping[str, Callable], **request: Any) -> Mapping:
    try:
        response = tools["call_chat"](**request)
    except RuntimeError as error:
        if getattr(error, "error_category", None) != "content_error":
            raise
        return {}
    parsed = response.get("parsed") if isinstance(response, Mapping) else None
    return parsed if isinstance(parsed, Mapping) else {}
