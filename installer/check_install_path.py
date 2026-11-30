"""Conservative Windows path budget for pip/WinRT installation metadata."""
from pathlib import Path
import sys

MAX_INSTALL_ROOT_UNITS = 120


def path_units(value):
    return len(str(value).encode('utf-16-le')) // 2


def installation_path_supported(value):
    # Keep room below classic MAX_PATH for WinRT wheel metadata and temp names.
    # This is an installer policy, not a claim about every Windows filesystem.
    return path_units(value) <= MAX_INSTALL_ROOT_UNITS


def main():
    if installation_path_supported(Path.cwd()):
        return 0
    print('ERREUR - Le dossier Gruterra est trop imbrique pour cet installateur.')
    print('Les composants Bluetooth Windows peuvent echouer dans un chemin aussi long.')
    print('Extrayez le ZIP dans un nouveau dossier court, puis relancez Installer_Gruterra.bat.')
    print('Exemple : un dossier Gruterra-test directement dans votre dossier utilisateur.')
    print('Ne deplacez pas une installation contenant vos donnees : ce conseil concerne le ZIP de test.')
    print('Error: extract this test ZIP into a shorter directory before installing.')
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
