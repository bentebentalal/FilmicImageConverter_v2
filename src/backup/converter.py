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
    
    def convert_file(self, filepath, metadata, source_colorspace, target_colorspace, 
                     output_path, bitdepth='half', compression='dwaa'):
        """Convert single file"""
        if self.callback:
            self.callback('converting', os.path.basename(filepath))
        
        args = [str(filepath)]
        
        # Colorspace conversion
        if source_colorspace != 'Auto-detect' and target_colorspace != 'Auto-detect':
            args.extend(['--colorconvert', source_colorspace, target_colorspace])
        elif target_colorspace != 'Auto-detect':
            args.extend(['--colorconvert', 'linear', target_colorspace])
        
        # Write colorspace metadata
        # NOTE: 'oiio:ColorSpace' is protected and can't be changed
        # But 'colorspace' and 'Exif:ColorSpace' work!
        if target_colorspace != 'Auto-detect':
            args.extend(['--sattrib', 'colorspace', target_colorspace])
            args.extend(['--sattrib', 'Exif:ColorSpace', target_colorspace])
        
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
    
    def convert_batch(self, file_list, metadata_dict, scanner, target_colorspace,
                      output_dir, template, output_format, bitdepth='half', 
                      compression='dwaa', max_workers=4):
        """Convert multiple files using per-file source colorspace"""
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
            
            # Get source colorspace for this specific file
            source_colorspace = scanner.get_source_colorspace(filepath)
            
            # Generate output filename
            output_name = generate_output_name(
                metadata, template, target_colorspace, output_format, index=i
            )
            output_path = output_dir / output_name
            
            tasks.append((filepath, metadata, source_colorspace, output_path))
        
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
                    compression
                ): filepath 
                for filepath, metadata, source_colorspace, output_path in tasks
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
