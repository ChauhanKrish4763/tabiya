from app.review import PLAYED_LIKE, game_rating


def side(losses, before=50.0):
    return [{"color": "w", "win_before": before, "win_loss": x} for x in losses]


def test_better_play_rates_higher():
    rates = [game_rating(side([x] * 20), "w") for x in (.1, .5, 1, 2, 3, 5, 12, 40)]
    assert rates == sorted(rates, reverse=True) and len(set(rates)) >= 7
    assert all(300 <= r <= 3000 and r % 50 == 0 for r in rates)


def test_one_blunder_does_not_decide_everything():
    assert game_rating(side([1.5] * 29 + [60]), "w") > game_rating(side([4] * 30), "w")


def test_needs_enough_open_moves():
    assert game_rating(side([2] * 7), "w") is None
    assert game_rating(side([0] * 40, before=99), "w") is None
    assert game_rating(side([2] * 30), "b") is None


def test_table_is_monotone():
    assert all(a[0] > b[0] and a[1] < b[1] for a, b in zip(PLAYED_LIKE, PLAYED_LIKE[1:]))
