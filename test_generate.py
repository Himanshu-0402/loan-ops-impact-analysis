from opsimpact.generate import BRANCHES, LAUNCH_WEEK, N_WEEKS, generate_cases


def test_same_seed_gives_same_data(cases):
    again = generate_cases(seed=42)
    assert cases.equals(again)


def test_shape_and_columns(cases):
    assert set(cases.columns) >= {"case_id", "branch", "case_type", "week", "tat_hours",
                                  "is_pilot_branch", "is_post_launch"}
    assert cases["case_id"].is_unique
    assert cases["branch"].nunique() == len(BRANCHES)
    assert cases["week"].between(1, N_WEEKS).all()
    assert (cases["tat_hours"] > 0).all()


def test_post_launch_flag_matches_week(cases):
    assert ((cases["week"] >= LAUNCH_WEEK) == (cases["is_post_launch"] == 1)).all()


def test_half_the_branches_are_pilots(cases):
    assert cases.groupby("branch")["is_pilot_branch"].first().sum() == len(BRANCHES) / 2
