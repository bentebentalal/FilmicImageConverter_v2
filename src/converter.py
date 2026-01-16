"""
FilmicImageConverter - Image Converter
Author: Bentebent
"""

import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from .utils import run_oiiotool, generate_output_name

class ImageConverter:
    def __init__(self, callback=None):
        self.callback = callback
    
    def _parse_resolution_scale(self, scale_str, original_width, original_height):
        """
        Parse resolution scale string and return target width, height.
        
        scale_str can be:
        - '100% (Original)' -> original resolution
        - '75%' -> 75% of original
        - '50%' -> 50% of original
        - '25%' -> 25% of original
        - 'Custom...' -> will be handled separately
        - '1920x1080' -> specific resolution
        - '50%' -> percentage
        """
        if '(Original)' in scale_str or scale_str == '100%':
            return None, None  # No scaling
        
        # Parse percentage
        if '%' in scale_str:
            try:
                percent = float(scale_str.replace('%', '').strip()) / 100.0
                target_w = int(original_width * percent)
                target_h = int(original_height * percent)
                return target_w, target_h
            except:
                return None, None
        
        # Parse specific resolution (e.g., "1920x1080")
        if 'x' in scale_str.lower():
            try:
                parts = scale_str.lower().split('x')
                target_w = int(parts[0].strip())
                target_h = int(parts[1].strip())
                return target_w, target_h
            except:
                return None, None
        
        return None, None
    
    def convert_file(self, filepath, metadata, source_colorspace, target_colorspace, 
                     output_path, bitdepth='half', compression='dwaa', resolution_scale='100% (Original)'):
        """Convert single file"""
        if self.callback:
            self.callback('converting', os.path.basename(filepath))
        
        args = [str(filepath)]
        
        # Resolution scaling (before colorspace conversion)
        target_w, target_h = self._parse_resolution_scale(
            resolution_scale,
            metadata.get('width', 0),
            metadata.get('height', 0)
        )
        
        if target_w and target_h:
            args.extend(['--resize', f'{target_w}x{target_h}'])
            if self.callback:
                self.callback('info', f"Scaling to {target_w}x{target_h}")
        
        # Colorspace conversion - SKIP if target is 'Raw'!
        # 'Raw' means: NO color conversion, just format conversion (for data textures)
        if target_colorspace != 'Raw' and target_colorspace != 'Auto-detect':
            if source_colorspace != 'Auto-detect':
                args.extend(['--colorconvert', source_colorspace, target_colorspace])
            else:
                args.extend(['--colorconvert', 'linear', target_colorspace])
            
            # Write colorspace metadata only if we did a conversion
            args.extend(['--sattrib', 'colorspace', target_colorspace])
            args.extend(['--sattrib', 'Exif:ColorSpace', target_colorspace])
        else:
            # Raw = no color conversion, but we can still note it in metadata
            if target_colorspace == 'Raw':
                args.extend(['--sattrib', 'colorspace', 'linear'])
                args.extend(['--sattrib', 'Exif:ColorSpace', 'linear'])
        
        # Output settings
        output_args = []
        if bitdepth != 'Keep original':
            output_args.append(f'type={bitdepth}')
        
        if compression != 'none':
            output_args.append(f'compression={compression}')
        
        if output_args:
            output_spec = f"-o:{':'.join(output_args)}"
            args.extend([output_spec, str(output_path)])
        else:
            args.extend(['-o', str(output_path)])
        
        # Run conversion
        success, stdout, stderr = run_oiiotool(args)
        
        if success:
            if self.callback:
                self.callback('converted', os.path.basename(filepath), output_path)
            return True, output_path
        else:
            error_msg = stderr if stderr else "Unknown error"
            if self.callback:
                self.callback('error', f"Failed to convert {os.path.basename(filepath)}: {error_msg}")
            return False, error_msg
    
    def convert_batch(self, file_list, metadata_dict, scanner, 
                      output_dir, template, 
                      compression='dwaa', max_workers=4):
        """
        Convert multiple files using per-file settings from scanner.
        Each file has its own target_colorspace, bitdepth, resolution_scale, output_format.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        results = {}
        
        # Prepare conversion tasks
        tasks = []
        for i, filepath in enumerate(file_list, start=1):
            metadata = metadata_dict.get(filepath)
            if not metadata:
                results[filepath] = (False, "No metadata available")
                continue
            
            # Get per-file settings
            file_settings = scanner.get_file_settings(filepath)
            target_colorspace = file_settings.get('target_colorspace', 'linear')
            bitdepth = file_settings.get('bitdepth', 'half')
            resolution_scale = file_settings.get('resolution_scale', '100% (Original)')
            output_format = file_settings.get('output_format', '.exr')
            
            # Get source colorspace for this specific file
            source_colorspace = scanner.get_source_colorspace(filepath)
            
            # Generate output filename
            output_name = generate_output_name(
                metadata, template, target_colorspace, output_format, index=i
            )
            output_path = output_dir / output_name
            
            tasks.append((filepath, metadata, source_colorspace, target_colorspace,
                         output_path, bitdepth, compression, resolution_scale))
        
        # Execute conversions
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {
                executor.submit(
                    self.convert_file, 
                    filepath, 
                    metadata, 
                    source_colorspace,
                    target_colorspace, 
                    output_path, 
                    bitdepth, 
                    compression,
                    resolution_scale
                ): filepath 
                for filepath, metadata, source_colorspace, target_colorspace, \
                    output_path, bitdepth, compression, resolution_scale in tasks
            }
            
            for future in as_completed(future_to_file):
                filepath = future_to_file[future]
                try:
                    success, result = future.result()
                    results[filepath] = (success, result)
                except Exception as e:
                    results[filepath] = (False, str(e))
                    if self.callback:
                        self.callback('error', f"Exception converting {os.path.basename(filepath)}: {str(e)}")
        
        return results
