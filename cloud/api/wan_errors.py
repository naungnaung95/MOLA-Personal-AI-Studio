"""Only persist controlled reason codes. Provider text can contain credentials and signed URLs."""
import re

REASONS = {
    "billing": "The credit hold needs review. Contact support before retrying.",
    "paused": "Generation paused by administrator. No new task was submitted.",
    "source": "Check image access, format and size.",
    "balance": "Insufficient provider credits.",
    "preflight": "Could not verify the provider account or balance.",
    "access": "Admin access is no longer active.",
    "budget": "Provider spending limit or unresolved invoice.",
    "marker": "Could not claim the single trial. Check the earlier trial in provider history.",
    "unknown": "No confirmed task ID. Check provider history and reconcile the invoice before retrying.",
    "timeout": "The job exceeded its time limit. Check provider history.",
    "failed": "The provider reported that the task failed.",
}
CODES = {
    400: "Check the prompt and input settings.",
    401: "Check the provider API key.",
    402: "Check provider billing and available credits.",
    403: "Check model permissions and account restrictions.",
    404: "Check model and endpoint availability.",
    413: "The input exceeds the size limit.",
    415: "Unsupported input format.",
    422: "Check the model, prompt and source image.",
    429: "The provider rate limit was reached.",
}
PREFIX = "wan_error:"


class ProviderError(RuntimeError):
    def __init__(self, code, *, ambiguous=False):
        self.code = int(code) if re.fullmatch("[1-9][0-9]{2,4}", str(code)) else 0
        self.rejected = not ambiguous and self.code in CODES
        super().__init__("Provider error %d" % self.code)


def check_response(response, *, kie):
    if response.is_error:
        try:
            body = response.json()
        except ValueError:
            body = None
        raise ProviderError(response.status_code, ambiguous=not isinstance(body, dict)
                            or bool(body.get("data") or body.get("taskId") or body.get("id")))
    response.raise_for_status()
    body = response.json()
    if (kie or "code" in body) and body.get("code") != 200:
        raise ProviderError(body.get("code"), ambiguous=bool(
            body.get("data") or body.get("taskId") or body.get("id")))
    return body


def reason(exc, default):
    if isinstance(exc, ProviderError) and exc.code:
        return ("code" if exc.rejected or default == "preflight" else "unknown") + str(exc.code)
    return default


def message(tag):
    match = re.fullmatch(r"(code|unknown)([1-9][0-9]{2,4})", tag)
    if match:
        number = int(match[2])
        detail = REASONS["unknown"] if match[1] == "unknown" else CODES.get(number, REASONS["preflight"])
        return f"Provider code {number}. {detail}"
    return REASONS.get(tag, REASONS["failed"])
