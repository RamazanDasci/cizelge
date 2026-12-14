# Timetable

[Türkçe](README.md)

A **free, open-source school timetable generator**. No internet, account or
server: your data stays on your computer and the timetable is computed there.
It is designed to run on modest hardware.

![Generated timetable of the sample school](docs/ekran.png)

## Features

- Enter teachers, classes, rooms, periods and lessons by hand or paste from a spreadsheet
- Double periods (`2+2+1`) and special rooms (labs, gym…)
- Hard rules or weighted preferences: unavailable times, daily limits,
  consecutive lessons, gaps, working days, lesson ordering and more
- If everything cannot fit, you get a partial timetable and the list of what is left
- Move lessons by clicking; export class and teacher timetables as printable HTML or CSV
- 11 interface languages

## Run

Requires Python 3.11 – 3.14.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m timetable
```

## Known limitations

- Rule names, the rule editor and solver messages are Turkish only
- Manual moves check clashes and unavailability rules only
- Tested on Windows only

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
Dependencies keep their own licenses: OR-Tools (Apache 2.0), PySide6 (LGPLv3).
