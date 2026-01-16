"""
FilmicImageConverter - Main GUI
Author: Bentebent

UPDATED: Per-file settings, multi-select, bulk edit, resolution scaling
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import sys
from pathlib import Path
from .config import COLORS, COLORSPACES, BIT_DEPTHS, OUTPUT_FORMATS, RESOLUTION_SCALES, DEFAULT_TEMPLATE, TEMPLATE_VARS
from .scanner import FileScanner
from .converter import ImageConverter
from .utils import generate_output_name

class FilmicImageConverterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("FilmicImageConverter by Bentebent - Per-File Settings")
        self.root.geometry("1700x950")  # Increased height for convert button
        self.root.configure(bg=COLORS['bg_primary'])
        
        # Test oiiotool before starting
        self.test_oiiotool()
        
        # Data
        self.scanner = FileScanner(callback=self.scanner_callback)
        self.converter = ImageConverter(callback=self.converter_callback)
        self.checked_files = set()  # Track which files are checked for removal
        
        # Global settings (only for naming and output dir)
        self.naming_template = tk.StringVar(value=DEFAULT_TEMPLATE)
        self.output_directory = tk.StringVar(value=str(Path.home() / 'FilmicImageConverter_Output'))
        
        # Per-file settings (shown in settings panel for selected file(s))
        self.current_target_colorspace = tk.StringVar(value='Raw')
        self.current_bitdepth = tk.StringVar(value='half')
        self.current_output_format = tk.StringVar(value='.exr')
        self.current_resolution_scale = tk.StringVar(value='100% (Original)')
        
        # Bind setting changes to update selected files
        self.current_target_colorspace.trace('w', self._on_setting_changed)
        self.current_bitdepth.trace('w', self._on_setting_changed)
        self.current_output_format.trace('w', self._on_setting_changed)
        self.current_resolution_scale.trace('w', self._on_setting_changed)
        
        self._setting_update_in_progress = False  # Prevent recursive updates
        
        # Guide panel state
        self.guide_visible = tk.BooleanVar(value=False)  # Closed by default
        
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
        
        import os
        if oiiotool_path != 'oiiotool':
            if os.path.exists(oiiotool_path):
                print(f"✓ File exists")
            else:
                print(f"✗ File NOT found!")
                messagebox.showerror("Error", f"oiiotool.exe not found at:\n{oiiotool_path}\n\nPlease run build.bat first!")
                sys.exit(1)
        
        print("Testing oiiotool --help...")
        success, stdout, stderr = run_oiiotool(['--help'])
        
        if success:
            print("✓ oiiotool is working!")
        else:
            print(f"✗ oiiotool failed!")
            print(f"stdout: {stdout[:200]}")
            print(f"stderr: {stderr[:200]}")
            messagebox.showerror("Error", f"oiiotool.exe failed to run:\n\n{stderr}\n\nMake sure all DLLs are present.")
            sys.exit(1)
        
        print("="*50 + "\n")
    
    def setup_styles(self):
        """Setup custom ttk styles"""
        self.style = ttk.Style()
        self.style.theme_use('default')
        
        self.style.configure('Dark.TFrame', background=COLORS['bg_primary'])
        self.style.configure('Panel.TFrame', background=COLORS['bg_panel'], borderwidth=1, relief='solid')
        self.style.configure('Dark.TLabel', background=COLORS['bg_primary'], foreground=COLORS['text_primary'])
        self.style.configure('Dark.TButton', background=COLORS['button'], foreground=COLORS['text_primary'])
        
        self.style.configure('TCombobox', 
                            fieldbackground=COLORS['bg_secondary'],
                            background=COLORS['bg_secondary'],
                            foreground=COLORS['text_primary'],
                            selectbackground=COLORS['selected'],
                            selectforeground=COLORS['text_primary'])
        self.style.map('TCombobox',
                      fieldbackground=[('readonly', COLORS['bg_secondary'])],
                      selectbackground=[('readonly', COLORS['selected'])])
        
        self.style.configure('Treeview', background=COLORS['bg_panel'], 
                       foreground=COLORS['text_primary'], 
                       fieldbackground=COLORS['bg_panel'],
                       font=('Consolas', 9))
        self.style.configure('Treeview.Heading', background=COLORS['bg_secondary'],
                       foreground=COLORS['text_primary'], font=('Consolas', 9, 'bold'))
        self.style.map('Treeview', background=[('selected', COLORS['selected'])])
    
    def create_widgets(self):
        """Create all GUI widgets"""
        container = ttk.Frame(self.root, style='Dark.TFrame')
        container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Main content (left)
        self.main_content = ttk.Frame(container, style='Dark.TFrame')
        self.main_content.pack(side='left', fill='both', expand=True)
        
        # Guide panel (right)
        self.guide_panel = tk.Frame(container, bg=COLORS['bg_panel'], 
                                    highlightthickness=1, highlightbackground=COLORS['border'],
                                    width=450)
        self.create_guide_panel(self.guide_panel)
        # Don't pack by default - guide is closed on startup
        # self.guide_panel.pack(side='right', fill='both', padx=(10, 0))
        self.guide_panel.pack_propagate(False)
        
        main_frame = self.main_content
        
        # File browser
        self.create_file_browser(main_frame)
        
        # Middle section - don't expand too much
        middle_frame = ttk.Frame(main_frame, style='Dark.TFrame')
        middle_frame.pack(fill='x', expand=False, pady=10)
        
        self.create_metadata_panel(middle_frame)
        self.create_settings_panel(middle_frame)
        
        # Naming panel
        self.create_naming_panel(main_frame)
        
        # Status bar
        self.create_status_bar(main_frame)
    
    def create_file_browser(self, parent):
        """File browser with file list"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1, 
                        highlightbackground=COLORS['border'], height=200)
        frame.pack(fill='x', expand=False)  # Fixed height
        frame.pack_propagate(False)  # Keep fixed height
        
        # Header
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=40)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="FILE BROWSER (Multi-select with Ctrl/Shift)", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=8)
        
        # Buttons
        btn_frame = tk.Frame(header, bg=COLORS['bg_secondary'])
        btn_frame.pack(side='right', padx=10)
        
        self.create_button(btn_frame, "Add Files", self.add_files, 'info').pack(side='left', padx=2)
        self.create_button(btn_frame, "Add Folder", self.add_folder, 'info').pack(side='left', padx=2)
        self.create_button(btn_frame, "ℹ️ Color vs Data", self.show_color_vs_data_info, 'warning', width=16).pack(side='left', padx=2)
        self.guide_btn = self.create_button(btn_frame, "◄ Guide", self.toggle_guide, 'info', width=10)
        self.guide_btn.pack(side='left', padx=2)
        self.create_button(btn_frame, "Clear Selected", self.remove_selected, 'error', width=14).pack(side='left', padx=2)
        
        # File list (Treeview) with EXTENDED selectmode for multi-select
        list_frame = tk.Frame(frame, bg=COLORS['bg_panel'])
        list_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        scrollbar = tk.Scrollbar(list_frame, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        # Treeview with checkbox column
        self.file_tree = ttk.Treeview(list_frame, columns=('check', 'type', 'target', 'source', 'status', 'resolution', 'scale'),
                                      show='tree headings', selectmode='browse',  # Single select for editing
                                      yscrollcommand=scrollbar.set)
        self.file_tree.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.file_tree.yview)
        
        # Configure columns
        self.file_tree.column('#0', width=300, anchor='w')
        self.file_tree.column('check', width=40, anchor='center')
        self.file_tree.column('type', width=100, anchor='center')
        self.file_tree.column('target', width=120, anchor='center')
        self.file_tree.column('source', width=120, anchor='center')
        self.file_tree.column('status', width=80, anchor='center')
        self.file_tree.column('resolution', width=120, anchor='center')
        self.file_tree.column('scale', width=100, anchor='center')
        
        self.file_tree.heading('#0', text='Filename')
        self.file_tree.heading('check', text='☐', command=self.toggle_all_checks)
        self.file_tree.heading('type', text='Type')
        self.file_tree.heading('target', text='Target →')
        self.file_tree.heading('source', text='Source')
        self.file_tree.heading('status', text='Status')
        self.file_tree.heading('resolution', text='Resolution')
        self.file_tree.heading('scale', text='Scale')
        
        # Tags
        self.file_tree.tag_configure('unscanned', foreground=COLORS['text_secondary'])
        self.file_tree.tag_configure('scanned', foreground=COLORS['success'])
        self.file_tree.tag_configure('error', foreground=COLORS['error'])
        self.file_tree.tag_configure('warning', foreground=COLORS['warning'])
        self.file_tree.tag_configure('overridden', foreground=COLORS['warning'], font=('Consolas', 9, 'bold'))
        self.file_tree.tag_configure('color', foreground=COLORS['colorspace'])
        self.file_tree.tag_configure('data', foreground=COLORS['info'])
        self.file_tree.tag_configure('hdri', foreground='#FFD700')  # Gold color for HDRI
        
        # Bind selection
        self.file_tree.bind('<<TreeviewSelect>>', self.on_file_select)
        self.file_tree.bind('<Double-Button-1>', self.on_double_click)
        self.file_tree.bind('<Button-1>', self.on_tree_click)  # For checkbox clicks
        
        # Checked count label
        check_info = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        check_info.pack(fill='x', padx=5, pady=(5, 0))
        check_info.pack_propagate(False)
        
        self.checked_count_label = tk.Label(check_info, text="0 files checked", 
                                           font=('Consolas', 9, 'bold'),
                                           bg=COLORS['bg_secondary'], fg=COLORS['info'])
        self.checked_count_label.pack(side='left', padx=10, pady=5)
        
        # Info banner - FIXED: Dark text on light background for readability!
        info_banner = tk.Frame(frame, bg='#E0F7FA', height=35)  # Light cyan background
        info_banner.pack(fill='x', padx=5, pady=(5, 0))
        info_banner.pack_propagate(False)
        
        tk.Label(info_banner, 
                text="ℹ️ Auto-detect: Color→sRGB | Data/HDRI→Raw. Click 'Edit' button in metadata to change Type or Source.",
                font=('Consolas', 9, 'bold'),
                bg='#E0F7FA', 
                fg='#00363A').pack(side='left', padx=10, pady=7)  # Dark text on light background
    
    def create_metadata_panel(self, parent):
        """Metadata display panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'], width=320)
        frame.pack(side='left', fill='both', expand=False, padx=(0, 5))
        frame.pack_propagate(False)
        
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="METADATA", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        content = tk.Frame(frame, bg=COLORS['bg_panel'])
        content.pack(fill='both', expand=True, padx=10, pady=10)
        
        self.metadata_labels = {}
        
        # Filename
        row = tk.Frame(content, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=3)
        tk.Label(row, text="Filename:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        value_label = tk.Label(row, text="—", font=('Consolas', 9, 'bold'),
                              bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
        value_label.pack(side='left', fill='x', expand=True)
        self.metadata_labels['filename'] = value_label
        
        # Type with EDIT button
        row = tk.Frame(content, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=3)
        tk.Label(row, text="Type:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        value_label = tk.Label(row, text="—", font=('Consolas', 9, 'bold'),
                              bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
        value_label.pack(side='left', fill='x', expand=True)
        self.metadata_labels['texture_type'] = value_label
        self.create_button(row, "Edit", self.edit_type, 'warning', width=6).pack(side='right', padx=2)
        
        # Output Preview (NEW!)
        row = tk.Frame(content, bg=COLORS['bg_secondary'])
        row.pack(fill='x', pady=8)
        tk.Label(row, text="→ Output Name:", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg='#FFD700', width=18, anchor='w').pack(side='left', padx=5)
        value_label = tk.Label(row, text="—", font=('Consolas', 8, 'bold'),
                              bg=COLORS['bg_secondary'], fg='#7EC699', anchor='w', wraplength=200)
        value_label.pack(side='left', fill='x', expand=True, padx=5, pady=3)
        self.metadata_labels['output_preview'] = value_label
        
        # Resolution
        row = tk.Frame(content, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=3)
        tk.Label(row, text="Resolution:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        value_label = tk.Label(row, text="—", font=('Consolas', 9, 'bold'),
                              bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
        value_label.pack(side='left', fill='x', expand=True)
        self.metadata_labels['resolution'] = value_label
        
        # Width/Height on same row
        row = tk.Frame(content, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=3)
        tk.Label(row, text="Width × Height:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        value_label = tk.Label(row, text="— × —", font=('Consolas', 9, 'bold'),
                              bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
        value_label.pack(side='left', fill='x', expand=True)
        self.metadata_labels['width_height'] = value_label
        
        # Source Colorspace with EDIT button
        row = tk.Frame(content, bg=COLORS['bg_panel'])
        row.pack(fill='x', pady=3)
        tk.Label(row, text="Source Colorspace:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        value_label = tk.Label(row, text="—", font=('Consolas', 9, 'bold'),
                              bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
        value_label.pack(side='left', fill='x', expand=True)
        self.metadata_labels['colorspace'] = value_label
        self.create_button(row, "Edit", self.edit_source, 'warning', width=6).pack(side='right', padx=2)
        
        # Bit Depth, Channels, Compression, File Size
        for label_text, key in [('Bit Depth', 'format'), ('Channels', 'channels'), 
                                ('Compression', 'compression'), ('File Size', 'size_mb')]:
            row = tk.Frame(content, bg=COLORS['bg_panel'])
            row.pack(fill='x', pady=3)
            tk.Label(row, text=f"{label_text}:", font=('Consolas', 9),
                    bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
            value_label = tk.Label(row, text="—", font=('Consolas', 9, 'bold'),
                                  bg=COLORS['bg_panel'], fg=COLORS['colorspace'], anchor='w')
            value_label.pack(side='left', fill='x', expand=True)
            self.metadata_labels[key] = value_label
    
    def create_settings_panel(self, parent):
        """Per-file conversion settings panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'])
        frame.pack(side='left', fill='both', expand=True)
        
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="PER-FILE CONVERSION SETTINGS", font=('Consolas', 10, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        content = tk.Frame(frame, bg=COLORS['bg_panel'])
        content.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Selected files indicator
        self.selected_files_label = tk.Label(content, text="No files selected", 
                                            font=('Consolas', 9, 'bold'),
                                            bg=COLORS['bg_panel'], fg=COLORS['warning'])
        self.selected_files_label.pack(pady=5)
        
        # Output preview - PROMINENT in settings panel!
        output_preview_frame = tk.Frame(content, bg='#2E7D32')  # Dark green background
        output_preview_frame.pack(fill='x', pady=5)
        
        tk.Label(output_preview_frame, text="→ Output:", font=('Consolas', 8, 'bold'),
                bg='#2E7D32', fg='#FFD700', width=10, anchor='w').pack(side='left', padx=5)
        
        self.output_preview_label = tk.Label(output_preview_frame, text="(Select file to see preview)", 
                                            font=('Consolas', 8, 'bold'),
                                            bg='#2E7D32', fg='#7EC699', anchor='w', wraplength=450)
        self.output_preview_label.pack(side='left', fill='x', expand=True, padx=5, pady=5)
        
        # Texture Type dropdown (NEW!)
        type_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        type_frame.pack(fill='x', pady=5)
        
        tk.Label(type_frame, text="Texture Type:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        
        self.current_texture_type = tk.StringVar(value='Unknown')
        type_dropdown = self.create_dropdown(type_frame, self.current_texture_type, 
                                             ['Color', 'Data', 'HDRI', 'Unknown'])
        type_dropdown.pack(side='left', padx=5)
        
        # Bind type change to update target colorspace recommendation
        self.current_texture_type.trace('w', self._on_type_changed)
        
        # Target colorspace
        cs_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        cs_frame.pack(fill='x', pady=5)
        
        tk.Label(cs_frame, text="Target Colorspace:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        self.create_dropdown(cs_frame, self.current_target_colorspace, COLORSPACES[1:]).pack(side='left', padx=5)
        
        # Source colorspace section - MORE VISIBLE
        source_frame = tk.Frame(content, bg=COLORS['bg_secondary'])
        source_frame.pack(fill='x', pady=5, padx=5)
        
        tk.Label(source_frame, text="Source Colorspace:", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary'], width=18, anchor='w').pack(side='left', padx=5)
        
        self.source_display_label = tk.Label(source_frame, text="(Select file)", 
                                             font=('Consolas', 9),
                                             bg=COLORS['bg_secondary'], fg=COLORS['text_muted'], anchor='w')
        self.source_display_label.pack(side='left', padx=5, fill='x', expand=True)
        
        self.edit_source_btn2 = self.create_button(source_frame, "Edit Source", 
                                                   self.edit_source, 'warning', width=12)
        self.edit_source_btn2.pack(side='left', padx=5)
        self.edit_source_btn2.config(state='disabled')
        
        # Bit depth
        bd_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        bd_frame.pack(fill='x', pady=5)
        
        tk.Label(bd_frame, text="Bit Depth:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        self.create_dropdown(bd_frame, self.current_bitdepth, BIT_DEPTHS).pack(side='left', padx=5)
        
        # Resolution scale
        rs_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        rs_frame.pack(fill='x', pady=5)
        
        tk.Label(rs_frame, text="Resolution Scale:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        self.res_scale_dropdown = self.create_dropdown(rs_frame, self.current_resolution_scale, RESOLUTION_SCALES)
        self.res_scale_dropdown.pack(side='left', padx=5)
        self.res_scale_dropdown.bind('<<ComboboxSelected>>', self._on_resolution_scale_selected)
        
        # Output format
        of_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        of_frame.pack(fill='x', pady=5)
        
        tk.Label(of_frame, text="Output Format:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        self.create_dropdown(of_frame, self.current_output_format, OUTPUT_FORMATS).pack(side='left', padx=5)
        
        # Bulk edit buttons - COMPACT
        bulk_btn_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        bulk_btn_frame.pack(fill='x', pady=5)
        
        self.create_button(bulk_btn_frame, "Apply to Checked", self.bulk_apply_settings, 'success', width=18).pack(side='left', padx=3)
        self.create_button(bulk_btn_frame, "Reset Checked", self.bulk_reset_settings, 'warning', width=15).pack(side='left', padx=3)
        
        # Output directory (global)
        separator = tk.Frame(content, bg=COLORS['border'], height=2)
        separator.pack(fill='x', pady=8)
        
        tk.Label(content, text="GLOBAL SETTINGS", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_panel'], fg=COLORS['text_primary']).pack(pady=5)
        
        od_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        od_frame.pack(fill='x', pady=5)
        
        tk.Label(od_frame, text="Output Dir:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=18, anchor='w').pack(side='left')
        
        tk.Entry(od_frame, textvariable=self.output_directory, font=('Consolas', 9),
                bg=COLORS['bg_secondary'], fg=COLORS['path'], insertbackground=COLORS['text_primary'],
                relief='flat').pack(side='left', fill='x', expand=True, padx=5)
        
        self.create_button(od_frame, "Browse", self.browse_output_dir, 'info', width=8).pack(side='left')
        
        # Convert button in global settings - SMALLER
        convert_frame = tk.Frame(content, bg=COLORS['bg_panel'])
        convert_frame.pack(fill='x', pady=5)
        
        tk.Label(convert_frame, text="(Converts ALL files in list)", 
                font=('Consolas', 8), bg=COLORS['bg_panel'], 
                fg=COLORS['text_secondary']).pack(pady=(0, 3))
        
        self.convert_btn = tk.Button(
            convert_frame, 
            text="▶ CONVERT ALL FILES", 
            command=self.convert_all, 
            font=('Consolas', 10, 'bold'),
            bg='#4CAF50',
            fg='white',
            activebackground='#66BB6A',
            activeforeground='white',
            relief='raised',
            bd=2,
            cursor='hand2',
            width=22,
            height=1
        )
        self.convert_btn.pack()
        self.convert_btn.config(state='disabled')
    
    def create_naming_panel(self, parent):
        """Naming rules panel"""
        frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                        highlightbackground=COLORS['border'])
        frame.pack(fill='x', pady=(10, 0))
        
        header = tk.Frame(frame, bg=COLORS['bg_secondary'], height=25)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="OUTPUT NAMING", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=3)
        
        # Template
        template_frame = tk.Frame(frame, bg=COLORS['bg_panel'])
        template_frame.pack(fill='x', padx=10, pady=8)
        
        tk.Label(template_frame, text="Template:", font=('Consolas', 9),
                bg=COLORS['bg_panel'], fg=COLORS['text_secondary'], width=10, anchor='w').pack(side='left')
        
        tk.Entry(template_frame, textvariable=self.naming_template, font=('Consolas', 9),
                bg=COLORS['bg_secondary'], fg=COLORS['filename'], insertbackground=COLORS['text_primary'],
                relief='flat').pack(side='left', fill='x', expand=True, padx=5)
        
        self.create_button(template_frame, "Variables", self.show_template_vars, 'info', width=10).pack(side='left')
        
        # Note about preview
        note = tk.Label(frame, text="→ Output name shown in METADATA panel above",
                       font=('Consolas', 8), bg=COLORS['bg_panel'], 
                       fg=COLORS['text_secondary'], anchor='w')
        note.pack(fill='x', padx=10, pady=(0, 8))
        
        # Bind template changes to update preview
        self.naming_template.trace('w', lambda *args: self.update_metadata_if_selected())
    
    def update_metadata_if_selected(self):
        """Update metadata display and output preview if file is selected"""
        selection = self.file_tree.selection()
        if selection and len(selection) == 1:
            filepath = selection[0]
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                self.update_metadata_display(metadata)
                
                # Also update settings panel preview
                settings = self.scanner.get_file_settings(filepath)
                output_name = generate_output_name(
                    metadata,
                    self.naming_template.get(),
                    settings.get('target_colorspace', 'Raw'),
                    settings.get('output_format', '.exr'),
                    index=1
                )
                self.output_preview_label.config(text=output_name)
    
    def create_status_bar(self, parent):
        """Status bar at bottom with console log"""
        status_frame = tk.Frame(parent, bg=COLORS['bg_secondary'], height=30)
        status_frame.pack(fill='x', pady=(10, 0))
        status_frame.pack_propagate(False)
        
        self.status_label = tk.Label(status_frame, text="Ready", font=('Consolas', 9),
                                     bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'], anchor='w')
        self.status_label.pack(side='left', padx=10, fill='x', expand=True)
        
        self.progress_label = tk.Label(status_frame, text="Files: 0 | Scanned: 0", font=('Consolas', 9),
                                       bg=COLORS['bg_secondary'], fg=COLORS['info'], anchor='e')
        self.progress_label.pack(side='right', padx=10)
        
        # Console log - MORE COMPACT
        log_frame = tk.Frame(parent, bg=COLORS['bg_panel'], highlightthickness=1,
                            highlightbackground=COLORS['border'])
        log_frame.pack(fill='both', expand=False, pady=(5, 0))
        
        log_header = tk.Frame(log_frame, bg=COLORS['bg_secondary'], height=22)
        log_header.pack(fill='x')
        log_header.pack_propagate(False)
        
        tk.Label(log_header, text="CONSOLE LOG", font=('Consolas', 8, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=2)
        
        clear_btn = tk.Button(log_header, text="Clear", font=('Consolas', 7),
                             bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'],
                             command=self.clear_log, relief='flat', cursor='hand2')
        clear_btn.pack(side='right', padx=5)
        
        log_container = tk.Frame(log_frame, bg=COLORS['bg_panel'])
        log_container.pack(fill='both', expand=True, padx=5, pady=5)
        
        scrollbar = tk.Scrollbar(log_container, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        self.log_text = tk.Text(log_container, height=2, font=('Consolas', 8),  # Minimal!
                               bg=COLORS['bg_panel'], fg=COLORS['text_primary'],
                               yscrollcommand=scrollbar.set, wrap='word',
                               insertbackground=COLORS['text_primary'])
        self.log_text.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        self.log_text.tag_config('info', foreground=COLORS['info'])
        self.log_text.tag_config('success', foreground=COLORS['success'])
        self.log_text.tag_config('warning', foreground=COLORS['warning'])
        self.log_text.tag_config('error', foreground=COLORS['error'])
    
    def create_button(self, parent, text, command, color_key, width=15, height=1):
        """Create custom styled button with DISTINCT COLORS"""
        # Map color keys to actual visible colors
        color_map = {
            'success': '#4CAF50',    # Bright green
            'error': '#F44336',      # Bright red
            'warning': '#FF9800',    # Bright orange
            'info': '#2196F3',       # Bright blue
            'button': '#9C27B0',     # Purple
            'button_hover': '#7B1FA2'
        }
        
        bg_color = color_map.get(color_key, COLORS.get(color_key, '#666666'))
        
        btn = tk.Button(parent, text=text, command=command, font=('Consolas', 9, 'bold'),
                       bg=bg_color, fg='white',
                       activebackground=color_map.get('button_hover', '#555555'), 
                       activeforeground='white',
                       relief='raised', bd=2, cursor='hand2', width=width, height=height)
        return btn
    
    def create_guide_panel(self, parent):
        """Create the guide panel content"""
        header = tk.Frame(parent, bg=COLORS['bg_secondary'], height=30)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="FILMIC ART GUIDE", font=('Consolas', 9, 'bold'),
                bg=COLORS['bg_secondary'], fg=COLORS['text_primary']).pack(side='left', padx=10, pady=5)
        
        close_btn = tk.Button(header, text="✕", font=('Consolas', 10, 'bold'),
                             bg=COLORS['bg_secondary'], fg=COLORS['text_secondary'],
                             command=self.toggle_guide, relief='flat', cursor='hand2',
                             width=3)
        close_btn.pack(side='right', padx=5)
        
        canvas_frame = tk.Frame(parent, bg=COLORS['bg_panel'])
        canvas_frame.pack(fill='both', expand=True)
        
        scrollbar = tk.Scrollbar(canvas_frame, bg=COLORS['bg_secondary'])
        scrollbar.pack(side='right', fill='y')
        
        canvas = tk.Canvas(canvas_frame, bg=COLORS['bg_panel'], 
                          yscrollcommand=scrollbar.set, highlightthickness=0)
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=canvas.yview)
        
        content = tk.Frame(canvas, bg=COLORS['bg_panel'])
        canvas_window = canvas.create_window((0, 0), window=content, anchor='nw')
        
        guide_text = """╔════════════════════════════════════╗
 ⚠️ COLOR vs DATA vs HDRI
╚════════════════════════════════════╝

COLOR MAPS (BaseColor, Albedo):
  • Represent how image should LOOK
  • CAN be transformed between spaces
    (ACEScg, sRGB, linear) safely
  • Target: sRGB (applies color matrix)
  • Example: Wood_BaseColor.png → sRGB

DATA MAPS (Normal, Rough, Height, AO):
  • Represent NUMERIC VALUES
    - Normals = XYZ vectors
    - Roughness = surface value
    - Masks = numeric IDs
  • Each channel = TECHNICAL meaning
  • Colorspace transforms CORRUPT data!
  • Target: Raw (NO color conversion!)
  • Example: Wood_Normal.png → Raw

HDRI / LIGHTING:
  • Environment maps, lighting sources
  • Source metadata is INFORMATIONAL
    (Linear, Rec709, ACEScg shown)
  • NO color conversion applied
  • Pass-through as Raw
  • Example: Studio_HDRI.exr → Raw
  
  "Raw" = Format conversion ONLY
         NO --colorconvert
         Data stays 1:1 identical

⚠️ NEVER color-transform data or HDRI!

This tool AUTO-DETECTS from filename:
✓ BaseColor/Albedo → sRGB (color)
✓ Normal/Rough/AO → Raw (no conversion)
✓ HDRI/Light/Env → Raw (pass-through)

Check "Type" column in file list!
  Color = Purple | Data = Cyan | HDRI = Gold

─────────────────────────────────────
BLENDER DISPLAY NOTE

Data textures may look different in Blender.
This does NOT affect the data.
Non-Color ensures correct values at render.
─────────────────────────────────────

╔════════════════════════════════════╗
 FILMIC ART TEXTURE GUIDE
 (Scene-Linear Pipeline)
╚════════════════════════════════════╝

 Scene-linear workflow:
   • All rendering in linear space
   • sRGB textures converted to linear
   • Final grading/LUT in compositing

╔════════════════════════════════════╗
┌─ WORKFLOW ────────────────────────┐

 1. Convert in FilmicImageConverter
    • Color: Convert to sRGB encoding
    • Data:  Target "Raw" (format only)
    • HDRI:  Target "Raw" (pass-through)

 2. In Blender Image Texture node
    • Color: Set to "sRGB"
    • Data:  Set to "Non-Color"
    • HDRI:  Set to "Linear" or "Non-Color"

 3. Blender converts sRGB→Linear at render
 
 4. Final LUT applied in compositing

└───────────────────────────────────┘

┌─ TEXTURE TYPES ───────────────────┐

 COLOR TEXTURES (→ sRGB encoding):
   • BaseColor / Albedo
   • Emissive
   Common: .png, .jpg

 DATA TEXTURES (→ Raw, no conversion):
   • Normal maps
   • Roughness / Metalness
   • Height / Displacement
   • Masks / Opacity / Alpha
   • Ambient Occlusion
   Common: .png, .jpg, .tif

 HDRI / IBL (→ Raw, pass-through):
   • Environment maps
   • Lighting sources
   • IBL / Skybox
   Common: .exr 32-bit
   Note: Source colorspace metadata
         is informational only

└───────────────────────────────────┘

┌─ AUTO-DETECTION ──────────────────┐

 This tool auto-detects texture type:
 
 • BaseColor/Albedo → sRGB target
 • Normal/Rough/AO  → Raw target
 • HDRI/Environment → Raw target
 
 You can override per-file in settings!

└───────────────────────────────────┘

⚠ IMPORTANT:
  • Never use .tx cache as source
  • Always convert from originals
  • Include colorspace in filename
  • "Raw" = no color conversion
  • "sRGB" = color encoding applied

╚════════════════════════════════════╝
"""
        
        tk.Label(content, text=guide_text, font=('Consolas', 8),
                bg=COLORS['bg_panel'], fg=COLORS['text_primary'],
                justify='left', anchor='nw').pack(padx=15, pady=15)
        
        content.update_idletasks()
        canvas.config(scrollregion=canvas.bbox('all'))
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind('<Configure>', on_canvas_configure)
    
    def toggle_guide(self):
        """Toggle guide panel visibility"""
        if self.guide_visible.get():
            self.guide_panel.pack_forget()
            self.guide_btn.config(text="◀ Guide")
            self.guide_visible.set(False)
        else:
            self.guide_panel.pack(side='right', fill='both', padx=(10, 0))
            self.guide_panel.pack_propagate(False)
            self.guide_btn.config(text="Guide ▶")
            self.guide_visible.set(True)
    
    def create_dropdown(self, parent, variable, values):
        """Create dropdown menu"""
        dropdown = ttk.Combobox(parent, textvariable=variable, values=values, 
                               font=('Consolas', 9), state='readonly', width=20)
        return dropdown
    
    # === EVENT HANDLERS ===
    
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
                                     values=('☐', 'Unknown', 'Raw', 'Auto-detect', 'Scanning...', '—', '—'), 
                                     tags=('unscanned',))
            self.update_progress()
            self.log(f"Added {len(added)} files, starting scan...", 'success')
            
            if added:
                self.auto_scan_files(added)
    
    def add_folder(self):
        """Add folder dialog"""
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            added = self.scanner.add_folder(folder)
            for filepath in added:
                self.file_tree.insert('', 'end', filepath, text=os.path.basename(filepath),
                                     values=('☐', 'Unknown', 'Raw', 'Auto-detect', 'Scanning...', '—', '—'), 
                                     tags=('unscanned',))
            self.update_progress()
            self.update_status(f"Added {len(added)} files from folder")
            
            if added:
                self.auto_scan_files(added)
    
    def auto_scan_files(self, files_to_scan):
        """Auto-scan newly added files in background"""
        import threading
        def scan_worker():
            for filepath in files_to_scan:
                self.scanner.scan_file(filepath)
        threading.Thread(target=scan_worker, daemon=True).start()
    
    def on_tree_click(self, event):
        """Handle clicks on tree - toggle checkbox if clicked on check column"""
        region = self.file_tree.identify_region(event.x, event.y)
        if region != 'cell':
            return
        
        column = self.file_tree.identify_column(event.x)
        item = self.file_tree.identify_row(event.y)
        
        # If clicked on checkbox column (#1)
        if column == '#1' and item:
            self.toggle_check(item)
            return 'break'  # Prevent selection
    
    def toggle_check(self, filepath):
        """Toggle checkbox for a file"""
        if filepath in self.checked_files:
            self.checked_files.remove(filepath)
            check = '☐'
        else:
            self.checked_files.add(filepath)
            check = '☑'
        
        # Update tree item
        current_values = self.file_tree.item(filepath, 'values')
        if current_values:
            new_values = (check,) + current_values[1:]
            self.file_tree.item(filepath, values=new_values)
        
        self.update_checked_count()
    
    def toggle_all_checks(self):
        """Toggle all checkboxes (header click)"""
        all_items = self.file_tree.get_children()
        if not all_items:
            return
        
        # If all are checked, uncheck all. Otherwise check all.
        if len(self.checked_files) == len(all_items):
            # Uncheck all
            self.checked_files.clear()
            for item in all_items:
                current_values = self.file_tree.item(item, 'values')
                if current_values:
                    new_values = ('☐',) + current_values[1:]
                    self.file_tree.item(item, values=new_values)
        else:
            # Check all
            self.checked_files = set(all_items)
            for item in all_items:
                current_values = self.file_tree.item(item, 'values')
                if current_values:
                    new_values = ('☑',) + current_values[1:]
                    self.file_tree.item(item, values=new_values)
        
        self.update_checked_count()
    
    def update_checked_count(self):
        """Update the checked count label"""
        count = len(self.checked_files)
        if count == 0:
            self.checked_count_label.config(text="0 files checked", fg=COLORS['text_secondary'])
        elif count == 1:
            self.checked_count_label.config(text="1 file checked", fg=COLORS['warning'])
        else:
            self.checked_count_label.config(text=f"{count} files checked", fg=COLORS['warning'])
    
    def select_all(self):
        """Check all files"""
        self.toggle_all_checks()
    
    def remove_selected(self):
        """Remove checked files from list"""
        if not self.checked_files:
            messagebox.showinfo("No Files Checked", "Please check files to remove using the checkbox column")
            return
        
        count = len(self.checked_files)
        if messagebox.askyesno("Remove Files", f"Remove {count} checked file(s)?"):
            # Create copy since we're modifying during iteration
            files_to_remove = list(self.checked_files)
            
            for filepath in files_to_remove:
                self.scanner.remove_file(filepath)
                self.file_tree.delete(filepath)
                self.checked_files.discard(filepath)
            
            self.update_progress()
            self.update_checked_count()
            self.update_status(f"Removed {count} files")
            self.log(f"Removed {count} files", 'info')
            
            # Disable convert button if no files left
            if self.scanner.get_file_count() == 0:
                self.convert_btn.config(state='disabled')
    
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
        
        import threading
        threading.Thread(target=self._convert_thread, daemon=True).start()
    
    def _convert_thread(self):
        """Background conversion thread"""
        results = self.converter.convert_batch(
            self.scanner.files,
            self.scanner.get_all_metadata(),
            self.scanner,
            self.output_directory.get(),
            self.naming_template.get(),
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
        if not selection:
            self.selected_files_label.config(text="No files selected", fg=COLORS['warning'])
            self.source_display_label.config(text="(No file selected)")
            self.output_preview_label.config(text="(Select file to see preview)")
            self.edit_source_btn2.config(state='disabled')
            return
        
        if len(selection) == 1:
            # Single file selected
            filepath = selection[0]
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                self.update_metadata_display(metadata)
                
                # Update output preview in settings panel
                settings = self.scanner.get_file_settings(filepath)
                target_cs = settings.get('target_colorspace', 'Raw')
                output_format = settings.get('output_format', '.exr')
                
                output_name = generate_output_name(
                    metadata,
                    self.naming_template.get(),
                    target_cs,
                    output_format,
                    index=1
                )
                self.output_preview_label.config(text=output_name)
                
                # Update texture type dropdown
                self._setting_update_in_progress = True
                self.current_texture_type.set(metadata.get('texture_type', 'Unknown'))
                self._setting_update_in_progress = False
            
            # Load file's settings into UI
            self._load_file_settings(filepath)
            
            # Update source colorspace display
            source_cs = self.scanner.get_source_colorspace(filepath)
            is_overridden = filepath in self.scanner.colorspace_overrides
            if is_overridden:
                self.source_display_label.config(
                    text=f"{source_cs} ⚠ (Manual Override)", 
                    fg=COLORS['warning']
                )
            else:
                self.source_display_label.config(
                    text=f"{source_cs} (Auto-detected)", 
                    fg=COLORS['success']
                )
            
            self.selected_files_label.config(
                text=f"1 file selected: {os.path.basename(filepath)}", 
                fg=COLORS['success']
            )
            self.edit_source_btn2.config(state='normal')
        else:
            # Multiple files selected
            self.selected_files_label.config(
                text=f"{len(selection)} files selected (Bulk Edit Mode)", 
                fg=COLORS['info']
            )
            self.source_display_label.config(text=f"({len(selection)} files - varies)")
            self.output_preview_label.config(text=f"({len(selection)} different output names)")
            self.edit_source_btn2.config(state='normal')
            
            # Clear metadata display
            for key, label in self.metadata_labels.items():
                if key == 'output_preview':
                    label.config(text="(Multiple files)")
                else:
                    label.config(text="(Multiple files)")
            
            # Show settings of first file as reference
            self._load_file_settings(selection[0])
            
            # Show first file's type
            metadata = self.scanner.get_metadata(selection[0])
            if metadata:
                self._setting_update_in_progress = True
                self.current_texture_type.set(metadata.get('texture_type', 'Unknown'))
                self._setting_update_in_progress = False
        
        # Update output preview
        self.update_output_preview()
    
    def _load_file_settings(self, filepath):
        """Load a file's settings into the settings panel"""
        self._setting_update_in_progress = True
        
        settings = self.scanner.get_file_settings(filepath)
        self.current_target_colorspace.set(settings.get('target_colorspace', 'linear'))
        self.current_bitdepth.set(settings.get('bitdepth', 'half'))
        self.current_resolution_scale.set(settings.get('resolution_scale', '100% (Original)'))
        self.current_output_format.set(settings.get('output_format', '.exr'))
        
        self._setting_update_in_progress = False
    
    def _on_setting_changed(self, *args):
        """Called when any setting variable changes"""
        if self._setting_update_in_progress:
            return
        
        # Update settings for all selected files
        selection = self.file_tree.selection()
        if not selection:
            return
        
        new_settings = {
            'target_colorspace': self.current_target_colorspace.get(),
            'bitdepth': self.current_bitdepth.get(),
            'resolution_scale': self.current_resolution_scale.get(),
            'output_format': self.current_output_format.get()
        }
        
        for filepath in selection:
            self.scanner.set_file_settings(filepath, new_settings)
            self._update_tree_item_settings(filepath)
        
        # Update output preview in settings panel
        if len(selection) == 1:
            filepath = selection[0]
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                output_name = generate_output_name(
                    metadata,
                    self.naming_template.get(),
                    new_settings['target_colorspace'],
                    new_settings['output_format'],
                    index=1
                )
                self.output_preview_label.config(text=output_name)
        
        # Update metadata display output preview too
        self.update_output_preview()
    
    def _on_type_changed(self, *args):
        """Called when texture type is manually changed"""
        if self._setting_update_in_progress:
            return
        
        selection = self.file_tree.selection()
        if not selection:
            return
        
        new_type = self.current_texture_type.get()
        
        # Update recommended target based on type
        if new_type == 'Color':
            recommended_target = 'sRGB'
        elif new_type in ['Data', 'HDRI']:
            recommended_target = 'Raw'
        else:
            recommended_target = 'Raw'
        
        # Update target colorspace
        self._setting_update_in_progress = True
        self.current_target_colorspace.set(recommended_target)
        self._setting_update_in_progress = False
        
        # Update metadata and settings for selected files
        for filepath in selection:
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                metadata['texture_type'] = new_type
                metadata['recommended_target'] = recommended_target
            
            settings = self.scanner.get_file_settings(filepath)
            settings['target_colorspace'] = recommended_target
            self.scanner.set_file_settings(filepath, settings)
            self._update_tree_item_settings(filepath)
        
        # Update output preview
        if len(selection) == 1:
            filepath = selection[0]
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                output_name = generate_output_name(
                    metadata,
                    self.naming_template.get(),
                    recommended_target,
                    settings.get('output_format', '.exr'),
                    index=1
                )
                self.output_preview_label.config(text=output_name)
        
        self.log(f"Changed type to '{new_type}' for {len(selection)} file(s)", 'info')
        self.update_output_preview()
    
    def update_output_preview(self):
        """Update the output preview in metadata panel"""
        self.update_metadata_if_selected()
    
    def _on_resolution_scale_selected(self, event):
        """Handle resolution scale selection"""
        scale = self.current_resolution_scale.get()
        if scale == 'Custom...':
            # Open dialog for custom resolution
            custom = simpledialog.askstring("Custom Resolution", 
                                           "Enter resolution:\n(e.g., '1920x1080' or '75%')")
            if custom:
                self.current_resolution_scale.set(custom)
            else:
                self.current_resolution_scale.set('100% (Original)')
    
    def bulk_apply_settings(self):
        """Apply current settings to all checked files"""
        if not self.checked_files:
            messagebox.showinfo("No Files Checked", "Please check files first using the checkbox column")
            return
        
        new_settings = {
            'target_colorspace': self.current_target_colorspace.get(),
            'bitdepth': self.current_bitdepth.get(),
            'resolution_scale': self.current_resolution_scale.get(),
            'output_format': self.current_output_format.get()
        }
        
        for filepath in self.checked_files:
            self.scanner.set_file_settings(filepath, new_settings)
            self._update_tree_item_settings(filepath)
        
        self.log(f"Applied settings to {len(self.checked_files)} checked files", 'success')
    
    def bulk_reset_settings(self):
        """Reset settings to auto-detected values for checked files"""
        if not self.checked_files:
            messagebox.showinfo("No Files Checked", "Please check files first using the checkbox column")
            return
        
        for filepath in self.checked_files:
            metadata = self.scanner.get_metadata(filepath)
            if metadata:
                recommended = metadata.get('recommended_target', 'Raw')
                self.scanner.set_file_settings(filepath, {
                    'target_colorspace': recommended,
                    'bitdepth': 'half',
                    'resolution_scale': '100% (Original)',
                    'output_format': '.exr'
                })
                self._update_tree_item_settings(filepath)
        
        # Reload UI if only one file checked and it's selected
        selection = self.file_tree.selection()
        if len(self.checked_files) == 1 and len(selection) == 1 and list(self.checked_files)[0] == selection[0]:
            self._load_file_settings(selection[0])
        
        self.log(f"Reset {len(self.checked_files)} checked files to auto-detected settings", 'info')
    
    def on_double_click(self, event):
        """Handle double-click on tree item"""
        region = self.file_tree.identify_region(event.x, event.y)
        if region != 'cell':
            return
        
        column = self.file_tree.identify_column(event.x)
        item = self.file_tree.identify_row(event.y)
        
        # If clicked on source column (column #3)
        if column == '#3' and item:
            self.file_tree.selection_set(item)
            self.change_source_colorspace(item)
    
    def change_source_colorspace(self, filepath):
        """Allow user to manually set source colorspace for a file"""
        if not filepath:
            return
        
        current = self.scanner.get_source_colorspace(filepath)
        metadata = self.scanner.get_metadata(filepath)
        detected = metadata.get('colorspace', 'Unknown') if metadata else 'Unknown'
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Set Source Colorspace")
        dialog.geometry("450x250")
        dialog.configure(bg=COLORS['bg_primary'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        dialog.geometry(f"+{self.root.winfo_x() + 500}+{self.root.winfo_y() + 300}")
        
        tk.Label(dialog, text=f"File: {os.path.basename(filepath)}", 
                font=('Consolas', 9, 'bold'), bg=COLORS['bg_primary'], 
                fg=COLORS['filename']).pack(pady=10)
        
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
        
        selected = tk.StringVar(value=current)
        dropdown = ttk.Combobox(dialog, textvariable=selected, 
                               values=COLORSPACES[1:],
                               font=('Consolas', 9), state='readonly', width=30)
        dropdown.pack(pady=10)
        
        btn_frame = tk.Frame(dialog, bg=COLORS['bg_primary'])
        btn_frame.pack(pady=20)
        
        def apply():
            new_colorspace = selected.get()
            self.scanner.set_source_colorspace(filepath, new_colorspace)
            self._update_tree_source_colorspace(filepath, new_colorspace)
            self.log(f"Changed {os.path.basename(filepath)} source to: {new_colorspace}", 'success')
            dialog.destroy()
        
        def reset():
            self.scanner.clear_override(filepath)
            self._update_tree_source_colorspace(filepath, detected)
            self.log(f"Reset {os.path.basename(filepath)} to auto-detect: {detected}", 'info')
            dialog.destroy()
        
        def cancel():
            dialog.destroy()
        
        self.create_button(btn_frame, "Apply", apply, 'success', width=10).pack(side='left', padx=5)
        self.create_button(btn_frame, "Reset to Auto", reset, 'warning', width=12).pack(side='left', padx=5)
        self.create_button(btn_frame, "Cancel", cancel, 'error', width=10).pack(side='left', padx=5)
    
    def edit_type(self):
        """Edit texture type for selected file"""
        selection = self.file_tree.selection()
        if not selection:
            messagebox.showinfo("No Selection", "Please select a file first")
            return
        
        filepath = selection[0]
        metadata = self.scanner.get_metadata(filepath)
        if not metadata:
            return
        
        current_type = metadata.get('texture_type', 'Unknown')
        
        # Create simple dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Set Texture Type")
        dialog.geometry("350x200")
        dialog.configure(bg=COLORS['bg_primary'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text=f"File: {os.path.basename(filepath)}", 
                font=('Consolas', 9, 'bold'), bg=COLORS['bg_primary'], 
                fg=COLORS['filename']).pack(pady=10)
        
        tk.Label(dialog, text="Select Texture Type:", 
                font=('Consolas', 9), bg=COLORS['bg_primary'], 
                fg=COLORS['text_primary']).pack(pady=5)
        
        selected = tk.StringVar(value=current_type)
        dropdown = ttk.Combobox(dialog, textvariable=selected, 
                               values=['Color', 'Data', 'HDRI', 'Unknown'],
                               font=('Consolas', 9), state='readonly', width=20)
        dropdown.pack(pady=10)
        
        def apply():
            new_type = selected.get()
            
            # Update recommended target
            if new_type == 'Color':
                recommended = 'sRGB'
            else:
                recommended = 'Raw'
            
            metadata['texture_type'] = new_type
            metadata['recommended_target'] = recommended
            
            # Update settings
            settings = self.scanner.get_file_settings(filepath)
            settings['target_colorspace'] = recommended
            self.scanner.set_file_settings(filepath, settings)
            
            self._update_tree_item_settings(filepath)
            self.update_metadata_display(metadata)
            
            # Reload settings in UI
            self._load_file_settings(filepath)
            
            # Update output preview in settings panel
            output_name = generate_output_name(
                metadata,
                self.naming_template.get(),
                recommended,
                settings.get('output_format', '.exr'),
                index=1
            )
            self.output_preview_label.config(text=output_name)
            
            self.log(f"Changed {os.path.basename(filepath)} type to: {new_type} → {recommended}", 'success')
            dialog.destroy()
        
        btn_frame = tk.Frame(dialog, bg=COLORS['bg_primary'])
        btn_frame.pack(pady=15)
        
        self.create_button(btn_frame, "Apply", apply, 'success', width=10).pack(side='left', padx=5)
        self.create_button(btn_frame, "Cancel", dialog.destroy, 'error', width=10).pack(side='left', padx=5)
    
    def edit_source(self):
        """Edit source colorspace for selected file"""
        selection = self.file_tree.selection()
        if not selection:
            messagebox.showinfo("No Selection", "Please select a file first")
            return
        
        filepath = selection[0]
        self.change_source_colorspace(filepath)
    
    def show_template_vars(self):
        """Show template variables help"""
        msg = "Available template variables:\n\n"
        for var, desc in TEMPLATE_VARS.items():
            msg += f"{var:20s} - {desc}\n"
        messagebox.showinfo("Template Variables", msg)
    
    def show_color_vs_data_info(self):
        """Show critical Color vs Data explanation"""
        dialog = tk.Toplevel(self.root)
        dialog.title("⚠️ CRITICAL: Color vs Data")
        dialog.geometry("700x400")
        dialog.configure(bg=COLORS['bg_primary'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        dialog.geometry(f"+{self.root.winfo_x() + 300}+{self.root.winfo_y() + 200}")
        
        # Header
        header = tk.Frame(dialog, bg='#FF9800', height=60)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="⚠️ UNDERSTAND THIS BEFORE CONVERTING!", 
                font=('Consolas', 12, 'bold'),
                bg='#FF9800', fg='#000000').pack(pady=15)
        
        # Content
        content = tk.Frame(dialog, bg=COLORS['bg_panel'])
        content.pack(fill='both', expand=True, padx=20, pady=20)
        
        explanation = """COLOR vs DATA vs HDRI

COLOR MAPS (BaseColor, Albedo, Emissive):
• Represent how an image should LOOK
• Can be transformed between color spaces
  (ACEScg, sRGB, linear) safely
• Intent: Visual appearance
• Example: Wood_BaseColor.png → sRGB encoding
• Target: sRGB (applies color matrix)

DATA MAPS (Normal, Roughness, Height, Masks):
• Represent NUMERIC VALUES
  - Normals = XYZ vectors
  - Roughness = Surface property value
  - Masks = Binary or numeric IDs
• Each channel has TECHNICAL meaning
• Applying colorspace transforms CORRUPTS the data!
• Must stay untouched - NO color matrix applied
• Example: Wood_Normal.png → Raw (format only)
• Target: Raw (NO color conversion)

HDRI / LIGHTING:
• Environment maps, lighting sources
• Source colorspace metadata is INFORMATIONAL
  (Linear, Rec709, ACEScg, etc.)
• NO color conversion applied
• Pass-through as Raw
• Example: Studio_HDRI_Linear.exr → Raw
• Target: Raw (format conversion only)

⚠️ NEVER apply color transforms to data or HDRI!

"Raw" = Format conversion ONLY (e.g., .tx → .exr)
       NO --colorconvert command
       Data stays 1:1 identical

This tool AUTO-DETECTS based on filename:
✓ BaseColor/Albedo → Color → sRGB target
✓ Normal/Rough/AO → Data → Raw target
✓ HDRI/Environment → HDRI → Raw target

─────────────────────────────────────────────
BLENDER DISPLAY NOTE

Data textures may look different in Blender.
This does NOT affect the data.
Non-Color ensures correct values at render.
─────────────────────────────────────────────

Double-check the "Type" column in file list!"""
        
        text_widget = tk.Text(content, font=('Consolas', 9),
                             bg=COLORS['bg_secondary'], fg=COLORS['text_primary'],
                             wrap='word', relief='flat', padx=15, pady=15)
        text_widget.insert('1.0', explanation)
        text_widget.config(state='disabled')
        text_widget.pack(fill='both', expand=True)
        
        # Close button
        btn_frame = tk.Frame(dialog, bg=COLORS['bg_primary'])
        btn_frame.pack(pady=10)
        
        self.create_button(btn_frame, "Got it!", dialog.destroy, 'success', width=15).pack()
    
    # === UPDATE FUNCTIONS ===
    
    def update_metadata_display(self, metadata):
        """Update metadata panel"""
        self.metadata_labels['filename'].config(text=metadata.get('filename', '—'))
        
        texture_type = metadata.get('texture_type', 'Unknown')
        self.metadata_labels['texture_type'].config(text=texture_type)
        
        # Show output preview
        filepath = metadata.get('filepath')
        if filepath:
            settings = self.scanner.get_file_settings(filepath)
            target_cs = settings.get('target_colorspace', 'Raw')
            output_format = settings.get('output_format', '.exr')
            
            output_name = generate_output_name(
                metadata,
                self.naming_template.get(),
                target_cs,
                output_format,
                index=1
            )
            self.metadata_labels['output_preview'].config(text=output_name)
        else:
            self.metadata_labels['output_preview'].config(text="—")
        
        self.metadata_labels['resolution'].config(text=metadata.get('resolution', '—'))
        
        # Combined width x height
        width = metadata.get('width', '—')
        height = metadata.get('height', '—')
        self.metadata_labels['width_height'].config(text=f"{width} × {height}")
        
        # Special handling for HDRI colorspace display
        colorspace_val = metadata.get('colorspace', '—')
        if texture_type == 'HDRI':
            self.metadata_labels['colorspace'].config(
                text=f"{colorspace_val} (info only)"
            )
        else:
            self.metadata_labels['colorspace'].config(text=colorspace_val)
        
        self.metadata_labels['format'].config(text=metadata.get('format', '—'))
        self.metadata_labels['channels'].config(text=metadata.get('channels', '—'))
        self.metadata_labels['compression'].config(text=metadata.get('compression', '—'))
        self.metadata_labels['size_mb'].config(text=f"{metadata.get('size_mb', 0):.2f} MB")
    
    def _update_tree_item_settings(self, filepath):
        """Update tree item to show current settings"""
        if not self.file_tree.exists(filepath):
            return
        
        metadata = self.scanner.get_metadata(filepath)
        if not metadata:
            return
        
        settings = self.scanner.get_file_settings(filepath)
        source_cs = self.scanner.get_source_colorspace(filepath)
        
        is_overridden = filepath in self.scanner.colorspace_overrides
        source_display = f"{source_cs} ⚠" if is_overridden else source_cs
        
        # Determine tag based on texture type
        texture_type = metadata.get('texture_type', 'Unknown')
        if texture_type == 'Color':
            tag = 'color'
        elif texture_type == 'Data':
            tag = 'data'
        elif texture_type == 'HDRI':
            tag = 'hdri'
        else:
            tag = 'scanned'
        
        # Preserve checkbox state
        current_values = self.file_tree.item(filepath, 'values')
        check = current_values[0] if current_values else '☐'
        
        self.file_tree.item(filepath, values=(
            check,  # Preserve checkbox
            texture_type,
            settings.get('target_colorspace', 'Raw'),
            source_display,
            'Ready',
            metadata.get('resolution', '—'),
            settings.get('resolution_scale', '100%')
        ), tags=(tag,))
    
    def _update_tree_source_colorspace(self, filepath, source_colorspace):
        """Update the source colorspace column in tree"""
        if not self.file_tree.exists(filepath):
            return
        
        current_values = self.file_tree.item(filepath, 'values')
        if current_values:
            is_overridden = filepath in self.scanner.colorspace_overrides
            source_display = f"{source_colorspace} ⚠" if is_overridden else source_colorspace
            
            # Update source column (now index 3 because of checkbox at 0)
            new_values = (current_values[0], current_values[1], current_values[2], source_display) + current_values[4:]
            
            metadata = self.scanner.get_metadata(filepath)
            texture_type = metadata.get('texture_type', 'Unknown') if metadata else 'Unknown'
            
            if texture_type == 'Color':
                tag = 'color'
            elif texture_type == 'Data':
                tag = 'data'
            elif texture_type == 'HDRI':
                tag = 'hdri'
            else:
                tag = 'scanned'
            
            self.file_tree.item(filepath, values=new_values, tags=(tag,))
    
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
        
        print(f"[{level.upper()}] {message}")
    
    def clear_log(self):
        """Clear console log"""
        self.log_text.delete('1.0', 'end')
    
    # === CALLBACKS ===
    
    def scanner_callback(self, event, *args):
        """Handle scanner events"""
        if event == 'scanning':
            filename = args[0]
            self.root.after(0, lambda: self.log(f"Scanning: {filename}", 'info'))
            self.root.after(0, lambda: self.update_status(f"Scanning: {filename}"))
        
        elif event == 'scanned':
            filepath, metadata = args
            texture_type = metadata.get('texture_type', 'Unknown')
            recommended = metadata.get('recommended_target', 'linear')
            self.root.after(0, lambda: self.log(
                f"Scanned: {os.path.basename(filepath)} - {texture_type} → {recommended}", 'success'))
            self.root.after(0, lambda: self._update_tree_item_settings(filepath))
            self.root.after(0, self.update_progress)
            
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
