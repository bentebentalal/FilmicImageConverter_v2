"""
FilmicImageConverter - Utility Functions
Author: Bentebent
"""

import subprocess
import os
import sys
from pathlib import Path
from datetime import datetime
from .config import SUPPORTED_FORMATS

def detect_texture_type(filename):
    """
    Detect texture type from filename.
    Returns: ('type', 'recommended_target_colorspace')
    
    Types:
    - Color: BaseColor, Albedo, Diffuse, Emissive → sRGB (color conversion)
    - Data: Normal, Roughness, Metalness, Height, AO, Mask, Opacity, Alpha → Raw (NO conversion!)
    - HDRI: Environment maps, lighting → Raw (NO conversion!)
    """
    filename_lower = filename.lower()
    
    # HDRI / Environment maps (check FIRST - highest priority!)
    hdri_keywords = ['hdri', 'environment', 'env', 'skybox', 'ibl', 'light', 'lighting', 'sky', 'studio']
    for keyword in hdri_keywords:
        if keyword in filename_lower:
            return ('HDRI', 'Raw')
    
    # Color textures (need sRGB encoding)
    color_keywords = ['basecolor', 'albedo', 'diffuse', 'color', 'emissive', 'emission']
    for keyword in color_keywords:
        if keyword in filename_lower:
            return ('Color', 'sRGB')
    
    # Data textures (NO color conversion - keep raw values!)
    data_keywords = [
        'normal', 'norm', 'nrm',
        'roughness', 'rough',
        'metalness', 'metallic', 'metal',
        'height', 'displacement', 'disp',
        'ao', 'ambient', 'occlusion',
        'mask', 'opacity', 'alpha',
        'bump', 'specular', 'spec',
        'gloss', 'glossiness'
    ]
    for keyword in data_keywords:
        if keyword in filename_lower:
            return ('Data', 'Raw')
    
    # Default: Unknown (user must decide)
    # Note: .exr files without keywords will be Unknown, user can change type
    return ('Unknown', 'Raw')

def get_oiiotool_path():
    """Get path to bundled oiiotool.exe"""
    if getattr(sys, 'frozen', False):
        # Running as bundled exe
        base_path = sys._MEIPASS
    else:
        # Running as script
        base_path = Path(__file__).parent.parent
    
    oiiotool_path = Path(base_path) / 'oiiotool.exe'
    
    if not oiiotool_path.exists():
        return 'oiiotool'
    
    return str(oiiotool_path)

def run_oiiotool(args, capture_output=True):
    """Run oiiotool command and return output"""
    oiiotool = get_oiiotool_path()
    cmd = [oiiotool] + args
    
    # print(f"[DEBUG] Running: {' '.join(cmd)}")  # Uncomment for deep debugging
    
    try:
        # Hide console window on Windows
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            timeout=30,
            startupinfo=startupinfo
        )
        
        if result.returncode == 0:
            if not result.stdout.strip() and result.stderr.strip():
                return True, result.stderr, ""
            return True, result.stdout, result.stderr
        else:
            return False, result.stdout, result.stderr
            
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)

def resolve_colorspace(filepath, raw_metadata_val, nchannels):
    """
    [LOGIC MODULE] Resolves active color space by prioritizing filename intent.
    """
    filename = os.path.basename(filepath).lower()
    meta = raw_metadata_val.lower() if raw_metadata_val else ""

    # --- RULE 1: Explicit Filename Overrides ---
    if "acescg" in filename:
        if "rec709" in meta or "srgb" in meta:
            print(f"[LOGIC] Conflict: Filename 'ACEScg' overrides header '{raw_metadata_val}'")
        return "ACEScg"

    if "raw" in filename or "utility" in filename:
        return "Raw"
    
    if "srgb" in filename:
        return "sRGB"
    
    if "linear" in filename and "rec709" not in filename: 
        return "Linear"

    # --- RULE 2: Channel Heuristics ---
    try:
        if int(nchannels) == 1:
            return "Raw"
    except (ValueError, TypeError):
        pass

    # --- RULE 3: Fallback to Metadata ---
    if meta and meta != "unknown":
        return raw_metadata_val

    return "Unknown"

def extract_metadata(filepath):
    """Extract metadata and apply logic resolution"""
    # print(f"Scanning: {os.path.basename(filepath)}")
    
    metadata = {
        'filepath': filepath,
        'filename': os.path.basename(filepath),
        'exists': os.path.exists(filepath),
        'size_mb': os.path.getsize(filepath) / (1024 * 1024) if os.path.exists(filepath) else 0,
    }
    
    # 1. Raw Extraction
    args = [str(filepath), '--echo', 
            '{TOP.width}|{TOP.height}|{TOP.format}|{TOP.nchannels}']
    success, stdout, stderr = run_oiiotool(args)
    
    raw_colorspace = "unknown"
    
    if success and stdout.strip():
        parts = stdout.strip().split('|')
        if len(parts) >= 4:
            try:
                metadata['width'] = int(parts[0])
                metadata['height'] = int(parts[1])
                metadata['resolution'] = f"{parts[0]}x{parts[1]}"
                metadata['format'] = parts[2]
                metadata['channels'] = parts[3]
            except:
                pass

    # 2. Get Raw Colorspace Header
    colorspace_fields = ["colorspace", "Exif:ColorSpace", "color_space", "oiio:ColorSpace"]
    for field in colorspace_fields:
        args = [str(filepath), '--echo', f"{{TOP.'{field}'}}"]
        success, stdout, _ = run_oiiotool(args)
        if success and stdout.strip() and stdout.strip() != field:
            raw_colorspace = stdout.strip()
            break

    # 3. Apply Logic Resolution
    metadata['colorspace'] = resolve_colorspace(
        filepath, 
        raw_colorspace, 
        metadata.get('channels', 0)
    )
    
    # 4. Detect texture type
    texture_type, recommended_target = detect_texture_type(metadata['filename'])
    metadata['texture_type'] = texture_type
    metadata['recommended_target'] = recommended_target
    
    # Defaults
    metadata.setdefault('width', 0)
    metadata.setdefault('height', 0)
    metadata.setdefault('resolution', 'unknown')
    metadata.setdefault('format', 'unknown')
    metadata.setdefault('channels', 'unknown')
    metadata.setdefault('compression', 'none')
    
    return metadata

def generate_output_name(metadata, template, target_colorspace, output_format, index=None):
    """Generate output filename from template"""
    name = Path(metadata['filename']).stem
    
    replacements = {
        '{name}': name,
        '{colorspace}': target_colorspace.replace(' ', '_'),
        '{resolution}': metadata.get('resolution', 'unknown'),
        '{width}': str(metadata.get('width', 0)),
        '{height}': str(metadata.get('height', 0)),
        '{bitdepth}': metadata.get('format', 'unknown'),
        '{date}': datetime.now().strftime('%Y%m%d'),
        '{time}': datetime.now().strftime('%H%M%S'),
        '{index}': str(index).zfill(4) if index is not None else '0000',
        '{ext}': output_format,
    }
    
    output_name = template
    for key, value in replacements.items():
        output_name = output_name.replace(key, value)
    
    return output_name

def validate_file(filepath):
    """Check if file exists and is supported format"""
    if not os.path.exists(filepath):
        return False, "File does not exist"
    
    ext = os.path.splitext(filepath)[1].lower()
    if ext not in SUPPORTED_FORMATS:
        return False, f"Unsupported format: {ext}"
    
    return True, "OK"
