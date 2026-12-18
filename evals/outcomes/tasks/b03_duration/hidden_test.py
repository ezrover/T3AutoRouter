from fmt import format_duration

def test_cases():
    assert format_duration(3909) == "1:05:09"
    assert format_duration(0) == "0:00:00"
    assert format_duration(59) == "0:00:59"
    assert format_duration(600) == "0:10:00"
    assert format_duration(36000 + 61) == "10:01:01"
    assert format_duration(100 * 3600) == "100:00:00"
