"""
FilmicImageConverter - Main Entry Point
Author: Bentebent
"""

import sys
import os

# Add vcpkg DLLs to PATH before anything else
vcpkg_bin = os.path.join(os.path.dirname(__file__), 'vcpkg', 'installed', 'x64-windows', 'bin')
if os.path.exists(vcpkg_bin):
    os.environ['PATH'] = vcpkg_bin + os.pathsep + os.environ.get('PATH', '')
    print(f"[SETUP] Added to PATH: {vcpkg_bin}")

# Ensure we can import from src
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

if __name__ == '__main__':
    try:
        # Import here to catch import errors
        from src.gui import run_gui
        run_gui()
    except Exception as e:
        # Show error in console and wait
        print("\n" + "="*50)
        print("ERROR STARTING APPLICATION")
        print("="*50)
        print(f"\nError: {e}\n")
        
        import traceback
        traceback.print_exc()
        
        print("\n" + "="*50)
        input("\nPress Enter to exit...")
        sys.exit(1)
