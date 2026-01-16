"""
FilmicImageConverter - Main GUI
Author: Bentebent
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys
from pathlib import Path
from .config import COLORS, COLORSPACES, BIT_DEPTHS, OUTPUT_FORMATS, DEFAULT_TEMPLATE, TEMPLATE_VARS
from .scanner import FileScanner
from .converter import ImageConverter
from .utils import generate_output_name

class FilmicImageConverterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("FilmicImageConverter by Bentebent")
        self.root.geometry("1600x900")  # Wider for guide panel
        self.root.configure(bg=COLORS['bg_primary'])
        
        # Test oiiotool before starting
        self.test_oiiotool()
        
        # Data
        self.scanner = FileScanner(callback=self.scanner_callback)
        self.converter = ImageConverter(callback=self.converter_callback)
        self.selected_file = None
        
        # Settings
        self.target_colorspace = tk.StringVar(value='ACEScg')
        self.bitdepth = tk.StringVar(value='half')
        self.output_format = tk.StringVar(value='.exr')
        self.naming_template = tk.StringVar(value=DEFAULT_TEMPLATE)
        self.output_directory = tk.StringVar(value=str(Path.home() / 'FilmicImageConverter_Output'))
        
        # Guide panel state
        self.guide_visible = tk.BooleanVar(value=True)  # Visible by default
        
        self.setup_styles()
        self.create_widgets()
    
    def test_oiiotool(self):
        """Test if oiiotool is working"""
        print("\n" + "="*50)
        print("TESTING OIIOTOOL")
        print("="*50)
        
        from .utils import get_oiiotool_path, run_oiiotool
        
        oiiotool_path = get_oiiotool_path()
        print(f"oiiotool path: {oiiotool_path}")
        
        # Test if it exists
        import os
        if oiiotool_path != 'oiiotool':
            if os.path.exists(oiiotool_path):
                print(f"âœ“ File exists")
            else:
                print(f"âœ— File NOT found!")
                messagebox.showerror("Error", f"oiiotool.exe not found at:\n{oiiotool_path}\n\nPlease run build.bat first!")
                sys.exit(1)
        
        # Test if it runs
        print("Testing oiiotool --help...")
        success, stdout, stderr = run_oiiotool(['--help'])
        
        if success:
            print("âœ“ oiiotool is working!")
        else:
            print(f"âœ— oiiotool failed!")
            print(f"stdout: {stdout[:200]}")
            print(f"stderr: {stderr[:200]}")
            messagebox.showerror("Error", f"oiiotool.exe failed to run:\n\n{stderr}\n\nMake sure all DLLs are present.")
            sys.exit(1)
        
        print("="*50 + "\n")
        
    def setup_styles(self):
        """Setup custom ttk styles"""
        self.style = ttk.Style()
        self.style.theme_use('default')
        
        # Configure colors
        self.style.configure('Dark.TFrame', background=COLORS['bg_primary'])
        self.style.configure('Panel.TFrame', background=COLORS['bg_panel'], borderwidth=1, relief='solid')
        self.style.configure('Dark.TLabel', background=COLORS['bg_primary'], foreground=COLORS['text_primary'])
        self.style.configure('Dark.TButton', background=COLORS['button'], foreground=COLORS['text_primary'])
        
        # Configure Combobox style ONCE here
        self.style.configure('TCombobox', 
                            fieldbackground=COLORS['bg_secondary'],
                            background=COLORS['bg_secondary'],
                            foreground=COLORS['text_primary'],
                            selectbackground=COLORS['selected'],
                            selectforeground=COLORS['text_primary'])
        self.style.map('TCombobox',
                      fieldbackground=[('readonly', COLORS['bg_secondary'])],
                      selectbackground=[('readonly', COLORS['selected'])])
        
    def create_widgets(self):
        """Create all GUI widgets"""
        # Main container with left (main content) and right (guide) sections
        container = ttk.Frame(self.root, style='Dark.TFrame')
        container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Left side - main content
        self.main_content = ttk.Frame(container, style='Dark.TFrame')
        self.main_content.pack(side='left', fill='both', expand=True)
        
        # Right side - collapseable guide panel
        self.guide_panel = tk.Frame(container, bg=COLORS['bg_panel'], 
                                    highlightthickness=1, highlightbackground=COLORS['border'],
                                    width=450)
        
        # Create guide content
        self.create_guide_panel(self.guide_panel)
        
        # Pack guide panel by default (visible on startup)
        self.guide_panel.pack(side='right', fill='both', padx=(10, 0))
        self.guide_panel.pack_propagate(False)
        
        # Now create main content widgets
        main_frame = self.main_content
        
        # TOP SECTION - File Browser
        self.create_file_browser(main_frame)
        
        # MIDDLE SECTION - Metadata Panel (left) + Settings (right)
        middle_frame = ttk.Frame(main_frame, style='Dark.TFrame')
        middle_frame.pack(fill='both', expand=True, pady=10)
        
        # Left: Metadata
        self.create_metadata_panel(middle_frame)
        
        # Right: Conversion Settings
        self.create_settings_panel(middle_frame)
        
        # BOTTOM SECTION - Naming Rules + Preview
        self.create_naming_panel(main_frame)
        
        # CONTROLS
        self.create_controls(main_frame)
        
        # STATUS BAR
        self.create_status_bar(main_frame)
    
    def create_file_browser(self, parent):
        """File browser with file list"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1, 
                        highlightbackground=COLORS['border'])
        frame.pack(fill='both', expand=True)
        
        # Header
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=40)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="FILE BROWSER", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=8)
        
        # Buttons
        btn_frame = tk.Frame(header, bg=COLORS['bg_secondary'])
        btn_frame.pack(side='right', padx=10)
        
        # Guide toggle button
        self.guide_btn = self.create_button(btn_frame, "Guide ►", self.toggle_guide, 'info', width=10)
        self.guide_btn.pack(side='left', padx=2)
        
        self.create_button(btn_frame, "Add Files", self.add_files, 'info').pack(side='left', padx=2)
        self.create_button(btn_frame, "Add Folder", self.add_folder, 'info').pack(side='left', padx=2)
        self.create_button(btn_frame, "Clear All", self.clear_all, 'error').pack(side='left', padx=2)
        
        # File list (Treeview)
        list_frame = tk.Frame(frame, bg=COLORS['bg_panel'])
        list_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Scrollbar
        scrollbar = tk.Scrollbar(list_frame, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        # Treeview
        self.file_tree = ttk.Treeview(list_frame, columns=('source', 'status', 'resolution', 'bitdepth'),
                                      show='tree headings', selectmode='browse',
                                      yscrollcommand=scrollbar.set)
        self.file_tree.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.file_tree.yview)
        
        # Configure columns
        self.file_tree.column('#0', width=400, anchor='w')
        self.file_tree.column('source', width=150, anchor='center')
        self.file_tree.column('status', width=100, anchor='center')
        self.file_tree.column('resolution', width=150, anchor='center')
        self.file_tree.column('bitdepth', width=100, anchor='center')
        
        self.file_tree.heading('#0', text='Filename')
        self.file_tree.heading('source', text='Source Colorspace (double-click to change)')
        self.file_tree.heading('status', text='Status')
        self.file_tree.heading('resolution', text='Resolution')
        self.file_tree.heading('bitdepth', text='Bit Depth')
        
        # Configure tree style
        self.file_tree.tag_configure('unscanned', foreground=COLORS['text_secondary'])
        self.file_tree.tag_configure('scanned', foreground=COLORS['success'])
        self.file_tree.tag_configure('error', foreground=COLORS['error'])
        self.file_tree.tag_configure('warning', foreground=COLORS['warning'])
        self.file_tree.tag_configure('overridden', foreground=COLORS['warning'], font=('Consolas', 9, 'bold'))
        
        # Bind selection
        self.file_tree.bind('<<TreeviewSelect>>', self.on_file_select)
        
        # Bind double-click for changing source colorspace
        self.file_tree.bind('<Double-Button-1>', self.on_double_click)
        
        # Info banner about auto-detect
        info_banner = tk.Frame(frame, bg=COLORS['warning'], height=35)
        info_banner.pack(fill='x', padx=5, pady=(5, 0))
        info_banner.pack_propagate(False)
        
        tk.Label(info_banner, 
                text="⚠ VIKTIGT: Filnamn används för colorspace-detection (metadata fungerar ej). Dubbelklicka Source för att ändra.",
                font=('Consolas', 9, 'bold'),
                bg=COLORS['warning'], 
                fg=COLORS['bg_primary']).pack(side='left', padx=10, pady=7)
        
        # Configure treeview colors using the same style instance
        self.style.configure('Treeview', background=COLORS['bg_panel'], 
                       foreground=COLORS['text_primary'], 
                       fieldbackground=COLORS['bg_panel'],
                       font=('Consolas', 9))
        self.style.configure('Treeview.Heading', background=COLORS['bg_secondary'],
                       foreground=COLORS['text_primary'], font=('Consolas', 9, 'bold'))
        self.style.map('Treeview', background=[('selected', COLORS['selected'])])
    
    def create_metadata_panel(self, parent):
        """Metadata display panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'], width=400)
        frame.pack(side='left', fill='both', expand=False, padx=(0, 5))
        frame.pack_propagate(False)
        
        # Header
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="METADATA", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        # Content
        content = tk.Frame(frame, bg=COLORS['bg_panel'])
        content.pack(fill='both', expand=True, padx=10, pady=10)
        
        self.metadata_labels = {}
        fields = [
            ('Filename', 'filename'),
            ('Resolution', 'resolution'),
            ('Width', 'width'),
            ('Height', 'height'),
            ('Colorspace', 'colorspace'),
            ('Bit Depth', 'format'),
            ('Channels', 'channels'),
            ('Compression', 'compression'),
            ('File Size', 'size_mb'),
        ]
        
        for label_text, key in fields:
            row = tk.Frame(content, bg=COLORS['bg_panel'])
            row.pack(fill='x', pady=3)
            
            tk.Label(row, text=f"{label_text}:", font=('Consolas', 9),
                    bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=15, anchor='w').pack(side='left')
            
            value_label = tk.Label(row, text="â€”", font=('Consolas', 9, 'bold'),
                                  bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
            value_label.pack(side='left', fill='x', expand=True)
            
            self.metadata_labels[key] = value_label
    
    def create_settings_panel(self, parent):
        """Conversion settings panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'])
        frame.pack(side='left', fill='both', expand=True)
        
        # Header
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="CONVERSION SETTINGS", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        # Content
        content = tk.Frame(frame, bg=COLORS['bg_panel'])
        content.pack(fill='both', expand=True, padx=10, pady=10)
        # Colorspace settings
        cs_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        cs_frame.pack(fill='x', pady=5)
        
        tk.Label(cs_frame, text="Target Colorspace:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        self.create_dropdown(cs_frame, self.target_colorspace, COLORSPACES[1:]).pack(side='left', padx=5)  # Skip "Auto-detect"
        
        # Selected file source override
        source_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        source_frame.pack(fill='x', pady=10)
        
        tk.Label(source_frame, text="Selected File Source:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        
        self.selected_source_label = tk.Label(source_frame, text="(No file selected)", 
                                             font=('Consolas', 9),
                                             bg=COLORS['bg_panel'], fg=COLORS['text_muted'], anchor='w')
        self.selected_source_label.pack(side='left', padx=5)
        
        self.edit_source_btn = self.create_button(source_frame, "Edit Source", 
                                                   self.edit_selected_source, 'info', width=12)
        self.edit_source_btn.pack(side='left', padx=5)
        self.edit_source_btn.config(state='disabled')
        
        # Bit depth
        bd_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        bd_frame.pack(fill='x', pady=5)
        
        tk.Label(bd_frame, text="Bit Depth:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=12, anchor='w').pack(side='left')
        self.create_dropdown(bd_frame, self.bitdepth, BIT_DEPTHS).pack(side='left', padx=5)
        
        # Output format
        of_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        of_frame.pack(fill='x', pady=5)
        
        tk.Label(of_frame, text="Output Format:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=12, anchor='w').pack(side='left')
        self.create_dropdown(of_frame, self.output_format, OUTPUT_FORMATS).pack(side='left', padx=5)
        
        # Output directory
        od_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        od_frame.pack(fill='x', pady=10)
        
        tk.Label(od_frame, text="Output Dir:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=12, anchor='w').pack(side='left')
        
        tk.Entry(od_frame, textvariable=self.output_directory, font=('Consolas', 9),
                bg=COLORS['bg_secondary'], fg=COLORS['path'], insertbackground=COLORS['text_primary'],
                relief='flat').pack(side='left', fill='x', expand=True, padx=5)
        
        self.create_button(od_frame, "Browse", self.browse_output_dir, 'info', width=8).pack(side='left')
    
    def create_naming_panel(self, parent):
        """Naming rules and preview panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'])
        frame.pack(fill='x', pady=(10, 0))
        
        # Header
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="NAMING RULES", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        # Template
        template_frame = tk.Frame(frame, bg=COLORS['bg_panel'])
        template_frame.pack(fill='x', padx=10, pady=10)
        
        tk.Label(template_frame, text="Template:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=12, anchor='w').pack(side='left')
        
        tk.Entry(template_frame, textvariable=self.naming_template, font=('Consolas', 9),
                bg=COLORS['bg_secondary'], fg=COLORS['filename'], insertbackground=COLORS['text_primary'],
                relief='flat').pack(side='left', fill='x', expand=True, padx=5)
        
        self.create_button(template_frame, "Variables", self.show_template_vars, 'info', width=10).pack(side='left')
        
        # Warning about colorspace in filename
        warning_frame = tk.Frame(frame, bg=COLORS['bg_secondary'])
        warning_frame.pack(fill='x', padx=10, pady=(0, 10))
        
        tk.Label(warning_frame, 
                text="⚠ Include {colorspace} in template! Metadata writing doesn't work, filenames are essential.",
                font=('Consolas', 8), bg=COLORS['bg_secondary'], 
                fg=COLORS['warning'], anchor='w').pack(side='left', padx=10, pady=5)
        
        # Preview
        preview_frame = tk.Frame(frame, bg=COLORS['bg_panel'])
        preview_frame.pack(fill='x', padx=10, pady=(0, 10))
        
        # Headers
        header_row = tk.Frame(preview_frame, bg=COLORS['bg_panel'])
        header_row.pack(fill='x', pady=(0, 5))
        
        tk.Label(header_row, text="BEFORE", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=50, anchor='w').pack(side='left')
        tk.Label(header_row, text="â†’", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=5, anchor='center').pack(side='left')
        tk.Label(header_row, text="AFTER", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=50, anchor='w').pack(side='left')
        
        # Preview examples
        self.preview_frame = tk.Frame(preview_frame, bg=COLORS['bg_panel'])
        self.preview_frame.pack(fill='x')
        
        self.update_naming_preview()
        
        # Bind template change
        self.naming_template.trace('w', lambda *args: self.update_naming_preview())
        self.target_colorspace.trace('w', lambda *args: self.update_naming_preview())
        self.output_format.trace('w', lambda *args: self.update_naming_preview())
    
    def create_controls(self, parent):
        """Control buttons"""
        frame = tk.Frame(parent, bg=COLORS['bg_primary'])
        frame.pack(fill='x', pady=10)
        
        self.convert_btn = self.create_button(frame, "CONVERT ALL", self.convert_all, 'success', width=20, height=2)
        self.convert_btn.pack(side='left', padx=5)
        self.convert_btn.config(state='disabled')
    
    def create_status_bar(self, parent):
        """Status bar at bottom with console log"""
        # Status bar
        status_frame = tk.Frame(parent, bg=COLORS['bg_secondary'], height=30)
        status_frame.pack(fill='x', pady=(10, 0))
        status_frame.pack_propagate(False)
        
        self.status_label = tk.Label(status_frame, text="Ready", font=('Consolas', 9),
                                     bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'], anchor='w')
        self.status_label.pack(side='left', padx=10, fill='x', expand=True)
        
        self.progress_label = tk.Label(status_frame, text="Files: 0 | Scanned: 0", font=('Consolas', 9),
                                       bg=COLORS['bg_secondary'], fg=COLORS['info'], anchor='e')
        self.progress_label.pack(side='right', padx=10)
        
        # Console log
        log_frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                            highlightbackground=COLORS['border'])
        log_frame.pack(fill='both', expand=False, pady=(5, 0))
        
        log_header = tk.Frame(log_frame, bg=COLORS['bg_secondary'], height=25)
        log_header.pack(fill='x')
        log_header.pack_propagate(False)
        
        tk.Label(log_header, text="CONSOLE LOG", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=3)
        
        # Clear button
        clear_btn = tk.Button(log_header, text="Clear", font=('Consolas', 8),
                             bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'],
                             command=self.clear_log, relief='flat', cursor='hand2')
        clear_btn.pack(side='right', padx=5)
        
        # Log text widget
        log_container = tk.Frame(log_frame, bg=COLORS['bg_panel'])
        log_container.pack(fill='both', expand=True, padx=5, pady=5)
        
        scrollbar = tk.Scrollbar(log_container, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        self.log_text = tk.Text(log_container, height=8, font=('Consolas', 8),
                               bg=COLORS['bg_panel'], fg=COLORS['text_primary'],
                               yscrollcommand=scrollbar.set, wrap='word',
                               insertbackground=COLORS['text_primary'])
        self.log_text.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        # Color tags for log
        self.log_text.tag_config('info', foreground=COLORS['info'])
        self.log_text.tag_config('success', foreground=COLORS['success'])
        self.log_text.tag_config('warning', foreground=COLORS['warning'])
        self.log_text.tag_config('error', foreground=COLORS['error'])
    
    def create_button(self, parent, text, command, color_key, width=15, height=1):
        """Create custom styled button"""
        btn = tk.Button(parent, text=text, command=command, font=('Consolas', 9, 'bold'),
                       bg=COLORS[color_key], fg=COLORS['text_primary'],
                       activebackground=COLORS['button_hover'], activeforeground=COLORS['text_primary'],
                       relief='flat', cursor='hand2', width=width, height=height)
        return btn
    
    def create_guide_panel(self, parent):
        """Create the guide panel content"""
        # Header
        header = tk.Frame(parent, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="FILMIC ART GUIDE", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        # Close button
        close_btn = tk.Button(header, text="✕", font=('Consolas', 10, 'bold'),
                             bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'],
                             command=self.toggle_guide, relief='flat', cursor='hand2',
                             width=3)
        close_btn.pack(side='right', padx=5)
        
        # Scrollable content
        canvas_frame = tk.Frame(parent, bg=COLORS['bg_panel'])
        canvas_frame.pack(fill='both', expand=True)
        
        scrollbar = tk.Scrollbar(canvas_frame, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        canvas = tk.Canvas(canvas_frame, bg=COLORS['bg_panel'], 
                          yscrollcommand=scrollbar.set, highlightthickness=0)
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=canvas.yview)
        
        # Content frame inside canvas
        content = tk.Frame(canvas, bg=COLORS['bg_panel'])
        canvas_window = canvas.create_window((0, 0), window=content, anchor='nw')
        
        # Guide text
        guide_text = """══════════════════════════════════════
 FILMIC ART TEXTURE GUIDE
 (Scene-Linear Pipeline)
══════════════════════════════════════

 This guide is for Filmic Art's
 Blender scene-linear workflow
 (non-ACES pipeline).

 Scene-linear workflow:
   • All rendering in linear space
   • sRGB textures converted to linear
   • Final grading/LUT in compositing
     (After Effects, Nuke, etc.)

══════════════════════════════════════

┌─ WORKFLOW ──────────────────────┐

 1. Convert in FilmicImageConverter
    • Color: Convert to sRGB encoding
    • Data:  Keep as Linear (no transform)

 2. In Blender Image Texture node
    • Color: Set to "sRGB"
    • Data:  Set to "Non-Color"

 3. Blender converts sRGB→Linear at render
 
 4. Final LUT applied in compositing

└──────────────────────────────────┘

┌─ TEXTURE TYPES ─────────────────┐

 COLOR TEXTURES (→ sRGB encoding):
   • BaseColor / Albedo
   • Emissive
   Common: .png, .jpg

 DATA TEXTURES (→ Linear):
   • Normal maps
   • Roughness / Metalness
   • Height / Displacement
   • Masks / Opacity / Alpha
   • Ambient Occlusion
   Common: .png, .jpg, .tif

 HDRI / IBL:
   • Keep as Linear (no color transform)
   • In Blender: Set to "Non-Color"
     (means: use raw data, no color curve)
   Common: .exr 32-bit

└──────────────────────────────────┘

┌─ NAMING CONVENTION ─────────────┐

 texture_BaseColor_sRGB.exr
   → Set to "sRGB" in Blender

 texture_Normal_Linear.exr
   → Set to "Non-Color"

 texture_Roughness_Linear.exr
   → Set to "Non-Color"

 environment_Linear.exr
   → Set to "Non-Color"

└──────────────────────────────────┘

┌─ QUICK RULE ────────────────────┐

 COLOR? → Convert to sRGB encoding
 DATA?  → Keep as Linear

 Typical inputs:
   Color → PNG/JPG (texture vendors)
   Data  → PNG/JPG or 16-bit TIFF
   HDRI  → EXR 32-bit
   Disp  → EXR or TIFF 32-bit

└──────────────────────────────────┘

⚠ IMPORTANT:
  • Never use .tx cache as source
  • Always convert from originals
  • Include colorspace in filename
  • sRGB is INPUT encoding,
    not working space

══════════════════════════════════════
"""
        
        tk.Label(content, text=guide_text, font=('Consolas', 8),
                bg=COLORS['bg_panel'], fg=COLORS['text_primary'],
                justify='left', anchor='nw').pack(padx=15, pady=15)
        
        # Update canvas scroll region
        content.update_idletasks()
        canvas.config(scrollregion=canvas.bbox('all'))
        
        # Bind canvas resize
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind('<Configure>', on_canvas_configure)
    
    def toggle_guide(self):
        """Toggle guide panel visibility"""
        if self.guide_visible.get():
            # Hide guide
            self.guide_panel.pack_forget()
            self.guide_btn.config(text="◄ Guide")
            self.guide_visible.set(False)
        else:
            # Show guide
            self.guide_panel.pack(side='right', fill='both', padx=(10, 0))
            self.guide_panel.pack_propagate(False)
            self.guide_btn.config(text="Guide ►")
            self.guide_visible.set(True)
    
    def create_dropdown(self, parent, variable, values):
        """Create dropdown menu"""
        dropdown = ttk.Combobox(parent, textvariable=variable, values=values, 
                               font=('Consolas', 9), state='readonly', width=20)
        return dropdown
    
    # Event handlers
    def add_files(self):
        """Add files dialog"""
        files = filedialog.askopenfilenames(
            title="Select Image Files",
            filetypes=[
                ("All Supported", "*.exr *.tx *.jpg *.jpeg *.png *.tif *.tiff"),
                ("EXR Files", "*.exr"),
                ("TX Files", "*.tx"),
                ("JPEG Files", "*.jpg *.jpeg"),
                ("PNG Files", "*.png"),
                ("TIFF Files", "*.tif *.tiff"),
            ]
        )
        
        if files:
            self.log(f"Adding {len(files)} files...", 'info')
            added = self.scanner.add_files(files)
            for filepath in added:
                self.file_tree.insert('', 'end', filepath, text=os.path.basename(filepath),
                                     values=('Auto-detect', 'Scanning...', '—', '—'), tags=('unscanned',))
            self.update_progress()
            self.log(f"Added {len(added)} files, starting scan...", 'success')
            
            # Auto-scan added files
            if added:
                self.auto_scan_files(added)
    
    def add_folder(self):
        """Add folder dialog"""
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            added = self.scanner.add_folder(folder)
            for filepath in added:
                self.file_tree.insert('', 'end', filepath, text=os.path.basename(filepath),
                                     values=('Auto-detect', 'Scanning...', '—', '—'), tags=('unscanned',))
            self.update_progress()
            self.update_status(f"Added {len(added)} files from folder")
            
            # Auto-scan added files
            if added:
                self.auto_scan_files(added)
    
    def auto_scan_files(self, files_to_scan):
        """Auto-scan newly added files in background"""
        import threading
        def scan_worker():
            for filepath in files_to_scan:
                self.scanner.scan_file(filepath)
        threading.Thread(target=scan_worker, daemon=True).start()
    
    def clear_all(self):
        """Clear all files"""
        if messagebox.askyesno("Clear All", "Remove all files from list?"):
            self.scanner.clear_all()
            self.file_tree.delete(*self.file_tree.get_children())
            self.update_progress()
            self.update_status("Cleared all files")
            self.convert_btn.config(state='disabled')
    
    def browse_output_dir(self):
        """Browse for output directory"""
        folder = filedialog.askdirectory(title="Select Output Directory")
        if folder:
            self.output_directory.set(folder)
    
    def _scan_complete(self):
        """Called after scanning completes"""
        self.convert_btn.config(state='normal')
        self.update_status("Scan complete")
        self.update_naming_preview()
    
    def convert_all(self):
        """Convert all scanned files"""
        if self.scanner.get_scanned_count() == 0:
            messagebox.showwarning("No Files Ready", "Please wait for files to finish scanning")
            return
        
        output_dir = self.output_directory.get()
        if not output_dir:
            messagebox.showerror("No Output Directory", "Please select an output directory")
            return
        
        self.convert_btn.config(state='disabled')
        self.update_status("Converting files...")
        
        # Convert in thread
        import threading
        threading.Thread(target=self._convert_thread, daemon=True).start()
    
    def _convert_thread(self):
        """Background conversion thread"""
        results = self.converter.convert_batch(
            self.scanner.files,
            self.scanner.get_all_metadata(),
            self.scanner,  # Pass scanner to get per-file source colorspace
            self.target_colorspace.get(),
            self.output_directory.get(),
            self.naming_template.get(),
            self.output_format.get(),
            self.bitdepth.get(),
            compression='dwaa',
            max_workers=2
        )
        self.root.after(0, lambda: self._convert_complete(results))
    
    def _convert_complete(self, results):
        """Called after conversion completes"""
        self.convert_btn.config(state='normal')
        
        success_count = sum(1 for success, _ in results.values() if success)
        fail_count = len(results) - success_count
        
        self.update_status(f"Conversion complete: {success_count} success, {fail_count} failed")
        messagebox.showinfo("Conversion Complete", 
                           f"Successfully converted {success_count} files\nFailed: {fail_count}")
    
    def on_file_select(self, event):
        """Handle file selection in tree"""
        selection = self.file_tree.selection()
        if selection:
            filepath = selection[0]
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                self.update_metadata_display(metadata)
                self._update_selected_source_label()
                self.edit_source_btn.config(state='normal')
        else:
            self.edit_source_btn.config(state='disabled')
            self.selected_source_label.config(text="(No file selected)", fg=COLORS['text_muted'])
    
    def show_template_vars(self):
        """Show template variables help"""
        msg = "Available template variables:\n\n"
        for var, desc in TEMPLATE_VARS.items():
            msg += f"{var:20s} - {desc}\n"
        messagebox.showinfo("Template Variables", msg)
    
    def on_double_click(self, event):
        """Handle double-click on tree item"""
        # Get which column was clicked
        region = self.file_tree.identify_region(event.x, event.y)
        if region != 'cell':
            return
        
        column = self.file_tree.identify_column(event.x)
        item = self.file_tree.identify_row(event.y)
        
        # If clicked on source column (column #1)
        if column == '#1' and item:
            self.file_tree.selection_set(item)
            self.change_source_colorspace(item)
    
    def edit_selected_source(self):
        """Edit source colorspace for currently selected file"""
        selection = self.file_tree.selection()
        if not selection:
            return
        filepath = selection[0]
        self.change_source_colorspace(filepath)
    
    def change_source_colorspace(self, filepath):
        """Allow user to manually set source colorspace for a file"""
        if not filepath:
            return
        
        current = self.scanner.get_source_colorspace(filepath)
        metadata = self.scanner.get_metadata(filepath)
        detected = metadata.get('colorspace', 'Unknown') if metadata else 'Unknown'
        
        # Create dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Set Source Colorspace")
        dialog.geometry("450x250")
        dialog.configure(bg=COLORS['bg_primary'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center dialog
        dialog.geometry(f"+{self.root.winfo_x() + 500}+{self.root.winfo_y() + 300}")
        
        # Content
        tk.Label(dialog, text=f"File: {os.path.basename(filepath)}", 
                font=('Consolas', 9, 'bold'), bg=COLORS['bg_primary'], 
                fg=COLORS['filename']).pack(pady=10)
        
        # Show detected vs current
        info_frame = tk.Frame(dialog, bg=COLORS['bg_secondary'])
        info_frame.pack(fill='x', padx=20, pady=10)
        
        tk.Label(info_frame, text=f"Auto-detected: {detected}", 
                font=('Consolas', 9), bg=COLORS['bg_secondary'], 
                fg=COLORS['text_secondary']).pack(pady=3)
        
        tk.Label(info_frame, text=f"Current: {current}", 
                font=('Consolas', 9), bg=COLORS['bg_secondary'], 
                fg=COLORS['success'] if current != detected else COLORS['text_secondary']).pack(pady=3)
        
        tk.Label(dialog, text="Select Source Colorspace:", 
                font=('Consolas', 9, 'bold'), bg=COLORS['bg_primary'], 
                fg=COLORS['text_primary']).pack(pady=10)
        
        # Dropdown
        selected = tk.StringVar(value=current)
        dropdown = ttk.Combobox(dialog, textvariable=selected, 
                               values=COLORSPACES[1:],  # Skip "Auto-detect"
                               font=('Consolas', 9), state='readonly', width=30)
        dropdown.pack(pady=10)
        
        # Buttons
        btn_frame = tk.Frame(dialog, bg=COLORS['bg_primary'])
        btn_frame.pack(pady=20)
        
        def apply():
            new_colorspace = selected.get()
            self.scanner.set_source_colorspace(filepath, new_colorspace)
            self._update_tree_source_colorspace(filepath, new_colorspace)
            self._update_selected_source_label()
            self.log(f"Changed {os.path.basename(filepath)} source to: {new_colorspace}", 'success')
            dialog.destroy()
        
        def reset():
            self.scanner.clear_override(filepath)
            self._update_tree_source_colorspace(filepath, detected)
            self._update_selected_source_label()
            self.log(f"Reset {os.path.basename(filepath)} to auto-detect: {detected}", 'info')
            dialog.destroy()
        
        def cancel():
            dialog.destroy()
        
        self.create_button(btn_frame, "Apply", apply, 'success', width=10).pack(side='left', padx=5)
        self.create_button(btn_frame, "Reset to Auto", reset, 'warning', width=12).pack(side='left', padx=5)
        self.create_button(btn_frame, "Cancel", cancel, 'error', width=10).pack(side='left', padx=5)
    
    def _update_tree_source_colorspace(self, filepath, source_colorspace):
        """Update the source colorspace column in tree"""
        if not self.file_tree.exists(filepath):
            return
        
        current_values = self.file_tree.item(filepath, 'values')
        if current_values:
            # Add warning symbol if overridden
            is_overridden = filepath in self.scanner.colorspace_overrides
            source_display = f"{source_colorspace} ⚠" if is_overridden else source_colorspace
            
            # Update source column (index 0)
            new_values = (source_display,) + current_values[1:]
            
            # Set appropriate tag
            if is_overridden:
                tag = 'overridden'
            else:
                metadata = self.scanner.get_metadata(filepath)
                tag = 'scanned' if metadata else 'unscanned'
            
            self.file_tree.item(filepath, values=new_values, tags=(tag,))
    
    def _update_selected_source_label(self):
        """Update the selected file source label in settings panel"""
        selection = self.file_tree.selection()
        if not selection:
            self.selected_source_label.config(text="(No file selected)", fg=COLORS['text_muted'])
            return
        
        filepath = selection[0]
        source_cs = self.scanner.get_source_colorspace(filepath)
        metadata = self.scanner.get_metadata(filepath)
        detected = metadata.get('colorspace', 'Unknown') if metadata else 'Unknown'
        
        is_overridden = filepath in self.scanner.colorspace_overrides
        
        if is_overridden:
            text = f"{source_cs} ⚠ (Manual Override)"
            color = COLORS['warning']
        else:
            text = f"{source_cs} (Auto-detected)"
            color = COLORS['success']
        
        self.selected_source_label.config(text=text, fg=color)
    
    # Update functions
    def update_metadata_display(self, metadata):
        """Update metadata panel"""
        self.metadata_labels['filename'].config(text=metadata.get('filename', 'â€”'))
        self.metadata_labels['resolution'].config(text=metadata.get('resolution', 'â€”'))
        self.metadata_labels['width'].config(text=str(metadata.get('width', 'â€”')))
        self.metadata_labels['height'].config(text=str(metadata.get('height', 'â€”')))
        self.metadata_labels['colorspace'].config(text=metadata.get('colorspace', 'â€”'))
        self.metadata_labels['format'].config(text=metadata.get('format', 'â€”'))
        self.metadata_labels['channels'].config(text=metadata.get('channels', 'â€”'))
        self.metadata_labels['compression'].config(text=metadata.get('compression', 'â€”'))
        self.metadata_labels['size_mb'].config(text=f"{metadata.get('size_mb', 0):.2f} MB")
    
    def update_naming_preview(self):
        """Update naming preview"""
        # Clear existing preview
        for widget in self.preview_frame.winfo_children():
            widget.destroy()
        
        # Show first 3 files as examples
        metadata_dict = self.scanner.get_all_metadata()
        if not metadata_dict:
            # Show example if no files
            example_meta = {
                'filename': 'shot_001.exr',
                'colorspace': 'linear',
                'resolution': '1920x1080',
                'width': 1920,
                'height': 1080,
                'format': 'half'
            }
            output_name = generate_output_name(
                example_meta,
                self.naming_template.get(),
                self.target_colorspace.get(),
                self.output_format.get(),
                index=1
            )
            self._add_preview_row('shot_001.exr', output_name, 'example')
        else:
            for i, (filepath, metadata) in enumerate(list(metadata_dict.items())[:3], start=1):
                output_name = generate_output_name(
                    metadata,
                    self.naming_template.get(),
                    self.target_colorspace.get(),
                    self.output_format.get(),
                    index=i
                )
                self._add_preview_row(metadata['filename'], output_name, 'file')
    
    def _add_preview_row(self, before, after, row_type):
        """Add a preview row"""
        row = tk.Frame(self.preview_frame, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=2)
        
        color = COLORS['filename'] if row_type == 'file' else COLORS['text_muted']
        
        tk.Label(row, text=before, font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=color, width=50, anchor='w').pack(side='left')
        tk.Label(row, text="â†’", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=5, anchor='center').pack(side='left')
        tk.Label(row, text=after, font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_panel'], fg=COLORS['success'], width=50, anchor='w').pack(side='left')
    
    def update_status(self, message):
        """Update status bar"""
        self.status_label.config(text=message)
    
    def update_progress(self):
        """Update progress counter"""
        total = self.scanner.get_file_count()
        scanned = self.scanner.get_scanned_count()
        self.progress_label.config(text=f"Files: {total} | Scanned: {scanned}")
    
    def log(self, message, level='info'):
        """Add message to console log"""
        import datetime
        timestamp = datetime.datetime.now().strftime('%H:%M:%S')
        log_line = f"[{timestamp}] {message}\n"
        
        self.log_text.insert('end', log_line, level)
        self.log_text.see('end')
        
        # Also print to console for debugging
        print(f"[{level.upper()}] {message}")
    
    def clear_log(self):
        """Clear console log"""
        self.log_text.delete('1.0', 'end')
    
    # Callbacks
    def scanner_callback(self, event, *args):
        """Handle scanner events"""
        if event == 'scanning':
            filename = args[0]
            self.root.after(0, lambda: self.log(f"Scanning: {filename}", 'info'))
            self.root.after(0, lambda: self.update_status(f"Scanning: {filename}"))
        
        elif event == 'scanned':
            filepath, metadata = args
            self.root.after(0, lambda: self.log(f"Scanned: {os.path.basename(filepath)} - {metadata.get('resolution', '?')} {metadata.get('colorspace', '?')}", 'success'))
            self.root.after(0, lambda: self._update_tree_item(filepath, metadata, 'scanned'))
            self.root.after(0, self.update_progress)
            # Enable convert button if we have scanned files
            if self.scanner.get_scanned_count() > 0:
                self.root.after(0, lambda: self.convert_btn.config(state='normal'))
        
        elif event == 'error':
            message = args[0]
            self.root.after(0, lambda: self.log(f"ERROR: {message}", 'error'))
            self.root.after(0, lambda: self.update_status(f"Error: {message}"))
    
    def converter_callback(self, event, *args):
        """Handle converter events"""
        if event == 'converting':
            filename = args[0]
            self.root.after(0, lambda: self.update_status(f"Converting: {filename}"))
        
        elif event == 'converted':
            filename, output_path = args
            self.root.after(0, lambda: self.update_status(f"Converted: {filename}"))
        
        elif event == 'error':
            message = args[0]
            self.root.after(0, lambda: self.update_status(f"Error: {message}"))
    
    def _update_tree_item(self, filepath, metadata, status):
        """Update tree item with metadata"""
        if not self.file_tree.exists(filepath):
            return
        
        tag = 'scanned' if status == 'scanned' else 'error'
        
        # Get source colorspace (override or detected)
        source_cs = self.scanner.get_source_colorspace(filepath)
        
        # Check if overridden
        if filepath in self.scanner.colorspace_overrides:
            source_display = f"{source_cs} ⚠"
            tag = 'overridden'
        else:
            source_display = source_cs
        
        self.file_tree.item(filepath, values=(
            source_display,
            'Ready' if status == 'scanned' else 'Error',
            metadata.get('resolution', '—'),
            metadata.get('format', '—')
        ), tags=(tag,))



def run_gui():
    """Run the application"""
    try:
        root = tk.Tk()
        app = FilmicImageConverterGUI(root)
        root.mainloop()
    except Exception as e:
        import traceback
        error_msg = f"GUI Error: {e}\n\n{traceback.format_exc()}"
        print(error_msg)
        try:
            import tkinter.messagebox as mb
            mb.showerror("Error", f"Failed to start GUI:\n\n{e}")
        except:
            pass
        raise
