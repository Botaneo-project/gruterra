# Testing Gruterra on Windows

> **Download:** use the [0.1.8-dev preview ZIP](https://github.com/Botaneo-project/gruterra/releases/tag/v0.1.8-dev) in a separate test folder. The 0.1.7-dev EXE installs the older version. [Version status](docs/STATUT_PUBLIC.md).

This guide lets you discover the interface with fake demo data, without a sensor, Raspberry Pi or Netatmo account.

## 1. Download the project

Open the GitHub repository:

```text
https://github.com/Botaneo-project/gruterra
```

Prefer the official `gruterra-<version>.zip` archive under **Releases**, then extract it. **Code → Download ZIP** contains development code that may be newer than the latest release.

## 2. Install Python

Start with `Installer_Gruterra.bat`; it attempts to install Python automatically when needed. If this is blocked, install Python for Windows from:

```text
https://www.python.org/downloads/windows/
```

Use a standard installation with Tkinter and the `py` launcher.

## 3. Launch the demo

Simple method: double-click `Installer_Gruterra.bat`, then double-click `Lancer_Demo.bat`.

Manual method: open PowerShell in the extracted folder containing `requirements.txt`, then run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Lancer_Demo.py
```

For later launches, double-click `Lancer_Demo.bat` for the demo or `Lancer_Gruterra.bat` for real use. Avoid double-clicking the Python files on a fresh PC; file associations may not be ready.

No PowerShell activation script is required.

## 4. What the demo uses

**Demo**: opens Gruterra with fake plants and sample readings already present. **Real use**: opens Gruterra with your future local database, without fake data. The demo uses:

```text
_app/data/demo/plantes_demo.db
```

It also uses its own demo configuration. Automatic collection is disabled in demo mode. The synchronization buttons do not simulate physical sensors, so do not use them for the first demo test.

## 5. What to explore first

- **Crassula demo**: rich history over several days, watering cycles, 24 h / 48 h markers and a light peak related to a balcony exposure event.
- **History**: day selection, light graph, watering-cycle comparison and copyable summary for plant analysis.
- **Cactus balcony demo**: plant without an active sensor, with manual watering and a future reminder.
- **Pothos demo**: example of an old preserved sensor state.
- **Monstera demo**: more regular readings, useful for comparison.

## Test updates in demo mode

Use Settings → Check for updates → Prepare update → Apply update. If already up to date, no installation is offered. Updates require the official archive and a valid SHA-256 and preserve the demo database and preferences. Demo data cannot be contributed to the future shared database.

## 6. Reset the demo database

You can modify the fake data. To start again with a clean demo database, close Gruterra and run:

```powershell
.\.venv\Scripts\python.exe _app\creer_base_demo.py
```

## 7. Feedback

Useful feedback includes:

- which screen you were using;
- what you clicked;
- what you expected;
- what happened instead;
- a screenshot without personal information if needed.

Do not send personal databases or configuration files containing credentials.

French version: [GUIDE_DEMO.md](GUIDE_DEMO.md).
# After-watering observations

Use “Complete observation” in History to choose a watering and add or edit runoff
and the time before the first drops, in minutes. The watering date and volume
remain unchanged. Newly generated demo databases include a fictional example;
existing demo data is not automatically regenerated.

# Copy selected readings

Select rows using Ctrl+click (separate rows) or Shift+click (a range), then
right-click → “Copy selected rows”, or press Ctrl+C. Dates, headings and units
are preserved; hidden technical columns are excluded. This also works in the
connected-sensor table.


## Demo isolation

The demo keeps settings, caches and its lock under `_app/data/demo/`, ignoring
configuration and data paths inherited from the real installation. Backups use
its own database and folders. Existing demo data is not regenerated automatically.
