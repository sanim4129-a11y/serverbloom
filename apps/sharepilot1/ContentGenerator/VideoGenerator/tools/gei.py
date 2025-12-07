import os
import requests

# Dictionary mapping output file paths to their download URLs
visual_assets = {
    "outputs/images/intro.jpg": "https://unsplash.com/photos/power-lines-at-sunset-dQpEV4tPGZE/download?force=true",
    "outputs/images/battery_basics.jpg": "https://unsplash.com/photos/lithium-battery-cells-u7ldh_tgEJ4/download?force=true",
    "outputs/images/grid_storage.jpg": "https://unsplash.com/photos/solar-panels-near-wind-turbines-KQPEhYweTn4/download?force=true",
    "outputs/images/diverse_tech.jpg": "https://unsplash.com/photos/assorted-energy-storage-prototypes-pZld9Z1-v-g/download?force=true",
    "outputs/images/future_energy.jpg": "https://unsplash.com/photos/futuristic-renewable-cityscape-M1N7-EMtYvY/download?force=true",
    "outputs/images/conclusion.jpg": "https://unsplash.com/photos/blue-globe-in-hands-r0saAQNjEjQ/download?force=true",
}

# Create directories if they don’t exist
os.makedirs("outputs/images", exist_ok=True)

# Download each image
for file_path, url in visual_assets.items():
    print(f"Downloading {file_path}...")
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()  # Check for HTTP errors
        
        with open(file_path, "wb") as f:
            f.write(response.content)
        print(f"✅ Saved: {file_path}")
    except Exception as e:
        print(f"❌ Failed to download {url}: {e}")

print("All downloads completed.")
