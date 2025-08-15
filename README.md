# Gesture Volume Control

A Python application that uses computer vision to detect hand gestures and control system volume in real-time.

## Features

- **Real-time hand detection** using OpenCV and color segmentation
- **Gesture recognition** for volume control (up/down, left/right movements)
- **System volume control** using PowerShell commands (Windows)
- **Visual feedback** with bounding boxes and gesture indicators
- **Debug view** showing the hand detection mask

## Requirements

- Python 3.7+
- Webcam
- Windows (for volume control functionality)

## Installation

1. **Activate your virtual environment:**
   ```bash
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. **Run the application:**
   ```bash
   python gesture_volume_control.py
   ```

2. **Control volume with gestures:**
   - **1 finger pointing UP** → Increase volume
   - **2 fingers pointing DOWN** → Decrease volume
   - **3 fingers** → Increase volume (alternative)
   - **4 fingers** → Decrease volume (alternative)
   - **Press 'q'** to quit

3. **Tips for best results:**
   - Ensure good lighting conditions
   - Keep your hand clearly visible to the camera
   - Use slow, deliberate movements
   - Maintain a consistent background

## How It Works

### Hand Detection
- Uses HSV color space to detect skin tones
- Applies morphological operations to clean up the detection
- Finds the largest contour (assumed to be the hand)

### Gesture Recognition
- Counts fingers using convexity defects analysis
- Detects finger pointing direction (up/down)
- Maps finger count and position to volume control actions

### Volume Control
- Uses PowerShell commands to control Windows system volume
- Implements cooldown to prevent rapid volume changes
- Provides visual and console feedback

## Troubleshooting

### Camera Issues
- Ensure your webcam is connected and working
- Check if other applications are using the camera
- Try changing the camera index in the code if needed

### Hand Detection Issues
- Adjust lighting conditions
- Ensure your hand is clearly visible
- Check the mask window for debugging
- Modify the skin color thresholds if needed

### Volume Control Issues
- Ensure you're running on Windows
- Check PowerShell execution policy
- Run as administrator if needed

## Customization

You can modify the following parameters in the code:
- `volume_step`: How much to change volume per gesture
- `gesture_cooldown`: Minimum time between gesture recognition
- `gesture_threshold`: Minimum movement distance for gesture detection
- Skin color thresholds for better hand detection

## License

This project is open source and available under the MIT License.
