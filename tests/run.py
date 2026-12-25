"""Build and test dates with a native Sarlin compiler; no third-party tools required."""

import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile


PACKAGE = Path(__file__).resolve().parents[1]
# Synthetic lock entry for an isolated, prepopulated package cache; never fetched.
TEST_COMMIT = "0" * 40
TEST_REPOSITORY = "https://github.com/sarlin-dates-tests/dates"
YEARS = [
    *range(1, 5), *range(1580, 1585), *range(1599, 1602), *range(1899, 1902),
    *range(1969, 1973), *range(1999, 2002), *range(2023, 2030), *range(9996, 10000),
]
RANDOM_DATES = 5000
INVALID = {
    **{
        text: f"Date must be written YYYY-MM-DD, found '{text}'"
        for text in [
            "", " ", "2026", "2026-1-01", "2026-01-1", "26-01-01", "2026/01/01", "20260101",
            "2026-01-01 ", " 2026-01-01", "2026-01-01T00:00:00", "12026-01-01", "-026-01-01",
            "+026-01-01", "2026-01--1", "2026-+1-01", "2026-0a-01", "2026-01-0x", "2026-01_01",
            "01-01-2026", "today", "２026-01-", "2026–01-0",
        ]
    },
    "0000-01-01": "Year must be 1 to 9999, found 0",
    "2026-00-10": "Month must be 1 to 12, found 0",
    "2026-13-10": "Month must be 1 to 12, found 13",
    "2026-01-00": "Day must be 1 to 31 in 2026-01, found 0",
    "2026-01-32": "Day must be 1 to 31 in 2026-01, found 32",
    "2026-04-31": "Day must be 1 to 30 in 2026-04, found 31",
    "2026-02-29": "Day must be 1 to 28 in 2026-02, found 29",
    "2024-02-30": "Day must be 1 to 29 in 2024-02, found 30",
    "2100-02-29": "Day must be 1 to 28 in 2100-02, found 29",
}
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EXAMPLE_OUTPUT = """\
Issued: Monday 31 January 2028
Week 5 of 2028
Due: 2028-02-29, a Tuesday
Days to pay: 29
Reminder on Tue 22 Feb 28
Day must be 1 to 28 in 2027-02, found 29
"""


def run(command, cwd, env=None):
    result = subprocess.run(
        [str(item) for item in command],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {command}\n"
            f"{result.stdout}{result.stderr}"
        )
    return result.stdout


def stage_project(root, main):
    source = root / "source"
    source.mkdir(parents=True)
    (source / "main.sar").write_text(main, encoding="utf-8")
    (root / "sarlin.project").write_text(
        "name: Dates Tests\nentry: source/main.sar\nlanguage: 1\nrequire: dates 0.1.0\n",
        encoding="utf-8",
    )
    (root / "sarlin.lock").write_text(
        f"sarlin-lock 1\ndates 0.1.0 {TEST_REPOSITORY} {TEST_COMMIT}\n",
        encoding="utf-8",
    )


def make_cases():
    """Dates with a number of days, months and years to add to each."""
    source = random.Random(1970)
    days = []
    for year in YEARS:
        first = date(year, 1, 1).toordinal()
        days += range(first, first + 365 + calendar.isleap(year))
    days += [source.randint(1, date.max.toordinal()) for _ in range(RANDOM_DATES)]
    cases = []
    for index, day in enumerate(days):
        # Small steps meet the ends of months and years, large ones the ends of the calendar.
        scale = [1, 1, 10, 300][index % 4]
        cases.append((
            date.fromordinal(day),
            source.randint(-40 * scale, 40 * scale),
            source.randint(-14 * scale, 14 * scale),
            source.randint(-5 * scale, 5 * scale),
        ))
    return cases


def add_months(day, count):
    month_index = day.year * 12 + day.month - 1 + count
    year, month = month_index // 12, month_index % 12 + 1
    if not 1 <= year <= 9999:
        return "null"
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1])).isoformat()


def expected_case(day, days, months, years):
    ordinal = day.toordinal()
    moved = ordinal + days
    iso_year, iso_week, iso_weekday = day.isocalendar()
    weekday = WEEKDAYS[day.weekday()]
    month = MONTHS[day.month - 1]
    text = f"{day.year:04}-{day.month:02}-{day.day:02}"
    return ",".join(str(item) for item in [
        text, day.year, day.month, day.day,
        ordinal - date(1970, 1, 1).toordinal(), iso_weekday, day.timetuple().tm_yday,
        iso_year, iso_week, weekday, month,
        f"{day.year:04}|{day.year % 100:02}|{month}|{month[:3]}|{day.month:02}|{day.month:02}|{day.month}"
        f"|{weekday}|{weekday[:3]}|{day.day:02}|{day.day}",
        text,
        date.fromordinal(moved).isoformat() if 1 <= moved <= date.max.toordinal() else "null",
        add_months(day, months),
        add_months(day, years * 12),
    ])


def compare(name, actual, expected):
    if len(actual) != len(expected):
        raise AssertionError(f"{name}: {len(actual)} lines; expected {len(expected)}")
    for found, wanted in zip(actual, expected):
        if found != wanted:
            raise AssertionError(f"{name}:\n  found    {found}\n  expected {wanted}")


def test_dates(compiler, root, environment, suffix):
    stage_project(root, (PACKAGE / "tests/main.sar").read_text(encoding="utf-8"))
    cases = make_cases()
    (root / "cases.csv").write_text(
        "".join(f"{day.isoformat()},{days},{months},{years}\n" for day, days, months, years in cases),
        encoding="utf-8",
    )
    with (root / "invalid.csv").open("w", encoding="utf-8", newline="") as file:
        # Every field is quoted, so that the empty text is a record too.
        csv.writer(file, quoting=csv.QUOTE_ALL).writerows(INVALID.items())

    executable = root / ("dates-tests" + suffix)
    if run([compiler, "collisions", root], root, environment) != "no collisions found\n":
        raise AssertionError("Package name collisions")
    run([compiler, "build", root, "--output", executable], root, environment)

    # The two zones are 26 hours apart, so their dates always differ. Windows has no such names.
    zones = {None: None}
    if os.name != "nt":
        zones = {None: None, "Etc/GMT+12": -12, "Etc/GMT-14": 14}
    for name, hours in zones.items():
        zone = None if hours is None else timezone(timedelta(hours=hours))
        before = datetime.now(zone).date().isoformat()
        output = run([executable], root, environment if name is None else {**environment, "TZ": name})
        after = datetime.now(zone).date().isoformat()
        if output != "dates tests passed\n":
            raise AssertionError(output)
        today = (root / "today.out").read_text(encoding="utf-8")
        if today not in (before, after):
            raise AssertionError(f"date_today in {name or 'the local zone'}: {today}; expected {after}")

    compare(
        "Dates",
        (root / "cases.out").read_text(encoding="utf-8").splitlines(),
        [expected_case(*case) for case in cases],
    )
    compare(
        "Months",
        (root / "months.out").read_text(encoding="utf-8").splitlines(),
        [
            ",".join([
                str(year), str(calendar.isleap(year)).lower(),
                *(str(calendar.monthrange(year, month)[1]) for month in range(1, 13)),
            ])
            for year in range(1, 10000)
        ],
    )
    return len(cases)


def test_out_of_range(compiler, root, environment, suffix):
    """Using a date outside the calendar has to stop the program."""
    stage_project(root, 'func main() {\n    print(date_from_days(2932896).plus_days(1).text())\n}\n')
    executable = root / ("out-of-range" + suffix)
    run([compiler, "build", root, "--output", executable], root, environment)
    result = subprocess.run(
        [str(executable)], cwd=root, capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode == 0 or "runtime error: cannot call method 'text' on null" not in result.stderr:
        raise AssertionError(f"Expected a runtime diagnostic: {result}")


def test_example(compiler, root, environment, suffix):
    stage_project(root, (PACKAGE / "examples/invoice.sar").read_text(encoding="utf-8"))
    executable = root / ("invoice" + suffix)
    run([compiler, "build", root, "--output", executable], root, environment)
    output = run([executable], root)
    if output != EXAMPLE_OUTPUT:
        raise AssertionError(f"Unexpected example output: {output!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sarlin", default="sarlin", help="Sarlin 0.1.8+ executable")
    args = parser.parse_args()
    compiler = shutil.which(args.sarlin)
    if compiler is None:
        parser.error(f"Compiler not found: {args.sarlin}")
    compiler = Path(compiler).resolve()
    suffix = ".exe" if os.name == "nt" else ""

    with tempfile.TemporaryDirectory(prefix="sarlin-dates-") as temporary:
        root = Path(temporary)
        cache = root / "nook"
        cached_package = cache / "packages" / f"dates-0.1.0-{TEST_COMMIT[:12]}"
        shutil.copytree(PACKAGE / "source", cached_package / "source")
        shutil.copyfile(PACKAGE / "sarlin.project", cached_package / "sarlin.project")
        environment = {**os.environ, "SARLIN_NOOK_HOME": str(cache)}
        with ThreadPoolExecutor() as pool:
            tests = [
                pool.submit(test, compiler, root / test.__name__, environment, suffix)
                for test in (test_dates, test_out_of_range, test_example)
            ]
            count = tests[0].result()
            for test in tests[1:]:
                test.result()

    print(f"Passed: {count} dates and 9999 years against Python's calendar, every day from")
    print(f"0001-01-01 to 9999-12-31, {len(INVALID)} invalid texts, formatting, today's date, the ends")
    print("of the calendar, and the example.")
    print("Package loading and collision checks passed using an isolated offline cache.")


if __name__ == "__main__":
    main()
