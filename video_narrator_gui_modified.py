#!/usr/bin/env python3
"""
Enhanced Video TTS Narrator with GUI
Features: Multiple TTS engines, caption customization, preview, and GUI interface
Can also process videos without narration for compression/re-encoding
"""

import sys
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
from pathlib import Path

try:
    # MoviePy 2.x imports
    from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip
    from gtts import gTTS
except ImportError:
    print("Installing required packages...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--break-system-packages", 
                          "moviepy", "gtts", "pydub"])
    from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip
    from gtts import gTTS


class VideoNarratorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Video TTS Narrator & Processor")
        self.root.geometry("800x650")
        
        # Variables
        self.video_path = tk.StringVar()
        self.script_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.font_size = tk.IntVar(value=36)
        self.caption_position = tk.StringVar(value="bottom")
        self.text_color = tk.StringVar(value="white")
        self.bg_color = tk.StringVar(value="black")
        self.tts_speed = tk.StringVar(value="normal")
        self.processing = False
        self.add_narration = tk.BooleanVar(value=False)
        
        self.create_widgets()
    
    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # File selection
        ttk.Label(main_frame, text="Input Video (.mp4):").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(main_frame, textvariable=self.video_path, width=50).grid(row=0, column=1, pady=5)
        ttk.Button(main_frame, text="Browse", command=self.browse_video).grid(row=0, column=2, padx=5)
        
        # Add narration checkbox
        ttk.Checkbutton(main_frame, text="Add Narration", variable=self.add_narration,
                       command=self.toggle_narration).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)
        
        # Script file (initially disabled)
        self.script_label = ttk.Label(main_frame, text="Script File (.txt):", state='disabled')
        self.script_label.grid(row=2, column=0, sticky=tk.W, pady=5)
        self.script_entry = ttk.Entry(main_frame, textvariable=self.script_path, width=50, state='disabled')
        self.script_entry.grid(row=2, column=1, pady=5)
        self.script_button = ttk.Button(main_frame, text="Browse", command=self.browse_script, state='disabled')
        self.script_button.grid(row=2, column=2, padx=5)
        
        ttk.Label(main_frame, text="Output Video:").grid(row=3, column=0, sticky=tk.W, pady=5)
        ttk.Entry(main_frame, textvariable=self.output_path, width=50).grid(row=3, column=1, pady=5)
        ttk.Button(main_frame, text="Browse", command=self.browse_output).grid(row=3, column=2, padx=5)
        
        # Info label
        self.info_label = ttk.Label(main_frame, text="Mode: Video Processing Only (Re-encoding/Compression)", 
                                    foreground="blue")
        self.info_label.grid(row=4, column=0, columnspan=3, pady=5)
        
        # Caption settings (initially disabled)
        self.settings_frame = ttk.LabelFrame(main_frame, text="Caption Settings (Disabled)", padding="10")
        self.settings_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        ttk.Label(self.settings_frame, text="Font Size:").grid(row=0, column=0, sticky=tk.W)
        self.font_scale = ttk.Scale(self.settings_frame, from_=20, to=60, variable=self.font_size, 
                                    orient=tk.HORIZONTAL, length=200, state='disabled')
        self.font_scale.grid(row=0, column=1)
        ttk.Label(self.settings_frame, textvariable=self.font_size).grid(row=0, column=2)
        
        ttk.Label(self.settings_frame, text="Position:").grid(row=1, column=0, sticky=tk.W)
        self.position_combo = ttk.Combobox(self.settings_frame, textvariable=self.caption_position, 
                                          values=["top", "center", "bottom"], state="disabled", width=15)
        self.position_combo.grid(row=1, column=1, sticky=tk.W)
        
        ttk.Label(self.settings_frame, text="Text Color:").grid(row=2, column=0, sticky=tk.W)
        self.color_combo = ttk.Combobox(self.settings_frame, textvariable=self.text_color,
                                       values=["white", "yellow", "cyan", "green"], state="disabled", width=15)
        self.color_combo.grid(row=2, column=1, sticky=tk.W)
        
        ttk.Label(self.settings_frame, text="TTS Speed:").grid(row=3, column=0, sticky=tk.W)
        self.speed_combo = ttk.Combobox(self.settings_frame, textvariable=self.tts_speed,
                                       values=["slow", "normal"], state="disabled", width=15)
        self.speed_combo.grid(row=3, column=1, sticky=tk.W)
        
        # Progress
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate', length=400)
        self.progress.grid(row=6, column=0, columnspan=3, pady=20)
        
        # Status
        self.status_text = tk.Text(main_frame, height=10, width=80)
        self.status_text.grid(row=7, column=0, columnspan=3, pady=10)
        scrollbar = ttk.Scrollbar(main_frame, command=self.status_text.yview)
        scrollbar.grid(row=7, column=3, sticky=(tk.N, tk.S))
        self.status_text.config(yscrollcommand=scrollbar.set)
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=8, column=0, columnspan=3, pady=10)
        
        self.process_btn = ttk.Button(button_frame, text="Process Video", command=self.process_video)
        self.process_btn.grid(row=0, column=0, padx=5)
        
        ttk.Button(button_frame, text="Clear Log", command=self.clear_log).grid(row=0, column=1, padx=5)
        ttk.Button(button_frame, text="Exit", command=self.root.quit).grid(row=0, column=2, padx=5)
    
    def toggle_narration(self):
        """Enable/disable narration-related controls"""
        if self.add_narration.get():
            # Enable narration controls
            self.script_label.config(state='normal')
            self.script_entry.config(state='normal')
            self.script_button.config(state='normal')
            self.settings_frame.config(text="Caption Settings")
            self.font_scale.config(state='normal')
            self.position_combo.config(state='readonly')
            self.color_combo.config(state='readonly')
            self.speed_combo.config(state='readonly')
            self.info_label.config(text="Mode: Add Narration and Captions", foreground="green")
        else:
            # Disable narration controls
            self.script_label.config(state='disabled')
            self.script_entry.config(state='disabled')
            self.script_button.config(state='disabled')
            self.settings_frame.config(text="Caption Settings (Disabled)")
            self.font_scale.config(state='disabled')
            self.position_combo.config(state='disabled')
            self.color_combo.config(state='disabled')
            self.speed_combo.config(state='disabled')
            self.info_label.config(text="Mode: Video Processing Only (Re-encoding/Compression)", 
                                  foreground="blue")
    
    def browse_video(self):
        filename = filedialog.askopenfilename(filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")])
        if filename:
            self.video_path.set(filename)
            if not self.output_path.get():
                base = Path(filename).stem
                suffix = "_narrated" if self.add_narration.get() else "_processed"
                output = str(Path(filename).parent / f"{base}{suffix}.mp4")
                self.output_path.set(output)
    
    def browse_script(self):
        filename = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if filename:
            self.script_path.set(filename)
    
    def browse_output(self):
        filename = filedialog.asksaveasfilename(defaultextension=".mp4", 
                                               filetypes=[("MP4 files", "*.mp4")])
        if filename:
            self.output_path.set(filename)
    
    def log(self, message):
        self.status_text.insert(tk.END, message + "\n")
        self.status_text.see(tk.END)
        self.root.update()
    
    def clear_log(self):
        self.status_text.delete(1.0, tk.END)
    
    def process_video(self):
        if self.processing:
            messagebox.showwarning("Processing", "Already processing a video!")
            return
        
        if not self.video_path.get():
            messagebox.showerror("Error", "Please select a video file!")
            return
        
        if self.add_narration.get() and not self.script_path.get():
            messagebox.showerror("Error", "Please select a script file or uncheck 'Add Narration'!")
            return
        
        self.processing = True
        self.process_btn.config(state='disabled')
        self.progress.start()
        
        # Run in thread to prevent GUI freezing
        thread = threading.Thread(target=self.process_thread)
        thread.start()
    
    def process_thread(self):
        try:
            from video_narrator_modified import VideoNarrator
            
            if self.add_narration.get():
                self.log("Starting video processing with narration...")
            else:
                self.log("Starting video processing (re-encoding only)...")
            
            # Pass script path only if narration is enabled
            script_path = self.script_path.get() if self.add_narration.get() else None
            
            narrator = VideoNarrator(
                self.video_path.get(),
                script_path,
                self.output_path.get()
            )
            
            # Customize settings (only relevant if narration is enabled)
            narrator.font_size = self.font_size.get()
            narrator.caption_position = self.caption_position.get()
            narrator.text_color = self.text_color.get()
            narrator.bg_color = self.bg_color.get()
            narrator.tts_slow = (self.tts_speed.get() == "slow")
            
            success = narrator.process_video()
            
            if success:
                self.log("\n✓ Video processing complete!")
                messagebox.showinfo("Success", f"Video saved to:\n{self.output_path.get()}")
            else:
                self.log("\n✗ Video processing failed!")
                messagebox.showerror("Error", "Failed to process video. Check the log for details.")
        
        except Exception as e:
            import traceback
            self.log(f"\n✗ Error: {str(e)}")
            self.log(traceback.format_exc())
            messagebox.showerror("Error", f"An error occurred:\n{str(e)}")
        
        finally:
            self.progress.stop()
            self.processing = False
            self.process_btn.config(state='normal')


def main():
    root = tk.Tk()
    app = VideoNarratorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
