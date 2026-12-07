"""Windows HKCU file association registration and Default Apps integration for SK Player."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

from sk_player.core.branding import get_icon_path
from sk_player.core.logging_service import get_logger
from sk_player.version import APP_DESCRIPTION, APP_NAME

logger = get_logger("windows_assoc")

ASSOCIATED_EXTENSIONS: Tuple[str, ...] = (
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v",
    ".mpeg", ".mpg", ".ts", ".mts", ".3gp", ".vob",
    ".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus", ".wma",
)

PROGID_PREFIX = "SKPlayer.Assoc"


@dataclass
class AssociationStatus:
    registered: bool
    registered_count: int
    total_supported: int
    executable_command: str
    platform_supported: bool
    notes: str


def _get_open_command() -> str:
    if getattr(sys, "frozen", False):
        exe = str(Path(sys.executable).resolve())
        return f'"{exe}" "%1"'
    python_exe = str(Path(sys.executable).resolve())
    pythonw = Path(python_exe).with_name("pythonw.exe")
    runner = str(pythonw) if pythonw.exists() else python_exe
    main_py = str(Path(__file__).resolve().parents[2] / "main.py")
    return f'"{runner}" "{main_py}" "%1"'


def _get_icon_resource() -> str:
    ico = get_icon_path()
    if ico and ico.exists():
        return f'"{ico}",0'
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}",0'
    return ""


def _notify_shell_associations_changed() -> None:
    if sys.platform != "win32":
        return
    try:
        SHCNE_ASSOCCHANGED = 0x08000000
        SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception as exc:
        logger.debug("SHChangeNotify skipped: %s", exc)


def get_association_status() -> AssociationStatus:
    cmd = _get_open_command()
    if sys.platform != "win32":
        return AssociationStatus(
            registered=False,
            registered_count=0,
            total_supported=len(ASSOCIATED_EXTENSIONS),
            executable_command=cmd,
            platform_supported=False,
            notes="Windows Registry associations are only available on Windows.",
        )

    import winreg

    count = 0
    for ext in ASSOCIATED_EXTENSIONS:
        prog_id = f"{PROGID_PREFIX}{ext}"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}"):
                count += 1
        except FileNotFoundError:
            pass
        except OSError:
            pass

    return AssociationStatus(
        registered=count > 0,
        registered_count=count,
        total_supported=len(ASSOCIATED_EXTENSIONS),
        executable_command=cmd,
        platform_supported=True,
        notes=(
            "Registered in HKCU\\Software\\Classes and RegisteredApplications. "
            "Windows 10/11 requires confirming your default app choice in Windows Settings -> Default Apps."
        ),
    )


def register_file_associations(extensions: Tuple[str, ...] = ASSOCIATED_EXTENSIONS) -> Tuple[bool, str]:
    if sys.platform != "win32":
        return False, "File associations are only supported on Windows."

    import winreg

    open_cmd = _get_open_command()
    icon_res = _get_icon_resource()
    cap_base = rf"Software\Clients\Media\{APP_NAME}\Capabilities"

    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, cap_base) as key:
            winreg.SetValueEx(key, "ApplicationName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, "ApplicationDescription", 0, winreg.REG_SZ, APP_DESCRIPTION)

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\RegisteredApplications") as reg_apps:
            winreg.SetValueEx(reg_apps, APP_NAME, 0, winreg.REG_SZ, cap_base)

        assoc_key_path = rf"{cap_base}\FileAssociations"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, assoc_key_path) as assoc_key:
            for ext in extensions:
                norm_ext = ext if ext.startswith(".") else f".{ext}"
                prog_id = f"{PROGID_PREFIX}{norm_ext}"

                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}") as pk:
                    winreg.SetValueEx(pk, "", 0, winreg.REG_SZ, f"SK Player Media ({norm_ext.upper().lstrip('.')})")
                if icon_res:
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}\DefaultIcon") as ik:
                        winreg.SetValueEx(ik, "", 0, winreg.REG_SZ, icon_res)
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}\shell\open\command") as ck:
                    winreg.SetValueEx(ck, "", 0, winreg.REG_SZ, open_cmd)

                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{norm_ext}\OpenWithProgids") as ow:
                    winreg.SetValueEx(ow, prog_id, 0, winreg.REG_NONE, b"")

                winreg.SetValueEx(assoc_key, norm_ext, 0, winreg.REG_SZ, prog_id)

        exe_name = "SKPlayer.exe"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\Applications\{exe_name}") as app_k:
            winreg.SetValueEx(app_k, "FriendlyAppName", 0, winreg.REG_SZ, APP_NAME)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\Applications\{exe_name}\shell\open\command") as app_cmd:
            winreg.SetValueEx(app_cmd, "", 0, winreg.REG_SZ, open_cmd)

        _notify_shell_associations_changed()
        logger.info("Registered %d Windows file associations under HKCU.", len(extensions))
        return True, (
            f"Registered {len(extensions)} media extensions for {APP_NAME}.\n"
            "To make SK Player your system default on Windows 10/11, click 'Open Windows Default Apps' and select SK Player."
        )
    except OSError as exc:
        logger.error("Failed to register file associations: %s", exc)
        return False, f"Could not register Windows file associations: {exc}"


def _delete_tree(root_key, subkey: str) -> None:
    import winreg

    try:
        with winreg.OpenKey(root_key, subkey, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                    _delete_tree(root_key, rf"{subkey}\{child}")
                except OSError:
                    break
        winreg.DeleteKey(root_key, subkey)
    except FileNotFoundError:
        pass
    except OSError:
        pass


def unregister_file_associations(extensions: Tuple[str, ...] = ASSOCIATED_EXTENSIONS) -> Tuple[bool, str]:
    if sys.platform != "win32":
        return False, "File associations are only supported on Windows."

    import winreg

    try:
        for ext in extensions:
            norm_ext = ext if ext.startswith(".") else f".{ext}"
            prog_id = f"{PROGID_PREFIX}{norm_ext}"
            _delete_tree(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}")
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    rf"Software\Classes\{norm_ext}\OpenWithProgids",
                    0,
                    winreg.KEY_SET_VALUE,
                ) as ow:
                    winreg.DeleteValue(ow, prog_id)
            except OSError:
                pass

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\RegisteredApplications",
                0,
                winreg.KEY_SET_VALUE,
            ) as reg_apps:
                winreg.DeleteValue(reg_apps, APP_NAME)
        except OSError:
            pass

        _delete_tree(winreg.HKEY_CURRENT_USER, rf"Software\Clients\Media\{APP_NAME}")
        _delete_tree(winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\SKPlayer.exe")
        _notify_shell_associations_changed()
        logger.info("Unregistered SK Player file associations.")
        return True, f"Unregistered {APP_NAME} file associations."
    except OSError as exc:
        logger.error("Failed to unregister file associations: %s", exc)
        return False, f"Failed to unregister file associations: {exc}"


def open_windows_default_apps_settings() -> bool:
    if sys.platform != "win32":
        return False
    try:
        os.startfile("ms-settings:defaultapps")
        return True
    except Exception:
        try:
            subprocess.Popen(["cmd", "/c", "start", "", "ms-settings:defaultapps"])
            return True
        except Exception as exc:
            logger.error("Could not launch Default Apps settings: %s", exc)
            return False


def get_default_player_instructions() -> Dict[str, List[str]]:
    return {
        "steps": [
            "1. Click 'Register File Types' so Windows recognizes SK Player for video and audio formats.",
            "2. Click 'Windows Default Apps' (opens ms-settings:defaultapps).",
            "3. Search for 'SK Player' in the app list (or select .mp4, .mkv, .mp3) and set SK Player as default.",
            "4. Alternatively, right-click any media file in File Explorer -> Open with -> Choose another app -> SK Player -> Always.",
        ],
        "note": (
            "Modern Windows 10 and Windows 11 protect user file-type defaults via a cryptographic UserChoice hash. "
            "Applications cannot silently override existing defaults without your confirmation in Windows Settings."
        ),
    }
