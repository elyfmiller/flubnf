"""Methods (GET /methods): the methodology reference page. An APIRouter
server.py includes."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.ui import source
from app.ui.templating import templates
from app.ui.versions import VERSIONS

router = APIRouter()


def _choice(key: str, v) -> str:
    """A choice in the panel's words, its stored value after it when the
    words do not already start with it: 'random draws (rand)', but 'none
    (bare analogue)'."""
    from app.core import knobs as K
    w = K.choice_word(key, v)
    return w if w.split(" ", 1)[0] == str(v) else f"{w} ({v})"


def settings_reference() -> list:
    """The Forecast tab's Model settings as a reference, in the panel's own
    groups and order (knobs.panel): per group its title, what a change
    costs, and per setting what it does, its range and its default, the
    longer note and whether it is coming later. Methods' "Model settings"
    card (the panel itself carries no explanations)."""
    from app.core import knobs as K
    groups = []
    # the settings only a run without the Oracle step has, at the end of
    # their group: no FluSight form shows them, a form for your data does
    plain = {g["id"]: [r for r in g["rows"]
                       if K.BY_KEY[r["key"]].stage == "plain"]
             for g in K.panel("forecast", oracle_step=False)["groups"]}
    for g in K.panel("forecast")["groups"]:
        rows = []
        for r in g["rows"] + plain.get(g["id"], []):
            k = K.BY_KEY[r["key"]]
            unit = f" {k.unit}" if k.unit and k.kind in ("int", "float") else ""
            # a choice reads as the panel's option does, in words, with
            # the value the notes and knobs.json name beside it
            if k.kind == "choice":
                dflt = _choice(k.key, k.default)
                rng = " | ".join(_choice(k.key, c) for c in k.choices)
            else:
                dflt = r["placeholder"].removeprefix("default: ")
                rng = k.range_text() + unit
            rows.append({
                "key": k.key, "label": r["label"], "help": k.help,
                "note": k.note, "range": rng,
                "default": dflt or "August 1 of the forecast's season",
                "later": r["later"], "optional": r["optional"]})
        groups.append({"id": g["id"], "title": g["title"], "cost": g["tip"],
                       "rows": rows})
    return groups


# === Methods (/methods) -> methods.html ===
@router.get("/methods", response_class=HTMLResponse)
def methods_page(request: Request):
    """Methodology reference: the SIHRS compartment model, the fitting
    machinery, the Oracle step, the Groundhog, the Model settings, and the
    data and verification policies."""
    from app.core import knobs as K
    from app.core.report_v2 import MODEL_SHORT
    from app.ui import datasets_ui
    return templates.TemplateResponse(request, "methods.html", {
        "active": "Methods", "versions": VERSIONS,
        "own_source": source.current() == source.OWN,
        # the models' names on your own data (_methods_own.html)
        "own_names": (MODEL_SHORT[K.MEMBERS[1]], datasets_ui.FILTER),
        "settings_ref": settings_reference(),
        # what the model definition fixes; the panel lists only what a
        # student can set
        "settings_fixed": K.panel("forecast")["locked"]})
