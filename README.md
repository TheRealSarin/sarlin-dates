# dates

Calendar dates for Sarlin 0.1.8 and newer. No package dependencies.

Make, read, compare, move and write dates of the Gregorian calendar, from
0001-01-01 to 9999-12-31. The package has dates only: no clock times and no time
zones. Names of months and days are in English.

## Example

```sarlin
func main() {
    local const issued DateResult = date_parse("2028-01-31")
    if issued.error != "" {
        print(issued.error)
        return
    }

    print("Issued: " + issued.date.format("WEEKDAY D MONTH YYYY"))
    print("Week " + issued.date.week() + " of " + issued.date.week_year())

    local const due Date = issued.date.plus_months(1)
    print("Due: " + due.text() + ", a " + due.weekday_name())
    print("Days to pay: " + date_days_between(issued.date, due))

    local const reminder Date = due.plus_days(-7)
    print(reminder.format("[Reminder on] WDAY DD MMM YY"))

    local const wrong DateResult = date_new(2027, 2, 29)
    print(wrong.error)
}
```

It prints:

```text
Issued: Monday 31 January 2028
Week 5 of 2028
Due: 2028-02-29, a Tuesday
Days to pay: 29
Reminder on Tue 22 Feb 28
Day must be 1 to 28 in 2027-02, found 29
```

No import statement is needed.

## API

| Function | Result |
| --- | --- |
| `date_new(year int64, month int64, day int64)` | `DateResult`; checks that the date exists. |
| `date_parse(text string)` | `DateResult`; reads exactly `YYYY-MM-DD`. |
| `date_today()` | `Date`; the local date of the device. |
| `date_from_days(days int64)` | `Date`; the date that many days after 1970-01-01, or before it when negative. |
| `date_is_leap_year(year int64)` | `bool`. |
| `date_days_in_month(year int64, month int64)` | `int64`; 28 to 31, or 0 when the month is not 1 to 12. |
| `date_days_between(start Date, end Date)` | `int64`; negative when `end` is before `start`. |

| Method of `Date` | Result |
| --- | --- |
| `is_before(other)`, `is_after(other)`, `is_same(other)` | `bool`. Use `is_same` to compare dates: `==` tells whether two values are the same object. |
| `plus_days(count)`, `plus_months(count)`, `plus_years(count)` | A new `Date`; the count may be negative. The original stays as it is. |
| `days()` | `int64`; days since 1970-01-01, negative before it. |
| `weekday()` | `int64`; 1 for Monday to 7 for Sunday. |
| `weekday_name()`, `month_name()` | `string`; such as `Monday` and `January`. |
| `day_of_year()` | `int64`; 1 to 366. |
| `week()`, `week_year()` | `int64`; the ISO 8601 week, 1 to 53, and the year that week belongs to. |
| `text()` | `string`; the date as `YYYY-MM-DD`. |
| `format(pattern string)` | `string`; the pattern with its tokens replaced. |

`Date` has the fields `year`, `month` and `day`, all `int64`. `DateResult` has
`date Date` and `error string`. An empty error means success; otherwise `date` is
null and `error` describes the problem.

## Format tokens

| Token | 5 January 2026 |
| --- | --- |
| `YYYY` | `2026` |
| `YY` | `26` |
| `MONTH` | `January` |
| `MMM` | `Jan` |
| `MM` or `MON` | `01` |
| `M` | `1` |
| `WEEKDAY` | `Monday` |
| `WDAY` | `Mon` |
| `DD` | `05` |
| `D` | `5` |

The longest token that fits is used. Tokens are in capitals, and are also found
inside words, so put words in brackets: `[Day] D` gives `Day 5`. Text in brackets
is copied without the brackets. A `[` that is never closed and all other
characters are copied as they are.

`YYYY`, `MON` and `DD` write the same as in Sarlin's own `Time.get_local`.

## Rules and errors

- `date_parse` takes four, two and two digits with `-` between them and nothing
  around them. `2026-1-5` and ` 2026-01-05` are errors.
- `plus_months` and `plus_years` limit the day to the last day of the new month:
  31 January plus one month is 28 or 29 February.
- `plus_days`, `plus_months`, `plus_years` and `date_from_days` give null when the
  result is outside the years 1 to 9999. Using that null stops the program with a
  runtime error, such as `cannot call method 'text' on null`. Compare with `null`
  first if a count can be that large.
- The Gregorian rules are used for every year, also before the calendar was
  introduced in 1582.
- The first days of January can belong to the last ISO week of the year before,
  and the last days of December to week 1 of the next year. Show `week()` together
  with `week_year()`, not with `year`.
- The fields can be changed, but nothing checks them then. Use `date_new` for
  values that may be wrong.

## Installation

Add the package directly from GitHub:

```sh
sarlin add github.com/TheRealSarin/sarlin-dates
```

or from the Nook:

```sh
sarlin add dates@0.1.0
```

Both commands add the dependency to your project's `sarlin.project` and pin its
commit in `sarlin.lock`. Commit both files with your project.

## Local use and tests

To use the package without adding it, copy `source/dates.sar` into your project's
`source/` folder. Keep `examples/` and `tests/` outside that folder so their entry
points are not compiled into your program.

Run the tests from this directory with Python 3 and Sarlin 0.1.8+:

```sh
python3 tests/run.py --sarlin /path/to/sarlin
```

The runner uses temporary directories and an isolated, prepopulated Nook cache
to compile consumer projects with a real `require: dates 0.1.0` dependency. Its
synthetic lock entry is only a test fixture; it does not publish or fetch a
release. Python's `datetime` and `calendar` check every day of 33 years and 5000
random dates, and the leap years and month lengths of all years. Other tests walk
through every day from 0001-01-01 to 9999-12-31 and cover invalid texts,
formatting, today's date, results outside the calendar and the runnable
[invoice example](examples/invoice.sar). No Python dependencies or network access
are needed.

The package's `source/` contains no `main` function, as required by Sarlin.
Check or build it through a consumer project; running `sarlin check .` directly
requires an executable entry point and will report that `main` is missing.

## License

Licensed under the [MIT License](LICENSE).

Copyright (c) 2026 Florin Sarca.
