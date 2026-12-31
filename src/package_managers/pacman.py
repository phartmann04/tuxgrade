"""Pacman package manager update module.

This module provides functions to check Pacman availability and perform
system package updates using Pacman.
"""

import os

from src.helper import runner

_PACMAN_CONF = "/etc/pacman.conf"
_DEFAULT_CACHEDIR = "/var/cache/pacman/pkg"
_DEFAULT_DBPATH = "/var/lib/pacman"


def _check_pacman_installed() -> bool:
    """Check if Pacman is installed on the system.

    Returns:
        True if Pacman is available, False otherwise.
    """
    try:
        runner.run(["pacman", "--version"])
        return True
    except runner.CommandError:
        return False


def _pacman_conf_option(name: str) -> list[str]:
    """Return the uncommented values of an option in pacman.conf."""
    values = []
    try:
        with open(_PACMAN_CONF) as conf:
            lines = conf.readlines()
    except OSError:
        return values

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, value = line.split("=", 1)
        else:
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            key, value = parts
        if key.strip() == name:
            values.append(value.strip())
    return values


def _remove_empty_download_dirs():
    """Remove empty leftover download-* directories from the pacman caches.

    Pacman 7.1.0 leaks these (owned by the sandbox user) whenever a
    transaction needs no downloads, and pacman -Sc then fails on each one.
    Only empty directories are touched: a non-empty one may hold a
    resumable .part file or belong to a running download. Skipped entirely
    while the pacman database is locked.
    """
    cachedirs = _pacman_conf_option("CacheDir") or [_DEFAULT_CACHEDIR]
    dbpath = (_pacman_conf_option("DBPath") or [_DEFAULT_DBPATH])[0]

    if os.path.exists(os.path.join(dbpath, "db.lck")):
        print("Warning: pacman database is locked; skipping cleanup of "
              "leftover download-* directories.")
        return

    for directory in cachedirs + [os.path.join(dbpath, "sync")]:
        if not os.path.isdir(directory):
            continue
        find = ["sudo", "find", directory, "-mindepth", "1", "-maxdepth", "1",
                "-type", "d", "-name", "download-*"]
        runner.run(find + ["-empty", "-delete"], check=False)
        leftover = runner.run(find + ["!", "-empty", "-print"],
                              check=False, capture=True)
        if leftover.stdout and leftover.stdout.strip():
            print("Warning: non-empty download-* directories left untouched "
                  "(pacman -Sc may still report errors for them):")
            print(leftover.stdout.strip())


def update_pacman():
    """Update all Pacman packages on the system.

    Raises:
        RuntimeError: If Pacman is not installed on the system.
    """
    if not _check_pacman_installed():
        raise RuntimeError("Pacman is not installed on this system.")
    runner.run(["sudo", "pacman", "-Syu"])


def pacman_clean_cache():
    """Clean the Pacman package cache."""
    if not _check_pacman_installed():
        raise RuntimeError("Pacman is not installed on this system.")
    _remove_empty_download_dirs()
    runner.run(["sudo", "pacman", "-Sc"])
