"""
STEP-BY-STEP VIDEO EDITING TUTORIAL WITH MOVIEPY 1.0.3
Perfect for learning and testing each concept individually
"""

import os
import numpy as np
from moviepy.editor import *
from moviepy.video.fx.all import resize, fadein, fadeout, mirror_x, crop, speedx

print("🎬 MoviePy 1.0.3 Step-by-Step Tutorial")
print("=" * 60)

# Step 1: Setup and Basic Video Loading
print("\n" + "="*50)
print("STEP 1: SETUP AND BASIC VIDEO LOADING")
print("="*50)

# Create output directory
os.makedirs('output', exist_ok=True)
print("✅ Created 'output' directory")

# Method 1: Load existing video file
try:
    video = VideoFileClip("input_video.mp4")
    print("✅ Loaded video from file")
except:
    # Method 2: Create a demo video if no file exists
    print("⚠️  No input video found. Creating demo video...")
    # Create a color clip (red screen)
    video = ColorClip(size=(640, 480), color=(255, 0, 0), duration=10)
    video = video.set_fps(24)
    print("✅ Created demo color clip")

# Display video information
print(f"📊 Duration: {video.duration} seconds")
print(f"📐 Size: {video.size} (width x height)")
print(f"🎞️  FPS: {video.fps}")
print(f"🔊 Has audio: {video.audio is not None}")

# Let's test by exporting the original
print("\n💾 Testing export with original video...")
video.write_videofile("output/01_original.mp4", verbose=False, logger=None)
print("✅ Exported original video as '01_original.mp4'")

# Step 2: Basic Editing - Trimming
print("\n" + "="*50)
print("STEP 2: BASIC EDITING - TRIMMING")
print("="*50)

# Trim video from 2nd to 8th second
trimmed = video.subclip(2, 8)
print(f"✂️  Trimmed from {video.duration}s to {trimmed.duration}s (2s-8s)")

# Export trimmed version
trimmed.write_videofile("output/02_trimmed.mp4", verbose=False, logger=None)
print("✅ Exported trimmed video as '02_trimmed.mp4'")

# Step 3: Splitting into Parts
print("\n" + "="*50)
print("STEP 3: SPLITTING VIDEO INTO PARTS")
print("="*50)

# Split video into 3 equal parts
part1 = video.subclip(0, 3)
part2 = video.subclip(3, 6) 
part3 = video.subclip(6, 9)

print(f"🔀 Split into 3 parts:")
print(f"   Part 1: 0-3s ({part1.duration}s)")
print(f"   Part 2: 3-6s ({part2.duration}s)") 
print(f"   Part 3: 6-9s ({part3.duration}s)")

# Export individual parts
part1.write_videofile("output/03_part1.mp4", verbose=False, logger=None)
part2.write_videofile("output/03_part2.mp4", verbose=False, logger=None) 
part3.write_videofile("output/03_part3.mp4", verbose=False, logger=None)
print("✅ Exported all 3 parts")

# Step 4: Concatenation (Joining Clips)
print("\n" + "="*50)
print("STEP 4: CONCATENATION (JOINING CLIPS)")
print("="*50)

# Join the 3 parts back together
joined = concatenate_videoclips([part1, part2, part3])
print(f"🔗 Joined 3 clips into one: {joined.duration}s total")

joined.write_videofile("output/04_joined.mp4", verbose=False, logger=None)
print("✅ Exported joined video as '04_joined.mp4'")

# Step 5: Video Effects - Resizing
print("\n" + "="*50)
print("STEP 5: VIDEO EFFECTS - RESIZING")
print("="*50)

# Resize to different dimensions
resized_small = video.resize(height=240)  # Half height
resized_large = video.resize(width=800)   # Larger width

print(f"🔄 Resizing examples:")
print(f"   Original: {video.size}")
print(f"   Small (240p): {resized_small.size}")
print(f"   Large (800w): {resized_large.size}")

resized_small.write_videofile("output/05_resized_small.mp4", verbose=False, logger=None)
resized_large.write_videofile("output/05_resized_large.mp4", verbose=False, logger=None)
print("✅ Exported resized videos")

# Step 6: Video Effects - Speed Changes
print("\n" + "="*50)
print("STEP 6: VIDEO EFFECTS - SPEED CHANGES")
print("="*50)

# Change playback speed
slow_motion = video.fx(speedx, 0.5)   # 50% speed (slower)
fast_motion = video.fx(speedx, 2.0)   # 200% speed (faster)

print(f"🎬 Speed changes:")
print(f"   Original: 1.0x speed ({video.duration}s)")
print(f"   Slow motion: 0.5x speed ({slow_motion.duration}s)")
print(f"   Fast motion: 2.0x speed ({fast_motion.duration}s)")

slow_motion.write_videofile("output/06_slow_motion.mp4", verbose=False, logger=None)
fast_motion.write_videofile("output/06_fast_motion.mp4", verbose=False, logger=None)
print("✅ Exported speed-modified videos")

# Step 7: Video Effects - Transitions
print("\n" + "="*50)
print("STEP 7: VIDEO EFFECTS - TRANSITIONS")
print("="*50)

# Apply fade in and fade out
faded = video.fx(fadein, 2).fx(fadeout, 2)  # 2 second fades
print("🌅 Applied 2-second fade in and fade out")

faded.write_videofile("output/07_faded.mp4", verbose=False, logger=None)
print("✅ Exported faded video")

# Step 8: Video Effects - Mirror and Crop
print("\n" + "="*50)
print("STEP 8: VIDEO EFFECTS - MIRROR AND CROP")
print("="*50)

# Mirror effect
mirrored = video.fx(mirror_x)
print("🪞 Applied horizontal mirror effect")

# Crop video (remove edges)
cropped = video.fx(crop, x1=100, y1=100, x2=540, y2=380)
print(f"🔲 Cropped from {video.size} to {cropped.size}")

mirrored.write_videofile("output/08_mirrored.mp4", verbose=False, logger=None)
cropped.write_videofile("output/08_cropped.mp4", verbose=False, logger=None)
print("✅ Exported mirrored and cropped videos")

# Step 9: Custom Color Effects
print("\n" + "="*50)
print("STEP 9: CUSTOM COLOR EFFECTS")
print("="*50)

def apply_sepia(frame):
    """Apply sepia tone effect"""
    frame = frame.astype(float)
    # Sepia formula
    r = frame[:,:,0] * 0.393 + frame[:,:,1] * 0.769 + frame[:,:,2] * 0.189
    g = frame[:,:,0] * 0.349 + frame[:,:,1] * 0.686 + frame[:,:,2] * 0.168
    b = frame[:,:,0] * 0.272 + frame[:,:,1] * 0.534 + frame[:,:,2] * 0.131
    
    frame[:,:,0] = np.minimum(r, 255)
    frame[:,:,1] = np.minimum(g, 255)
    frame[:,:,2] = np.minimum(b, 255)
    return frame.astype('uint8')

def apply_grayscale(frame):
    """Convert to black and white"""
    return np.dot(frame[...,:3], [0.2989, 0.5870, 0.1140]).astype('uint8')

# Apply custom effects
sepia_clip = video.fl_image(apply_sepia)
grayscale_clip = video.fl_image(apply_grayscale)

print("🎨 Applied custom color effects:")
print("   - Sepia tone")
print("   - Grayscale")

sepia_clip.write_videofile("output/09_sepia.mp4", verbose=False, logger=None)
grayscale_clip.write_videofile("output/09_grayscale.mp4", verbose=False, logger=None)
print("✅ Exported color-effect videos")

# Step 10: Text Overlays
print("\n" + "="*50)
print("STEP 10: TEXT OVERLAYS")
print("="*50)

# Create text clip with styling
title_text = TextClip(
    "MoviePy Tutorial", 
    fontsize=40, 
    color='white',
    font='Arial-Bold',
    stroke_color='black',
    stroke_width=2
)

# Position and time the text
title_text = title_text.set_position('center').set_duration(5).set_start(1)

# Combine video and text
video_with_text = CompositeVideoClip([video, title_text])

print("📝 Added text overlay:")
print("   - Text: 'MoviePy Tutorial'")
print("   - Position: center")
print("   - Duration: 5 seconds")
print("   - Start: 1 second")

video_with_text.write_videofile("output/10_text_overlay.mp4", verbose=False, logger=None)
print("✅ Exported video with text overlay")

# Step 11: Multiple Text Layers
print("\n" + "="*50)
print("STEP 11: MULTIPLE TEXT LAYERS")
print("="*50)

# Create multiple text elements
main_title = TextClip("Main Title", fontsize=50, color='white')
main_title = main_title.set_position(('center', 100)).set_duration(5).set_start(0)

subtitle = TextClip("Subtitle Here", fontsize=30, color='yellow')  
subtitle = subtitle.set_position(('center', 200)).set_duration(4).set_start(1)

watermark = TextClip("Watermark", fontsize=20, color='rgba(255,255,255,0.7)')
watermark = watermark.set_position(('right', 'bottom')).set_duration(10).set_start(0)

# Combine all elements
multi_text_video = CompositeVideoClip([video, main_title, subtitle, watermark])

print("📚 Added multiple text layers:")
print("   - Main title (top)")
print("   - Subtitle (middle)") 
print("   - Watermark (bottom-right)")

multi_text_video.write_videofile("output/11_multi_text.mp4", verbose=False, logger=None)
print("✅ Exported video with multiple text layers")

# Step 12: Image Overlays
print("\n" + "="*50)
print("STEP 12: IMAGE OVERLAYS")
print("="*50)

try:
    # Try to load and add a logo
    logo = ImageClip("logo.png").set_duration(5).resize(height=80)
    logo = logo.set_position(('left', 'top')).set_start(2)
    
    video_with_logo = CompositeVideoClip([video, logo])
    video_with_logo.write_videofile("output/12_image_overlay.mp4", verbose=False, logger=None)
    print("✅ Exported video with image overlay")
    
except Exception as e:
    print(f"⚠️  Could not add image overlay (logo.png not found): {e}")
    # Create a simple colored box as placeholder
    logo_placeholder = ColorClip(size=(100, 80), color=(0, 255, 0), duration=5)
    logo_placeholder = logo_placeholder.set_position(('left', 'top')).set_start(2)
    video_with_logo = CompositeVideoClip([video, logo_placeholder])
    video_with_logo.write_videofile("output/12_image_overlay.mp4", verbose=False, logger=None)
    print("✅ Exported video with placeholder overlay")

# Step 13: Audio Operations
print("\n" + "="*50)
print("STEP 13: AUDIO OPERATIONS")
print("="*50)

if video.audio is not None:
    # Extract audio
    audio = video.audio
    
    print(f"🔊 Audio information:")
    print(f"   Duration: {audio.duration}s")
    print(f"   FPS: {audio.fps}")
    
    # Apply audio effects
    audio_faded = audio.audio_fadein(2).audio_fadeout(2)
    audio_louder = audio.volumex(1.5)  # 50% louder
    audio_quieter = audio.volumex(0.5)  # 50% quieter
    
    # Apply to video
    video_faded_audio = video.with_audio(audio_faded)
    video_louder_audio = video.with_audio(audio_louder)
    video_quieter_audio = video.with_audio(audio_quieter)
    
    video_faded_audio.write_videofile("output/13_audio_faded.mp4", verbose=False, logger=None)
    video_louder_audio.write_videofile("output/13_audio_louder.mp4", verbose=False, logger=None)
    video_quieter_audio.write_videofile("output/13_audio_quieter.mp4", verbose=False, logger=None)
    
    print("✅ Exported videos with modified audio:")
    print("   - Faded audio")
    print("   - Louder audio") 
    print("   - Quieter audio")
else:
    print("🔇 No audio track found in video")

# Step 14: Creating Slideshows
print("\n" + "="*50)
print("STEP 14: CREATING SLIDESHOWS FROM IMAGES")
print("="*50)

# Create colored slides as demo
slides = []
colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (128, 0, 128)]

for i, color in enumerate(colors):
    # Create colored slide
    slide = ColorClip(size=(640, 480), color=color, duration=2)
    slide = slide.set_fps(24)
    
    # Add slide number text
    text = TextClip(f"Slide {i+1}", fontsize=60, color='white')
    text = text.set_position('center').set_duration(2)
    
    # Combine background and text
    final_slide = CompositeVideoClip([slide, text])
    slides.append(final_slide)

# Create slideshow
slideshow = concatenate_videoclips(slides)
print(f"🎬 Created slideshow with {len(slides)} slides, duration: {slideshow.duration}s")

slideshow.write_videofile("output/14_slideshow.mp4", verbose=False, logger=None)
print("✅ Exported slideshow")

# Step 15: Advanced - Custom Animation
print("\n" + "="*50)
print("STEP 15: ADVANCED - CUSTOM ANIMATION")
print("="*50)

def create_animation_frame(t):
    """Create custom animated frame"""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    
    # Animated circle
    center_x = 320 + 100 * np.sin(t * 2)
    center_y = 240 + 100 * np.cos(t * 2)
    radius = 50 + 30 * np.sin(t * 3)
    
    # Create grid for circle
    y, x = np.ogrid[:480, :640]
    mask = (x - center_x)**2 + (y - center_y)**2 <= radius**2
    
    # Color changing
    r = int(127 + 127 * np.sin(t))
    g = int(127 + 127 * np.sin(t + 2*np.pi/3))
    b = int(127 + 127 * np.sin(t + 4*np.pi/3))
    
    frame[mask] = [r, g, b]
    return frame

# Create animation
animation = VideoClip(create_animation_frame, duration=5)
animation = animation.set_fps(24)

# Add title
title = TextClip("Custom Animation", fontsize=30, color='white')
title = title.set_position(('center', 50)).set_duration(5)

final_animation = CompositeVideoClip([animation, title])

print("✨ Created custom animation with:")
print("   - Moving circle")
print("   - Pulsating radius")
print("   - Color changes")

final_animation.write_videofile("output/15_custom_animation.mp4", verbose=False, logger=None)
print("✅ Exported custom animation")

# Step 16: Export with Different Quality Settings
print("\n" + "="*50)
print("STEP 16: EXPORT WITH DIFFERENT QUALITY SETTINGS")
print("="*50)

# High quality
video.write_videofile(
    "output/16_high_quality.mp4",
    codec='libx264',
    bitrate='2000k',
    audio_codec='aac',
    verbose=False,
    logger=None
)

# Medium quality  
video.write_videofile(
    "output/16_medium_quality.mp4", 
    codec='libx264',
    bitrate='1000k',
    audio_codec='aac',
    verbose=False, 
    logger=None
)

# Low quality
video.write_videofile(
    "output/16_low_quality.mp4",
    codec='libx264', 
    bitrate='500k',
    audio_codec='aac',
    verbose=False,
    logger=None
)

print("📊 Exported same video with different quality settings:")
print("   - High quality (2000k bitrate)")
print("   - Medium quality (1000k bitrate)")
print("   - Low quality (500k bitrate)")

# Final Cleanup
print("\n" + "="*50)
print("CLEANUP AND SUMMARY")
print("="*50)

# Close all clips to free memory
clips_to_close = [
    video, trimmed, part1, part2, part3, joined, resized_small, resized_large,
    slow_motion, fast_motion, faded, mirrored, cropped, sepia_clip, grayscale_clip,
    video_with_text, multi_text_video
]

# Add audio clips if they exist
if video.audio is not None:
    clips_to_close.extend([audio_faded, audio_louder, audio_quieter])

# Add slideshow and animation
clips_to_close.extend([slideshow, animation, final_animation])

for clip in clips_to_close:
    try:
        clip.close()
    except:
        pass

print("✅ Closed all clips and freed memory")
print("\n🎉 TUTORIAL COMPLETED SUCCESSFULLY!")
print("📁 Check the 'output' folder for all generated videos:")
print("   01_original.mp4      - Original video")
print("   02_trimmed.mp4       - Trimmed video") 
print("   03_part[1-3].mp4     - Split parts")
print("   04_joined.mp4        - Joined clips")
print("   05_resized_*.mp4     - Different sizes")
print("   06_*_motion.mp4      - Speed changes")
print("   07_faded.mp4         - Fade transitions")
print("   08_*.mp4             - Mirror and crop")
print("   09_*.mp4             - Color effects")
print("   10_text_overlay.mp4  - Basic text")
print("   11_multi_text.mp4    - Multiple text layers")
print("   12_image_overlay.mp4 - Image overlay")
print("   13_audio_*.mp4       - Audio modifications")
print("   14_slideshow.mp4     - Image slideshow")
print("   15_custom_animation.mp4 - Custom animation")
print("   16_*_quality.mp4     - Different export qualities")

print(f"\n💡 Total videos created: {len([f for f in os.listdir('output') if f.endswith('.mp4')])}")
print("🚀 You've learned all major MoviePy features!")

# Optional: Test individual steps by commenting out sections
print("\n" + "="*50)
print("LEARNING TIP: Comment out steps to test individually!")
print("="*50)
print("To practice specific features, you can:")
print("1. Comment out steps you don't need with #")
print("2. Run the script to test only certain features")
print("3. Modify parameters to see different results")
print("4. Create your own custom effects and overlays")