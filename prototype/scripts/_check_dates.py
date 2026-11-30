from radar.dates import format_ru_datetime, pick_event_datetime

assert format_ru_datetime("2027-02-11T00:00:00Z") == "11.02.2027 03:00"
assert format_ru_datetime("2027-03-16") == "16.03.2027"
assert pick_event_datetime("", "2027-02-11T00:00:00Z") == "2027-02-11T00:00:00Z"
print("dates ok", format_ru_datetime("2027-02-11T00:00:00Z"))
