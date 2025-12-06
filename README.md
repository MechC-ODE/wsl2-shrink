# WSL2 Virtual Disk Shrink Tool

Automates the process of compacting WSL2 VHDX files to reclaim disk space on Windows.

## Requirements

- Windows 10/11 with WSL2 installed
- Python 3.7 or higher
- Administrator privileges

## Features

- Automatically detects all installed WSL2 distributions
- Finds VHDX files for Ubuntu, Debian, Kali, openSUSE, and other distros
- Detects Docker Desktop WSL distributions
- Safely shuts down WSL before compacting
- Shows before/after sizes and space reclaimed
- Uses Windows `diskpart` for safe VHDX compaction

## Usage

### Option 1: Run normally (auto-elevate)
```powershell
python shrink.py
```
The script will request administrator privileges automatically.

### Option 2: Run as Administrator
Right-click PowerShell/Terminal → "Run as Administrator", then:
```powershell
cd C:\Development\Optix\optix7course
python shrink.py
```

### Option 3: Elevate via PowerShell
```powershell
Start-Process python -ArgumentList "shrink.py" -Verb RunAs
```

## What It Does

1. Scans for installed WSL distributions
2. Locates their VHDX virtual disk files
3. Shows current disk sizes
4. Asks for confirmation
5. Shuts down all WSL instances
6. Compacts each VHDX file using diskpart
7. Shows summary of space reclaimed

## Safety

⚠️ **Always backup your WSL data before running!**

The tool uses Windows built-in `diskpart` utility with read-only attach mode for safe compaction. However, it's always recommended to have backups of important data.

## Common Locations

The script searches for VHDX files in:
- `%LOCALAPPDATA%\Packages\*\LocalState\ext4.vhdx` (WSL distros)
- `%LOCALAPPDATA%\Docker\wsl\data\ext4.vhdx` (Docker Desktop)
- `%LOCALAPPDATA%\Docker\wsl\distro\ext4.vhdx` (Docker Desktop)

## Troubleshooting

**"No VHDX files found"**
- Ensure WSL2 is installed and you have at least one distribution
- Check that distributions are WSL2 (not WSL1): `wsl --list --verbose`

**"Failed to compact"**
- Make sure all WSL instances are fully shut down
- Close Docker Desktop if running
- Run from an Administrator terminal

**Python version errors**
- Requires Python 3.7+
- Check version: `python --version`

## Based On

https://stephenreescarter.net/how-to-shrink-a-wsl2-virtual-disk/
