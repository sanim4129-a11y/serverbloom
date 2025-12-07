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


# Method 1: Load existing video file
video = VideoFileClip("input_video.mp4")
print("✅ Loaded video from file")

# Display video information
print(f"📊 Duration: {video.duration} seconds")
print(f"📐 Size: {video.size} (width x height)")
print(f"🎞️  FPS: {video.fps}")
print(f"🔊 Has audio: {video.audio is not None}")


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


