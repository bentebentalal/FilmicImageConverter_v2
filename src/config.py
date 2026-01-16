"""
FilmicImageConverter - Configuration
Author: Bentebent
"""

# Color Scheme (Terminal-inspired)
COLORS = {
    'bg_primary': '#1E1E1E',
    'bg_secondary': '#2B2B2B',
    'bg_panel': '#252526',
    'border': '#3E3E3E',
    'text_primary': '#D4D4D4',
    'text_secondary': '#808080',
    'text_muted': '#6A6A6A',
    
    # Status colors
    'success': '#7EC699',
    'warning': '#D19A66',
    'error': '#E06C75',
    'processing': '#61AFEF',
    'info': '#56B6C2',
    
    # Syntax highlighting
    'filename': '#E5C07B',
    'colorspace': '#C678DD',
    'resolution': '#61AFEF',
    'bitdepth': '#56B6C2',
    'path': '#98C379',
    
    # UI elements
    'selected': '#3E4451',
    'button': '#61AFEF',
    'button_hover': '#528BFF',
}

# Supported file formats
SUPPORTED_FORMATS = ['.exr', '.tx', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.dpx', '.hdr']

# Common colorspaces (OCIO)
COLORSPACES = [
    'Auto-detect',
    'Raw',          # NO COLOR CONVERSION - for data textures!
    'linear',
    'sRGB',
    'ACEScg',
    'ACES2065-1',
    'Rec709',
    'Rec2020',
    'DCI-P3',
    'Gamma2.2',
    'Gamma2.4',
    'Log',
]

# Bit depths
BIT_DEPTHS = [
    'Keep original',
    'uint8',
    'uint16',
    'half',
    'float',
]

# Output formats
OUTPUT_FORMATS = ['.exr', '.tx', '.jpg', '.png', '.tif', '.dpx']

# Resolution scaling options
RESOLUTION_SCALES = [
    '100% (Original)',
    '75%',
    '50%',
    '25%',
    'Custom...'
]

# Naming template variables
TEMPLATE_VARS = {
    '{name}': 'Original filename',
    '{colorspace}': 'Target colorspace',
    '{resolution}': 'Resolution (WxH)',
    '{width}': 'Width',
    '{height}': 'Height',
    '{bitdepth}': 'Bit depth',
    '{date}': 'Date (YYYYMMDD)',
    '{time}': 'Time (HHMMSS)',
    '{index}': 'Sequence number',
    '{ext}': 'File extension',
}

# Default settings
DEFAULT_TEMPLATE = '{name}_{colorspace}{ext}'
DEFAULT_OUTPUT_FORMAT = '.exr'
DEFAULT_BITDEPTH = 'Keep original'
DEFAULT_RESOLUTION_SCALE = '100% (Original)'
