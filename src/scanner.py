"""
FilmicImageConverter - File Scanner
Author: Bentebent
"""

import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from .utils import extract_metadata, validate_file
from .config import SUPPORTED_FORMATS

class FileScanner:
    def __init__(self, callback=None):
        self.callback = callback
        self.files = []
        self.metadata_cache = {}
        self.colorspace_overrides = {}  # Store manual source colorspace overrides per file
        
        # Per-file settings storage
        self.file_settings = {}  # filepath -> {'target_colorspace': str, 'bitdepth': str, 'resolution_scale': str}
    
    def add_files(self, filepaths):
        """Add files to scanner"""
        added = []
        for filepath in filepaths:
            filepath = str(filepath)
            if filepath not in self.files:
                valid, msg = validate_file(filepath)
                if valid:
                    self.files.append(filepath)
                    added.append(filepath)
                    # Initialize default settings for this file
                    self._init_file_settings(filepath)
                else:
                    if self.callback:
                        self.callback('error', f"{os.path.basename(filepath)}: {msg}")
        return added
    
    def add_folder(self, folder_path, recursive=True):
        """Add all supported files from folder"""
        folder_path = Path(folder_path)
        added = []
        
        if recursive:
            pattern = '**/*'
        else:
            pattern = '*'
        
        for ext in SUPPORTED_FORMATS:
            for filepath in folder_path.glob(f'{pattern}{ext}'):
                if filepath.is_file():
                    filepath_str = str(filepath)
                    if filepath_str not in self.files:
                        self.files.append(filepath_str)
                        added.append(filepath_str)
                        # Initialize default settings for this file
                        self._init_file_settings(filepath_str)
        
        return added
    
    def _init_file_settings(self, filepath):
        """Initialize default settings for a file"""
        # Will be updated with recommended settings after scanning
        self.file_settings[filepath] = {
            'target_colorspace': 'Raw',  # Default: no color conversion
            'bitdepth': 'half',
            'resolution_scale': '100% (Original)',
            'output_format': '.exr'
        }
    
    def remove_file(self, filepath):
        """Remove file from scanner"""
        if filepath in self.files:
            self.files.remove(filepath)
            if filepath in self.metadata_cache:
                del self.metadata_cache[filepath]
            if filepath in self.file_settings:
                del self.file_settings[filepath]
            if filepath in self.colorspace_overrides:
                del self.colorspace_overrides[filepath]
    
    def clear_all(self):
        """Clear all files"""
        self.files.clear()
        self.metadata_cache.clear()
        self.colorspace_overrides.clear()
        self.file_settings.clear()
    
    def scan_file(self, filepath):
        """Scan single file and extract metadata"""
        if self.callback:
            self.callback('scanning', os.path.basename(filepath))
        
        print(f"\n[SCANNER] Starting scan of: {filepath}")
        print(f"[SCANNER] File exists: {os.path.exists(filepath)}")
        
        metadata = extract_metadata(filepath)
        
        if metadata:
            print(f"[SCANNER] Successfully extracted metadata")
            print(f"[SCANNER] Texture type: {metadata.get('texture_type')}")
            print(f"[SCANNER] Recommended target: {metadata.get('recommended_target')}")
            
            self.metadata_cache[filepath] = metadata
            
            # Update file settings with recommended target colorspace
            if filepath in self.file_settings:
                self.file_settings[filepath]['target_colorspace'] = metadata.get('recommended_target', 'linear')
            
            if self.callback:
                self.callback('scanned', filepath, metadata)
            return True, metadata
        else:
            error_msg = f"Failed to extract metadata from {os.path.basename(filepath)}"
            print(f"[SCANNER] ERROR: {error_msg}")
            if self.callback:
                self.callback('error', error_msg)
            return False, None
    
    def scan_all(self, max_workers=4):
        """Scan all files in parallel"""
        results = {}
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {
                executor.submit(self.scan_file, filepath): filepath 
                for filepath in self.files
            }
            
            for future in as_completed(future_to_file):
                filepath = future_to_file[future]
                try:
                    success, metadata = future.result()
                    results[filepath] = (success, metadata)
                except Exception as e:
                    results[filepath] = (False, None)
                    if self.callback:
                        self.callback('error', f"Error scanning {os.path.basename(filepath)}: {str(e)}")
        
        return results
    
    def get_metadata(self, filepath):
        """Get cached metadata for file"""
        return self.metadata_cache.get(filepath)
    
    def get_all_metadata(self):
        """Get all cached metadata"""
        return self.metadata_cache.copy()
    
    def get_file_count(self):
        """Get number of files"""
        return len(self.files)
    
    def get_scanned_count(self):
        """Get number of scanned files"""
        return len(self.metadata_cache)
    
    def set_source_colorspace(self, filepath, colorspace):
        """Set manual source colorspace override for a file"""
        self.colorspace_overrides[filepath] = colorspace
        if self.callback:
            self.callback('override_set', filepath, colorspace)
    
    def get_source_colorspace(self, filepath):
        """Get source colorspace (override if set, otherwise detected)"""
        if filepath in self.colorspace_overrides:
            return self.colorspace_overrides[filepath]
        
        metadata = self.get_metadata(filepath)
        if metadata:
            return metadata.get('colorspace', 'Unknown')
        
        return 'Unknown'
    
    def clear_override(self, filepath):
        """Clear manual override for a file"""
        if filepath in self.colorspace_overrides:
            del self.colorspace_overrides[filepath]
            if self.callback:
                self.callback('override_cleared', filepath)
    
    # Per-file settings methods
    def get_file_settings(self, filepath):
        """Get settings for a specific file"""
        return self.file_settings.get(filepath, {
            'target_colorspace': 'Raw',
            'bitdepth': 'half',
            'resolution_scale': '100% (Original)',
            'output_format': '.exr'
        })
    
    def set_file_settings(self, filepath, settings):
        """Set settings for a specific file"""
        if filepath in self.file_settings:
            self.file_settings[filepath].update(settings)
        else:
            self.file_settings[filepath] = settings
        
        if self.callback:
            self.callback('settings_updated', filepath, settings)
    
    def get_file_setting(self, filepath, key):
        """Get a specific setting for a file"""
        return self.file_settings.get(filepath, {}).get(key)
    
    def set_file_setting(self, filepath, key, value):
        """Set a specific setting for a file"""
        if filepath not in self.file_settings:
            self._init_file_settings(filepath)
        self.file_settings[filepath][key] = value
        
        if self.callback:
            self.callback('setting_updated', filepath, key, value)
