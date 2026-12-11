"""Planned brewing steps: validation rules (01b 8.1) and condition diff (01b 7.5).

Waiting is not a step type: it is the gap between steps.
"""

import re
from dataclasses import dataclass, fields

POUR = "pour"
AGITATE = "agitate"
OTHER = "other"
STEP_TYPES = (POUR, AGITATE, OTHER)

MAX_STEPS = 50


@dataclass(frozen=True)
class Step:
    step_type: str
    start_s: int
    duration_s: int | None = None
    water_g: float | None = None
    kettle_temp_c: float | None = None
    agitation_method: str | None = None
    label: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class ConditionPlan:
    dose_g: float
    grind_setting_value: float | None
    steps: tuple[Step, ...]


def validate_steps(steps: list[Step]) -> list[str]:
    """Return every rule violation (empty list = valid).

    Field ranges (start_s >= 0, water_g > 0, ...) are checked by the
    request schema; this function checks the rules that span fields or rows.
    """
    errors: list[str] = []

    if not 1 <= len(steps) <= MAX_STEPS:
        errors.append(f"steps must contain 1 to {MAX_STEPS} items")
        if not steps:
            return errors

    for index, step in enumerate(steps, start=1):
        errors.extend(_type_rule_errors(index, step))

    for index in range(1, len(steps)):
        if steps[index].start_s < steps[index - 1].start_s:
            errors.append(f"step {index + 1}: start_s must not be earlier than step {index}")

    pours = [(index, step) for index, step in enumerate(steps, start=1) if step.step_type == POUR]
    if not pours:
        errors.append("steps must include at least one pour")
    else:
        first_index, first_pour = pours[0]
        if first_pour.start_s != 0:
            errors.append(f"step {first_index}: the first pour must start at 0 s (brew start)")
        for (prev_index, prev), (next_index, nxt) in zip(pours, pours[1:]):
            prev_end = prev.start_s + (prev.duration_s or 0)
            if prev_end > nxt.start_s:
                errors.append(f"step {next_index}: pour overlaps pour at step {prev_index}")

    return errors


def _type_rule_errors(index: int, step: Step) -> list[str]:
    if step.step_type not in STEP_TYPES:
        return [f"step {index}: unknown step_type {step.step_type!r}"]

    required = {
        POUR: ("water_g", "kettle_temp_c"),
        AGITATE: ("agitation_method",),
        OTHER: ("label",),
    }[step.step_type]
    type_specific = ("water_g", "kettle_temp_c", "agitation_method", "label")

    errors = []
    for name in required:
        if getattr(step, name) is None:
            errors.append(f"step {index}: {name} is required for {step.step_type}")
    for name in type_specific:
        if name not in required and getattr(step, name) is not None:
            errors.append(f"step {index}: {name} must be empty for {step.step_type}")
    return errors


@dataclass(frozen=True)
class DiffItem:
    path: str
    a: object
    b: object


STEP_COMPARED_FIELDS = tuple(f.name for f in fields(Step) if f.name not in ("step_type", "note"))

STRUCTURE_PATH = "steps.structure"

_STEP_INDEX = re.compile(r"^steps\[\d+\]\.")


def step_structure(steps: tuple[Step, ...] | list[Step]) -> str:
    """The sequence of step types, e.g. "pour,agitate,pour"."""
    return ",".join(step.step_type for step in steps)


def condition_diff(a: ConditionPlan, b: ConditionPlan) -> list[DiffItem]:
    """Differences between two plans. Step paths use the 1-based seq.

    Notes are free text and are not compared. Steps are compared seq by seq
    only when both plans have the same structure (the same sequence of step
    types). Otherwise one inserted or removed step would shift every later
    seq and show up as many unrelated differences, so the structure is
    reported as a single item and the steps are left to visual comparison.
    """
    items: list[DiffItem] = []
    if a.dose_g != b.dose_g:
        items.append(DiffItem("dose_g", a.dose_g, b.dose_g))
    if a.grind_setting_value != b.grind_setting_value:
        items.append(DiffItem("grind_setting_value", a.grind_setting_value, b.grind_setting_value))

    structure_a, structure_b = step_structure(a.steps), step_structure(b.steps)
    if structure_a != structure_b:
        items.append(DiffItem(STRUCTURE_PATH, structure_a, structure_b))
        return items

    for seq, (step_a, step_b) in enumerate(zip(a.steps, b.steps), start=1):
        for name in STEP_COMPARED_FIELDS:
            value_a, value_b = getattr(step_a, name), getattr(step_b, name)
            if value_a != value_b:
                items.append(DiffItem(f"steps[{seq}].{name}", value_a, value_b))
    return items


def changed_variables(items: list[DiffItem]) -> tuple[str, ...]:
    """Distinct variables behind the diff items, in first-seen order.

    A step field counts once however many steps it changed in: lowering the
    kettle temperature of every pour, or lengthening the bloom so that every
    later start_s moves, is one variable ("steps.kettle_temp_c",
    "steps.start_s"). The structure item counts as one variable.
    """
    variables: list[str] = []
    for item in items:
        variable = _STEP_INDEX.sub("steps.", item.path)
        if variable not in variables:
            variables.append(variable)
    return tuple(variables)


def planned_total_water_g(steps: tuple[Step, ...] | list[Step]) -> float:
    return sum(step.water_g or 0 for step in steps if step.step_type == POUR)


def cumulative_water_g(steps: tuple[Step, ...] | list[Step]) -> list[float]:
    """Water poured up to and including each step.

    water_g is the increment of one pour, not the reading the scale shows
    afterwards; recipes are often written as running totals ("pour to
    120 g"), so the running total is shown next to every step. Rounded to
    the input precision (0.01 g) so that float sums print cleanly.
    """
    total = 0.0
    running: list[float] = []
    for step in steps:
        if step.step_type == POUR:
            total += step.water_g or 0
        running.append(round(total, 2))
    return running


def brew_ratio(water_g: float, dose_g: float) -> float:
    """Grams of water per gram of coffee (16.7 means 1:16.7)."""
    if dose_g <= 0:
        raise ValueError("dose_g must be positive")
    return water_g / dose_g
