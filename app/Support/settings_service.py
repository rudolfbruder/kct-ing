"""SettingsService: read and change the KCT_* settings while the app runs (the settings screen).

    service = SettingsService()
    service.values()                                  {"KCT_AI_PROVIDER": "fake", ...}
    service.apply({"KCT_AI_MODEL": "gemini-2.5-flash"}, kct)    this Python session, right away
    service.save_env({"KCT_AI_MODEL": "gemini-2.5-flash"})      also into .env, for next time

Settings are environment variables read by app/Support/config.py. apply() sets them in this
process, checks that settings() accepts them (or puts the old values back), and updates the
objects boot() built from settings once: the Word engine and the evidence splitters. Agents
read settings() on every call, so provider, model, temperature and limits apply to the next
AI call.

Only what is safe to change while running is offered (FIELDS). The database driver and the
folders need a restart, so they are shown read-only (info()). Secrets (API keys) are never
shown or saved here.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.Support.config import BASE, DEFAULT_MODELS, detected_gcp_project, settings

# The screen offers these providers only (anthropic and replay still work from .env).
PROVIDERS = ("fake", "gemini")
# Offered when the Gemini models of the region cannot be listed; any other name can be typed.
GEMINI_FALLBACK = ["gemini-2.5-pro", "gemini-2.5-flash"]
# Vertex AI regions inside the EU, prefilled (the evidence must stay in the EU). Any other can be typed.
REGIONS = ("europe-west4", "europe-west1", "europe-west3", "europe-west8", "europe-west9",
           "europe-north1", "europe-central2", "europe-southwest1")


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    group: str
    kind: str = "text"                 # text | int | float | choice | model | region | engine
    choices: Tuple[str, ...] = ()
    default: str = ""
    help: str = ""


FIELDS: List[Field] = [
    Field("KCT_AI_PROVIDER", "AI provider", "AI", "choice", PROVIDERS, "gemini",
          "fake: sample answers, no AI called, no cost · gemini: Gemini on Vertex AI"),
    Field("KCT_AI_MODEL", "Model", "AI", "model", (), "",
          "Empty: the provider's default. The list shows the Gemini models of the region "
          "('Find models'); any other name can be typed."),
    Field("KCT_PROJECT_ID", "Google Cloud project", "Google Cloud", "text", (), "",
          "Needed for Gemini. Empty: the project of your Google login is used (found automatically)."),
    Field("KCT_LOCATION", "Gemini region", "Google Cloud", "region", REGIONS, "europe-west4",
          "Where Gemini runs and the evidence is processed. EU regions: europe-west4 Netherlands, "
          "europe-west1 Belgium, europe-west3 Frankfurt, europe-west8 Milan, europe-west9 Paris, "
          "europe-north1 Finland, europe-central2 Warsaw, europe-southwest1 Madrid. The models depend on it."),
    Field("KCT_DOCX_ENGINE", "Word to PDF engine", "Evidence", "engine", (), "auto",
          "Only the engines installed here are listed."),
    Field("KCT_PDF_MAX_PAGES", "PDF pages per part", "Evidence", "int", (), "50",
          "Longer PDFs are split into parts of this many pages."),
    Field("KCT_PDF_OVERLAP_PAGES", "Pages repeated at each cut", "Evidence", "int", (), "2"),
    Field("KCT_PDF_MAX_MB", "MB per PDF part", "Evidence", "float", (), "20"),
    Field("KCT_EVIDENCE_MAX_TOKENS", "Tokens per evidence part", "Evidence", "int", (), "300000",
          "Estimated input size at which a part is cut."),
]
BY_KEY = {f.key: f for f in FIELDS}
SECRET = re.compile(r"API_?KEY|SECRET|PASSWORD|CREDENTIAL|_TOKEN$", re.IGNORECASE)


class SettingsService:
    def __init__(self, env_file: Optional[Path] = None) -> None:
        self.env_file = env_file

    # --- reading ---------------------------------------------------------------------

    def values(self) -> Dict[str, str]:
        """The value in use for every field (the default when it is not set)."""
        settings()                                    # loads .env first, like the app does
        values = {f.key: os.environ.get(f.key, f.default) for f in FIELDS}
        if not values["KCT_PROJECT_ID"]:              # the project of the Google login, when found
            values["KCT_PROJECT_ID"] = detected_gcp_project()
        if values["KCT_DOCX_ENGINE"] == "auto":       # show the engine "auto" really uses here
            values["KCT_DOCX_ENGINE"] = docx_engines()[0]
        return values

    def models(self, provider: str, refresh: bool = False) -> Tuple[List[str], str]:
        """(model names, where they come from) for the provider, for the model list."""
        if provider != "gemini":
            return [DEFAULT_MODELS.get(provider, provider)], ""
        values = self.values()
        return gemini_models(values["KCT_PROJECT_ID"], values["KCT_LOCATION"], refresh)

    @staticmethod
    def info() -> Dict[str, str]:
        """What needs a restart to change; shown, not edited."""
        config = settings()
        return {
            "Database": config.db_driver + (f" ({config.db_path})" if config.db_driver == "sqlite" else
                                            f" ({config.bq_dataset})" if config.db_driver == "bigquery" else ""),
            "Storage": str(config.storage_root),
            "Bench evidence": str(config.bench_evidences_root),
            "Prompts": str(config.prompts_root),
            "Settings file": str(self_env_file() or "(none: KCT_ENV_FILE is empty)"),
        }

    # --- changing ----------------------------------------------------------------------

    def apply(self, values: Dict[str, str], kct=None) -> Dict[str, str]:
        """Use these values from now on, in this Python session. Returns what changed.

        Raises ValueError (and changes nothing) when a value is not valid.
        """
        clean = self._check(values)
        before = {k: os.environ.get(k) for k in clean}
        current = self.values()                       # as the screen shows them ("auto" resolved)
        changed = {k: v for k, v in clean.items() if current[k] != v}
        for key, value in clean.items():
            os.environ[key] = value
        settings.cache_clear()
        try:
            from app.Domain.Evidence.Services.evidence_splitter import EvidenceSplitter

            EvidenceSplitter.from_settings(settings())    # its own limits (pages >= 1, ...)
        except Exception as exc:                      # refused: put everything back
            for key, value in before.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            settings.cache_clear()
            raise ValueError(str(exc)) from exc
        _reset_providers()
        if kct is not None:
            refresh(kct)
        return changed

    def save_env(self, values: Dict[str, str], kct=None) -> Path:
        """apply(), then write the values into .env (other lines stay as they are)."""
        clean = self._check(values)
        self.apply(clean, kct)
        path = self.env_file or self_env_file()
        if path is None:
            raise ValueError("No settings file: KCT_ENV_FILE is empty, so .env is not used")
        lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        done = set()
        for index, line in enumerate(lines):
            match = re.match(r"\s*(?:export\s+)?([A-Z0-9_]+)\s*=", line)
            if match and match.group(1) in clean:
                key = match.group(1)
                lines[index] = f"{key}={clean[key]}"
                done.add(key)
        missing = [k for k in clean if k not in done]
        if missing:
            lines += ["", "# Saved from the settings screen"] + [f"{k}={clean[k]}" for k in missing]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _check(values: Dict[str, str]) -> Dict[str, str]:
        clean = {}
        for key, raw in values.items():
            field = BY_KEY.get(key)
            if field is None or SECRET.search(key):
                raise ValueError(f"{key} cannot be changed here")
            value = "" if raw is None else str(raw).strip()
            if field.kind == "int":
                if not re.fullmatch(r"\d+", value):
                    raise ValueError(f"{field.label}: a whole number, got {value!r}")
            elif field.kind == "float":
                try:
                    float(value)
                except ValueError:
                    raise ValueError(f"{field.label}: a number, got {value!r}") from None
            elif field.kind == "choice" and value not in field.choices and value != os.environ.get(key):
                # (a value set in .env that the screen does not offer, e.g. anthropic, may stay)
                raise ValueError(f"{field.label}: one of {', '.join(field.choices)}, got {value!r}")
            elif field.kind == "engine" and value not in docx_engines() and value != os.environ.get(key):
                raise ValueError(f"{field.label}: not installed here; use one of {', '.join(docx_engines())}")
            clean[key] = value
        return clean


# What each Word engine needs and keeps, shown under the choice on the settings screen.
ENGINE_NOTES = {
    "libreoffice": "Needs: the LibreOffice program (soffice), not a pip package. "
                   "Keeps the exact Word layout.",
    "python": "Needs the pip packages python-docx and reportlab (pip install python-docx reportlab). "
              "Keeps text, headings, bold and italic, lists, tables, pictures and all letters; "
              "not the exact layout (columns, text boxes, headers and footers).",
    "builtin": "Needs nothing: plain Python only. Keeps about the same as python, but JPEG and PNG "
               "pictures only and Western European letters only (other letters are dropped).",
}


def docx_engines() -> List[str]:
    """The Word to PDF engines that work on this machine, best first (what "auto" picks first)."""
    from app.Domain.Evidence.Services import libreoffice
    from app.Domain.Evidence.Services.docx_converter import python_engine_installed

    engines = []
    if libreoffice.binary():
        engines.append("libreoffice")
    if python_engine_installed():
        engines.append("python")
    return engines + ["builtin"]


_gemini_cache: Dict[Tuple[str, str], List[str]] = {}


def gemini_models(project: str, location: str, refresh: bool = False) -> Tuple[List[str], str]:
    """The Gemini models Vertex AI offers in this project and region, newest names first.

    Returns (names, note). When they cannot be listed (no project, no login, no network), the
    built-in list GEMINI_FALLBACK comes back with the reason in the note.
    """
    if not project:
        return list(GEMINI_FALLBACK), "Built-in list: set the Google Cloud project to find the models of the region."
    key = (project, location)
    if refresh or key not in _gemini_cache:
        try:
            from google import genai

            client = genai.Client(vertexai=True, project=project, location=location)
            names = set()
            for model in client.models.list(config={"query_base": True}):
                name = (model.name or "").rsplit("/", 1)[-1]
                actions = model.supported_actions or []
                if name.startswith("gemini") and (not actions or "generateContent" in actions):
                    names.add(name)
            if not names:
                raise RuntimeError("no Gemini model listed")
            _gemini_cache[key] = sorted(names, reverse=True)
        except Exception as exc:
            return list(GEMINI_FALLBACK), f"Built-in list: could not list the models ({type(exc).__name__}: {exc})"
    return list(_gemini_cache[key]), f"Models of Vertex AI in {location} (project {project})."


def self_env_file() -> Optional[Path]:
    """The .env the app reads: KCT_ENV_FILE, else .env in the project folder; None when
    KCT_ENV_FILE is set but empty (no file is read, as in the tests)."""
    name = os.environ.get("KCT_ENV_FILE")
    if name is None:
        return BASE / ".env"
    return Path(name) if name else None


def refresh(kct) -> None:
    """Give the objects boot() built once the new settings: Word engine, evidence splitters."""
    from app.Domain.Evidence.Services.evidence_splitter import EvidenceSplitter

    config = settings()
    docx = getattr(kct, "docx_converter", None)
    if docx is not None:
        docx.engine = config.docx_engine
    splitter = EvidenceSplitter.from_settings(config)
    for service in (getattr(kct, "evidences", None), getattr(getattr(kct, "bench_cases", None), "evidences", None)):
        if service is not None:
            service.splitter = splitter


def _reset_providers() -> None:
    """Providers are built once per name (with project and region); build them again."""
    from app.Domain.Ai.Services import provider_manager as manager

    manager._providers.clear()
