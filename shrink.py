#!/usr/bin/env python3
"""
WSL2 Virtual Disk Shrink Tool
Based on: https://stephenreescarter.net/how-to-shrink-a-wsl2-virtual-disk/

Automates the process of compacting WSL2 VHDX files to reclaim disk space.
Requires administrator privileges to run diskpart.
"""

import subprocess
import os
import sys
import tempfile
import ctypes
from pathlib import Path
from dataclasses import dataclass
from typing import List


@dataclass
class WSLDistro:
    name: str
    state: str
    version: str
    vhdx_path: Path = None
    size_before: int = 0
    size_after: int = 0


def is_admin() -> bool:
    """Check if script is running with administrator privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except AttributeError:
        return False


def run_elevated():
    """Re-run the script with admin privileges."""
    script = sys.argv[0]
    params = " ".join(sys.argv[1:])
    ret = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, f'"{script}" {params}', None, 1
    )
    if ret <= 32:
        print(f"\nFailed to elevate (error code: {ret})")
        print("Please run this script from an Administrator PowerShell/CMD window.")
        input("\nPress Enter to exit...")
    sys.exit(0)


def get_wsl_distros() -> List[WSLDistro]:
    """Get list of installed WSL distributions."""
    result = subprocess.run(
        ["wsl.exe", "--list", "--verbose"],
        capture_output=True,
        text=True,
        encoding="utf-16-le",
    )
    
    distros = []
    lines = result.stdout.strip().split("\n")
    
    for line in lines[1:]:  # Skip header
        line = line.strip()
        if not line:
            continue
        
        # Handle default distro marker (*)
        is_default = line.startswith("*")
        line = line.lstrip("* ")
        
        parts = line.split()
        if len(parts) >= 3:
            name = parts[0]
            state = parts[1]
            version = parts[2]
            distros.append(WSLDistro(name=name, state=state, version=version))
    
    return distros


def find_vhdx_paths(distros: List[WSLDistro]) -> List[WSLDistro]:
    """Find VHDX file paths for each distribution."""
    local_appdata = Path(os.environ.get("LOCALAPPDATA", ""))
    packages_dir = local_appdata / "Packages"
    
    # Common vendor prefixes for WSL distros
    vendor_mappings = {
        "ubuntu": "CanonicalGroupLimited",
        "debian": "TheDebianProject",
        "kali": "KaliLinux",
        "opensuse": "openSUSE",
        "suse": "SUSE",
        "pengwin": "WhitewaterFoundryLtd",
        "wlinux": "WhitewaterFoundryLtd",
        "alpine": "Alpine",
        "fedora": "Fedora",
    }
    
    # Also check Docker Desktop locations
    docker_locations = [
        local_appdata / "Docker" / "wsl" / "data" / "ext4.vhdx",
        local_appdata / "Docker" / "wsl" / "distro" / "ext4.vhdx",
    ]
    
    for distro in distros:
        distro_lower = distro.name.lower()
        
        # Search packages directory for matching vendor
        if packages_dir.exists():
            for package_dir in packages_dir.iterdir():
                if not package_dir.is_dir():
                    continue
                
                package_name_lower = package_dir.name.lower()
                
                # Check if distro name appears in package name
                if distro_lower in package_name_lower:
                    vhdx_path = package_dir / "LocalState" / "ext4.vhdx"
                    if vhdx_path.exists():
                        distro.vhdx_path = vhdx_path
                        break
                
                # Check vendor mappings
                for distro_key, vendor in vendor_mappings.items():
                    if distro_key in distro_lower and vendor.lower() in package_name_lower:
                        vhdx_path = package_dir / "LocalState" / "ext4.vhdx"
                        if vhdx_path.exists():
                            distro.vhdx_path = vhdx_path
                            break
    
    # Add Docker if present
    for docker_path in docker_locations:
        if docker_path.exists():
            docker_distro = WSLDistro(
                name="docker-desktop-data",
                state="Unknown",
                version="2",
                vhdx_path=docker_path,
            )
            # Only add if not already in list
            if not any(d.name == "docker-desktop-data" for d in distros):
                distros.append(docker_distro)
    
    return distros


def get_file_size(path: Path) -> int:
    """Get file size in bytes."""
    try:
        return path.stat().st_size
    except (OSError, FileNotFoundError):
        return 0


def format_size(size_bytes: int) -> str:
    """Format bytes to human readable string."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} PB"


def shutdown_wsl() -> bool:
    """Shutdown all WSL instances."""
    print("Shutting down WSL...")
    result = subprocess.run(
        ["wsl.exe", "--shutdown"],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def compact_vhdx(vhdx_path: Path) -> bool:
    """Compact a VHDX file using diskpart."""
    # Create temporary script file for diskpart
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(f'select vdisk file="{vhdx_path}"\n')
        f.write("attach vdisk readonly\n")
        f.write("compact vdisk\n")
        f.write("detach vdisk\n")
        script_path = f.name
    
    try:
        print(f"  Running diskpart (this may take a while)...")
        result = subprocess.run(
            ["diskpart", "/s", script_path],
            capture_output=True,
            text=True,
        )
        
        if "successfully compacted" in result.stdout.lower():
            return True
        elif result.returncode == 0:
            return True
        else:
            print(f"  diskpart output: {result.stdout}")
            if result.stderr:
                print(f"  diskpart error: {result.stderr}")
            return False
    finally:
        os.unlink(script_path)


def main():
    print("=" * 60)
    print("WSL2 Virtual Disk Shrink Tool")
    print("=" * 60)
    print()
    
    # Check for Windows
    if sys.platform != "win32":
        print("ERROR: This script only works on Windows.")
        sys.exit(1)
    
    # Check for admin privileges
    if not is_admin():
        print("This script requires administrator privileges.")
        print("Attempting to restart with elevated permissions...")
        run_elevated()
        return
    
    # Get WSL distributions
    print("Scanning for WSL distributions...")
    distros = get_wsl_distros()
    
    if not distros:
        print("No WSL distributions found.")
        sys.exit(1)
    
    # Find VHDX paths
    distros = find_vhdx_paths(distros)
    
    # Filter to only distros with found VHDX files
    distros_with_vhdx = [d for d in distros if d.vhdx_path]
    
    if not distros_with_vhdx:
        print("No VHDX files found for any distribution.")
        print("\nDetected distributions:")
        for d in distros:
            print(f"  - {d.name} (State: {d.state}, Version: {d.version})")
        sys.exit(1)
    
    # Display found distributions and sizes
    print(f"\nFound {len(distros_with_vhdx)} VHDX file(s):\n")
    
    for distro in distros_with_vhdx:
        distro.size_before = get_file_size(distro.vhdx_path)
        print(f"  [{distro.name}]")
        print(f"    Path: {distro.vhdx_path}")
        print(f"    Current size: {format_size(distro.size_before)}")
        print()
    
    # Warning
    print("=" * 60)
    print("WARNING: Please ensure you have a backup of your WSL data!")
    print("This process will shut down all WSL instances.")
    print("=" * 60)
    print()
    
    # Confirm
    response = input("Continue? (yes/no): ").strip().lower()
    if response not in ("yes", "y"):
        print("Aborted.")
        sys.exit(0)
    
    print()
    
    # Shutdown WSL
    if not shutdown_wsl():
        print("WARNING: Failed to shutdown WSL cleanly. Continuing anyway...")
    
    # Compact each VHDX
    print("\nCompacting VHDX files...\n")
    
    results = []
    for distro in distros_with_vhdx:
        print(f"Processing {distro.name}...")
        
        success = compact_vhdx(distro.vhdx_path)
        distro.size_after = get_file_size(distro.vhdx_path)
        
        if success:
            saved = distro.size_before - distro.size_after
            print(f"  Done! Saved {format_size(saved)}")
        else:
            print(f"  Failed to compact.")
        
        results.append((distro, success))
        print()
    
    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    total_saved = 0
    for distro, success in results:
        saved = distro.size_before - distro.size_after
        total_saved += saved
        
        status = "OK" if success else "FAILED"
        print(f"\n  [{distro.name}] - {status}")
        print(f"    Before: {format_size(distro.size_before)}")
        print(f"    After:  {format_size(distro.size_after)}")
        print(f"    Saved:  {format_size(saved)}")
    
    print()
    print(f"Total space reclaimed: {format_size(total_saved)}")
    print()
    
    input("Press Enter to exit...")


if __name__ == "__main__":
    main()