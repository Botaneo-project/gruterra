"""Standalone local support tool; does not launch Gruterra or read its databases."""
from pathlib import Path
import sys

ROOT = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(ROOT / '_app'))


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, help='Gruterra installation folder')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--language', choices=('fr', 'en'), default='fr')
    parser.add_argument('--check', action='store_true', help='Check bundled runtime without opening a window or exporting')
    args = parser.parse_args()
    import tkinter as tk
    from tkinter import filedialog
    from support_diagnostic_ui import open_window
    window = tk.Tk(); window.withdraw()
    root = args.root or ROOT
    if args.check:
        from support_diagnostic import snapshot
        snapshot(root, demo=args.demo)
        window.tk.call('info', 'patchlevel')
        window.destroy()
        return
    if not (root / '_app').is_dir():
        selected = filedialog.askdirectory(parent=window, title='Dossier Gruterra / Gruterra folder')
        if not selected:
            window.destroy(); return
        root = Path(selected)
    dialog = open_window(window, root, demo=args.demo, language=args.language)
    dialog.bind('<Destroy>', lambda event: window.quit() if event.widget == dialog else None)
    window.mainloop()
    window.destroy()


if __name__ == '__main__':
    main()
