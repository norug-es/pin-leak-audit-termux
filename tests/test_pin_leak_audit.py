import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pin_leak_audit import digit_probs, key_centers, top_candidates

RECT = (0.30, 0.45, 0.70, 0.95)


def test_probs_sum_to_one():
    probs = digit_probs((0.5, 0.6), RECT)
    assert abs(sum(probs.values()) - 1.0) < 1e-9
    assert set(probs) == set("1234567890")


def test_exact_centers_recover_pin():
    centers, _, _ = key_centers(RECT)
    for pin in ("8419", "5194", "6151", "1992", "0000"):
        probs = [digit_probs(centers[d], RECT) for d in pin]
        assert top_candidates(probs)[0][0] == pin


def test_noisy_demo_top10_hit_rate():
    centers, _, _ = key_centers(RECT)
    rng = random.Random(20261216)
    hits = 0
    trials = 50
    for _ in range(trials):
        pin = "".join(rng.choice("0123456789") for _ in range(4))
        points = [(centers[d][0] + rng.gauss(0, 0.035),
                   centers[d][1] + rng.gauss(0, 0.035)) for d in pin]
        probs = [digit_probs(p, RECT) for p in points]
        if pin in [p for p, _ in top_candidates(probs)]:
            hits += 1
    # Con ruido moderado, el PIN real debe caer en top-10 casi siempre.
    assert hits >= int(trials * 0.8), f"hits={hits}/{trials}"




def test_keypad_types():
    from pin_leak_audit import KEYPAD_TYPES, digit_probs, key_centers
    # lockscreen: 3x4, el 0 centrado en la fila inferior
    centers, w, h = key_centers(KEYPAD_TYPES["lockscreen"]["rect"], "lockscreen")
    assert centers["1"][0] < centers["2"][0] < centers["3"][0]
    assert centers["1"][1] < centers["4"][1] < centers["7"][1] < centers["0"][1]
    assert abs(centers["0"][0] - centers["2"][0]) < 1e-9
    # alphanumeric: fila de 10 teclas pequeñas 1..9,0
    centers, w, h = key_centers(KEYPAD_TYPES["alphanumeric"]["rect"], "alphanumeric")
    xs = [centers[d][0] for d in "1234567890"]
    assert xs == sorted(xs) and len(set(round(c[1], 6) for c in centers.values())) == 1
    probs = digit_probs(centers["5"], KEYPAD_TYPES["alphanumeric"]["rect"],
                        keypad_type="alphanumeric")
    assert max(probs, key=probs.get) == "5"


def test_burst_detector_four_taps():
    from pin_leak_audit import detect_taps
    # 4 ráfagas + transición final fuerte que debe descartarse
    track = [(i/20, 0.0, None) for i in range(64)]
    track = list(track)
    for start in (1, 17, 32, 47):
        for j in range(start, start + 6):
            track[j] = (j/20, 0.05, (0.5, 0.5))
    track[62] = (62/20, 0.30, (0.7, 0.5))
    track[63] = (63/20, 0.30, (0.7, 0.5))
    points, _ = detect_taps(track, fps=20, expected=4)
    assert len(points) == 4, points


def test_pin_rank():
    from pin_leak_audit import digit_probs, key_centers, pin_rank
    centers, _, _ = key_centers(RECT)
    probs = [digit_probs(centers[d], RECT) for d in "8419"]
    assert pin_rank(probs, "8419") == 1


if __name__ == "__main__":
    test_probs_sum_to_one()
    test_exact_centers_recover_pin()
    test_noisy_demo_top10_hit_rate()
    test_keypad_types()
    test_burst_detector_four_taps()
    test_pin_rank()
    print("OK 6/6 tests")
