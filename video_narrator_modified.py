#!/usr/bin/env python3
"""
Video TTS Narrator with Captions
Ingests an MP4 video, adds TTS narration from a text file, and displays synchronized captions.
Can also process video without narration for compression/re-encoding.
Compatible with moviepy 2.x
"""

import sys
import os
import re
from pathlib import Path
import subprocess
import tempfile

# Handle moviepy imports for different versions
try:
    # Try MoviePy 2.x first - direct import from moviepy package
    from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip
    print("Using MoviePy 2.x")
except ImportError:
    try:
        # Fallback to MoviePy 1.x - editor submodule
        from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip
        print("Using MoviePy 1.x")
    except ImportError:
        print("MoviePy not found. Installing required packages...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--break-system-packages",
                              "moviepy>=2.0.0", "gtts", "pydub"])
        try:
            from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip
        except ImportError:
            from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, TextClip, CompositeVideoClip

try:
    from gtts import gTTS
except ImportError:
    print("Installing gtts...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--break-system-packages", "gtts"])
    from gtts import gTTS


class VideoNarrator:
    def __init__(self, video_path, text_path=None, output_path=None):
        """
        Initialize the Video Narrator
        
        Args:
            video_path: Path to input MP4 video
            text_path: Path to text file with narration script (optional)
            output_path: Path for output video (optional)
        """
        self.video_path = Path(video_path)
        self.text_path = Path(text_path) if text_path else None
        
        if output_path:
            self.output_path = Path(output_path)
        else:
            suffix = "_narrated" if text_path else "_processed"
            self.output_path = self.video_path.parent / f"{self.video_path.stem}{suffix}.mp4"
        
        self.temp_dir = tempfile.mkdtemp()
        
        # Default settings
        self.font_size = 36
        self.caption_position = "bottom"
        self.text_color = "white"
        self.bg_color = "black"
        self.tts_slow = False
        
    def read_script(self):
        """Read and parse the narration script from text file"""
        if not self.text_path or not self.text_path.exists():
            return []
            
        with open(self.text_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Split into segments if there are timestamps or paragraph breaks
        # Format: [00:05] Text here
        timestamp_pattern = r'\[(\d{2}:\d{2}(?:\.\d+)?)\]\s*(.+?)(?=\[|\Z)'
        matches = re.findall(timestamp_pattern, content, re.DOTALL)
        
        if matches:
            # Timestamped segments
            segments = []
            for timestamp, text in matches:
                # Convert timestamp to seconds
                parts = timestamp.split(':')
                seconds = int(parts[0]) * 60 + float(parts[1])
                segments.append({'time': seconds, 'text': text.strip()})
            return segments
        else:
            # No timestamps - treat as continuous narration
            # Split by paragraphs or sentences for better caption display
            paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
            if not paragraphs:
                paragraphs = [content.strip()]
            return [{'time': None, 'text': p} for p in paragraphs]
    
    def generate_tts_audio(self, segments):
        """Generate TTS audio from text segments"""
        if not segments:
            return []
            
        print("Generating TTS audio...")
        audio_files = []
        
        for i, segment in enumerate(segments):
            text = segment['text']
            audio_path = os.path.join(self.temp_dir, f"tts_segment_{i}.mp3")
            
            try:
                tts = gTTS(text=text, lang='en', slow=self.tts_slow)
                tts.save(audio_path)
                audio_files.append(audio_path)
                print(f"  Generated segment {i+1}/{len(segments)}")
            except Exception as e:
                print(f"  Error generating TTS for segment {i}: {e}")
                continue
        
        return audio_files
    
    def get_audio_duration(self, audio_path):
        """Get duration of audio file using ffprobe"""
        try:
            result = subprocess.run(
                ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                 '-of', 'default=noprint_wrappers=1:nokey=1', audio_path],
                capture_output=True,
                text=True,
                timeout=10
            )
            return float(result.stdout.strip())
        except:
            # Fallback to moviepy
            try:
                audio = AudioFileClip(audio_path)
                duration = audio.duration
                audio.close()
                return duration
            except Exception as e:
                print(f"  Warning: Could not get duration for {audio_path}: {e}")
                return 3.0  # Default fallback
    
    def create_caption_clips(self, segments, audio_files, video_duration):
        """Create caption text clips synchronized with audio"""
        if not segments or not audio_files:
            return []
            
        print("Creating caption clips...")
        caption_clips = []
        current_time = 0
        
        for i, (segment, audio_file) in enumerate(zip(segments, audio_files)):
            text = segment['text']
            
            # Get audio duration for this segment
            audio_duration = self.get_audio_duration(audio_file)
            
            # Use specified timestamp or sequential timing
            if segment['time'] is not None:
                start_time = segment['time']
            else:
                start_time = current_time
            
            end_time = min(start_time + audio_duration, video_duration)
            
            # Split long text into multiple lines
            max_chars_per_line = 60
            words = text.split()
            lines = []
            current_line = []
            current_length = 0
            
            for word in words:
                if current_length + len(word) + 1 > max_chars_per_line and current_line:
                    lines.append(' '.join(current_line))
                    current_line = [word]
                    current_length = len(word)
                else:
                    current_line.append(word)
                    current_length += len(word) + 1
            
            if current_line:
                lines.append(' '.join(current_line))
            
            caption_text = '\n'.join(lines[:3])  # Limit to 3 lines
            
            # Create text clip
            try:
                # Determine vertical position
                if self.caption_position == "top":
                    position = ('center', 50)
                elif self.caption_position == "center":
                    position = 'center'
                else:  # bottom
                    position = ('center', 'bottom')
                
                txt_clip = TextClip(
                    txt=caption_text,
                    font_size=self.font_size,
                    color=self.text_color,
                    bg_color=self.bg_color,
                    method='caption',
                    stroke_color='black',
                    stroke_width=2
                )
                
                txt_clip = txt_clip.with_position(position).with_start(start_time).with_duration(end_time - start_time)
                caption_clips.append(txt_clip)
                print(f"  Created caption {i+1}/{len(segments)} at {start_time:.2f}s")
            except Exception as e:
                print(f"  Error creating caption {i}: {e}")
                # Try alternative method without some parameters
                try:
                    txt_clip = TextClip(
                        txt=caption_text,
                        font_size=self.font_size,
                        color=self.text_color
                    )
                    position = ('center', 'bottom')
                    txt_clip = txt_clip.with_position(position).with_start(start_time).with_duration(end_time - start_time)
                    caption_clips.append(txt_clip)
                    print(f"  Created simplified caption {i+1}/{len(segments)}")
                except Exception as e2:
                    print(f"  Failed to create caption {i}: {e2}")
            
            current_time = end_time
        
        return caption_clips
    
    def process_video(self):
        """Main processing function"""
        print(f"Loading video: {self.video_path}")
        video = VideoFileClip(str(self.video_path))
        
        # Check if we have a script
        has_narration = self.text_path and self.text_path.exists()
        
        if has_narration:
            print(f"Reading script: {self.text_path}")
            segments = self.read_script()
            print(f"Found {len(segments)} narration segments")
            
            # Generate TTS audio
            audio_files = self.generate_tts_audio(segments)
            
            if not audio_files:
                print("Warning: No audio files generated, processing video without narration")
                has_narration = False
        else:
            print("No script provided - processing video without narration")
            segments = []
            audio_files = []
        
        # Process with or without narration
        if has_narration and audio_files:
            # Create audio clips
            print("Combining audio tracks...")
            audio_clips = []
            for af in audio_files:
                try:
                    audio_clips.append(AudioFileClip(af))
                except Exception as e:
                    print(f"  Warning: Could not load audio file {af}: {e}")
            
            if audio_clips:
                # Create composite audio with original video audio
                if video.audio:
                    try:
                        final_audio = CompositeAudioClip([video.audio] + audio_clips)
                    except Exception as e:
                        print(f"  Warning: Could not mix with original audio: {e}")
                        final_audio = CompositeAudioClip(audio_clips)
                else:
                    final_audio = CompositeAudioClip(audio_clips)
                
                # Create caption clips
                caption_clips = self.create_caption_clips(segments, audio_files, video.duration)
                
                # Composite video with captions
                print("Compositing video with captions...")
                if caption_clips:
                    try:
                        final_video = CompositeVideoClip([video] + caption_clips)
                    except Exception as e:
                        print(f"  Warning: Could not add captions: {e}")
                        final_video = video
                else:
                    final_video = video
                
                final_video = final_video.with_audio(final_audio)
                
                # Cleanup audio clips
                for clip in audio_clips:
                    if hasattr(clip, 'close'):
                        clip.close()
            else:
                # No valid audio clips, just use original video
                final_video = video
        else:
            # No narration - just re-encode the video
            print("Processing video without narration (re-encoding only)...")
            final_video = video
        
        # Write output
        print(f"Writing output to: {self.output_path}")
        try:
            final_video.write_videofile(
                str(self.output_path),
                codec='libx264',
                audio_codec='aac',
                fps=video.fps,
                logger='bar'
            )
        except Exception as e:
            print(f"Error writing video: {e}")
            return False
        
        # Cleanup
        video.close()
        if hasattr(final_video, 'close'):
            final_video.close()
        
        if has_narration:
            print(f"\n✓ Successfully created narrated video: {self.output_path}")
        else:
            print(f"\n✓ Successfully processed video: {self.output_path}")
        return True


def main():
    if len(sys.argv) < 2:
        print("Usage: python video_narrator.py <video.mp4> [script.txt] [output.mp4]")
        print("\nExamples:")
        print("  # Process video without narration (compression only):")
        print("  python video_narrator.py input.mp4")
        print()
        print("  # Process video with narration:")
        print("  python video_narrator.py input.mp4 script.txt")
        print()
        print("  # Process video with custom output path:")
        print("  python video_narrator.py input.mp4 script.txt output.mp4")
        print("\nScript format options:")
        print("  1. Plain text (will be narrated as continuous speech)")
        print("  2. Timestamped segments:")
        print("     [00:05] First narration segment")
        print("     [00:15] Second narration segment")
        sys.exit(1)
    
    video_path = sys.argv[1]
    text_path = sys.argv[2] if len(sys.argv) > 2 else None
    output_path = sys.argv[3] if len(sys.argv) > 3 else None
    
    if not os.path.exists(video_path):
        print(f"Error: Video file not found: {video_path}")
        sys.exit(1)
    
    if text_path and not os.path.exists(text_path):
        print(f"Error: Text file not found: {text_path}")
        sys.exit(1)
    
    narrator = VideoNarrator(video_path, text_path, output_path)
    success = narrator.process_video()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
