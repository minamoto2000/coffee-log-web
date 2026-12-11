import pytest

from app.domain.protocol import (
    MAX_STEPS,
    STRUCTURE_PATH,
    ConditionPlan,
    DiffItem,
    Step,
    brew_ratio,
    changed_variables,
    condition_diff,
    cumulative_water_g,
    planned_total_water_g,
    validate_steps,
)


def pour(start_s, water_g=50.0, kettle_temp_c=93.0, duration_s=None):
    return Step("pour", start_s, duration_s=duration_s, water_g=water_g, kettle_temp_c=kettle_temp_c)


def bloom_50c_plan():
    """Condition A of the acceptance scenario (01b 1.2)."""
    return [pour(0, 30, 50), pour(120, 100, 93), pour(150, 120, 93)]


def test_acceptance_scenario_steps_are_valid():
    assert validate_steps(bloom_50c_plan()) == []


def test_empty_steps_are_rejected():
    assert validate_steps([]) == [f"steps must contain 1 to {MAX_STEPS} items"]


def test_more_than_max_steps_are_rejected():
    steps = [pour(i * 10, water_g=1) for i in range(MAX_STEPS + 1)]

    assert f"steps must contain 1 to {MAX_STEPS} items" in validate_steps(steps)


def test_steps_without_pour_are_rejected():
    steps = [Step("agitate", 0, agitation_method="stir")]

    assert "steps must include at least one pour" in validate_steps(steps)


def test_first_pour_must_start_at_zero():
    errors = validate_steps([pour(5), pour(60)])

    assert errors == ["step 1: the first pour must start at 0 s (brew start)"]


def test_first_pour_is_found_after_non_pour_steps():
    steps = [Step("other", 0, label="rinse filter"), pour(0)]

    assert validate_steps(steps) == []


def test_start_times_must_not_decrease():
    errors = validate_steps([pour(0), pour(120), pour(60)])

    assert "step 3: start_s must not be earlier than step 2" in errors


def test_overlapping_pours_are_rejected():
    errors = validate_steps([pour(0, duration_s=30), pour(20)])

    assert errors == ["step 2: pour overlaps pour at step 1"]


def test_pour_may_start_exactly_when_previous_pour_ends():
    assert validate_steps([pour(0, duration_s=30), pour(30)]) == []


def test_agitation_may_overlap_a_pour():
    steps = [pour(0, duration_s=30), Step("agitate", 10, agitation_method="swirl"), pour(60)]

    assert validate_steps(steps) == []


def test_waiting_is_expressed_as_a_gap_not_a_step():
    # 0 s pour, wait until 120 s, then pour again
    assert validate_steps([pour(0), pour(120)]) == []


@pytest.mark.parametrize(
    ("step", "expected"),
    [
        (Step("pour", 0, kettle_temp_c=93), "step 1: water_g is required for pour"),
        (Step("pour", 0, water_g=50), "step 1: kettle_temp_c is required for pour"),
        (
            Step("pour", 0, water_g=50, kettle_temp_c=93, label="x"),
            "step 1: label must be empty for pour",
        ),
        (Step("agitate", 0), "step 1: agitation_method is required for agitate"),
        (
            Step("agitate", 0, agitation_method="stir", water_g=10),
            "step 1: water_g must be empty for agitate",
        ),
        (Step("other", 0), "step 1: label is required for other"),
        (
            Step("other", 0, label="open valve", kettle_temp_c=90),
            "step 1: kettle_temp_c must be empty for other",
        ),
        (Step("wait", 0), "step 1: unknown step_type 'wait'"),
    ],
)
def test_type_specific_fields(step, expected):
    assert expected in validate_steps([step])


def test_condition_diff_of_acceptance_scenario_has_one_item():
    plan_a = ConditionPlan(15, 20, tuple(bloom_50c_plan()))
    plan_b = ConditionPlan(15, 20, (pour(0, 30, 93), pour(120, 100, 93), pour(150, 120, 93)))

    assert condition_diff(plan_a, plan_b) == [DiffItem("steps[1].kettle_temp_c", 50, 93)]


def test_condition_diff_reports_dose_grind_and_structure():
    plan_a = ConditionPlan(15, 20, (pour(0),))
    plan_b = ConditionPlan(16, None, (pour(0), pour(60)))

    assert condition_diff(plan_a, plan_b) == [
        DiffItem("dose_g", 15, 16),
        DiffItem("grind_setting_value", 20, None),
        DiffItem(STRUCTURE_PATH, "pour", "pour,pour"),
    ]


# Typical single-variable experiments (01b 7.5). Before the structure rule
# and per-variable counting, all but the appended step were reported as two
# or more differences and raised MULTIPLE_VARIABLES_CHANGED.


def three_pours(kettle_temp_c=93.0):
    return (pour(0, 40, kettle_temp_c), pour(45, 110, kettle_temp_c), pour(90, 100, kettle_temp_c))


def stir(start_s, method="stir"):
    return Step("agitate", start_s, agitation_method=method)


def test_inserting_a_step_reports_only_the_structure():
    plan_a = ConditionPlan(15, 20, three_pours())
    first, *rest = three_pours()
    plan_b = ConditionPlan(15, 20, (first, stir(30), *rest))

    items = condition_diff(plan_a, plan_b)

    assert items == [DiffItem(STRUCTURE_PATH, "pour,pour,pour", "pour,agitate,pour,pour")]
    assert changed_variables(items) == (STRUCTURE_PATH,)


def test_appending_a_step_reports_only_the_structure():
    plan_a = ConditionPlan(15, 20, three_pours())
    plan_b = ConditionPlan(15, 20, (*three_pours(), stir(120, "swirl")))

    assert changed_variables(condition_diff(plan_a, plan_b)) == (STRUCTURE_PATH,)


def test_changing_the_temperature_of_every_pour_is_one_variable():
    items = condition_diff(ConditionPlan(15, 20, three_pours(93)), ConditionPlan(15, 20, three_pours(88)))

    assert [item.path for item in items] == [
        "steps[1].kettle_temp_c",
        "steps[2].kettle_temp_c",
        "steps[3].kettle_temp_c",
    ]
    assert changed_variables(items) == ("steps.kettle_temp_c",)


def test_lengthening_the_bloom_is_one_variable():
    plan_a = ConditionPlan(15, 20, three_pours())
    plan_b = ConditionPlan(15, 20, (pour(0, 40), pour(60, 110), pour(105, 100)))

    items = condition_diff(plan_a, plan_b)

    assert [item.path for item in items] == ["steps[2].start_s", "steps[3].start_s"]
    assert changed_variables(items) == ("steps.start_s",)


def test_a_different_step_type_at_the_same_seq_is_a_structure_difference():
    plan_a = ConditionPlan(15, 20, (pour(0), stir(30), pour(60)))
    plan_b = ConditionPlan(15, 20, (pour(0), pour(30), pour(60)))

    assert condition_diff(plan_a, plan_b) == [DiffItem(STRUCTURE_PATH, "pour,agitate,pour", "pour,pour,pour")]


def test_two_step_fields_are_two_variables():
    plan_a = ConditionPlan(15, 20, three_pours())
    first, second, third = three_pours()
    plan_b = ConditionPlan(15, 20, (pour(0, 40, 88), pour(45, 120, 93), third))

    assert changed_variables(condition_diff(plan_a, plan_b)) == ("steps.kettle_temp_c", "steps.water_g")


def test_structure_and_dose_are_two_variables():
    plan_a = ConditionPlan(15, 20, three_pours())
    plan_b = ConditionPlan(16, 20, (*three_pours(), stir(120)))

    assert changed_variables(condition_diff(plan_a, plan_b)) == ("dose_g", STRUCTURE_PATH)


def test_no_difference_has_no_variables():
    assert (
        changed_variables(condition_diff(ConditionPlan(15, 20, three_pours()), ConditionPlan(15, 20, three_pours())))
        == ()
    )


def test_condition_diff_ignores_notes():
    plan_a = ConditionPlan(15, 20, (Step("pour", 0, water_g=50, kettle_temp_c=93, note="slow"),))
    plan_b = ConditionPlan(15, 20, (Step("pour", 0, water_g=50, kettle_temp_c=93, note="fast"),))

    assert condition_diff(plan_a, plan_b) == []


def test_planned_total_water_counts_only_pours():
    steps = bloom_50c_plan() + [Step("agitate", 160, agitation_method="stir")]

    assert planned_total_water_g(steps) == 250


# ---- water: increments and running totals ----------------------------------


def test_cumulative_water_is_the_running_total_of_pour_increments():
    steps = [pour(0, 30, 50), Step("agitate", 10, agitation_method="swirl"), pour(120, 100), pour(150, 120)]

    # The agitate step adds nothing; water_g is an increment, not a scale reading.
    assert cumulative_water_g(steps) == [30, 30, 130, 250]
    assert cumulative_water_g(steps)[-1] == planned_total_water_g(steps)


def test_cumulative_water_is_rounded_to_the_input_precision():
    assert cumulative_water_g([pour(0, 33.33), pour(30, 33.33), pour(60, 33.33)]) == [33.33, 66.66, 99.99]


def test_brew_ratio_is_water_per_gram_of_coffee():
    assert brew_ratio(250, 15) == pytest.approx(16.667, abs=1e-3)


def test_brew_ratio_rejects_non_positive_dose():
    with pytest.raises(ValueError):
        brew_ratio(250, 0)
