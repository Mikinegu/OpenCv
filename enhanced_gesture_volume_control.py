import cv2
import numpy as np
import time
import subprocess
import platform
import json
import os

# Import the advanced hand detection
from advanced_hand_detection import AdvancedHandDetection

# Windows volume control
if platform.system() == "Windows":
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    except ImportError:
        print("pycaw not available, using fallback volume control")

class EnhancedGestureVolumeControl:
    def __init__(self, config_file="gesture_config.json"):
        # Load configuration
        self.config = self.load_config(config_file)
        
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config['camera']['width'])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config['camera']['height'])
        self.cap.set(cv2.CAP_PROP_FPS, self.config['camera']['fps'])
        
        # Initialize advanced hand detection
        self.hand_detector = AdvancedHandDetection()
        
        # Volume control variables
        self.current_volume = self.get_system_volume()
        self.volume_step = self.config['volume']['step_size']
        self.last_gesture_time = 0
        self.gesture_cooldown = self.config['gesture']['cooldown']
        
        # Volume limits
        self.min_volume = self.config['volume']['min_volume']
        self.max_volume = self.config['volume']['max_volume']
        
        # Gesture tracking with smoothing
        self.gesture_history = []
        self.max_gesture_history = self.config['gesture']['history_size']
        self.gesture_smoothing = self.config['gesture']['smoothing']
        
        # Performance tracking
        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.frame_skip = self.config['performance']['frame_skip']
        self.frame_count = 0
        
        # Status tracking
        self.is_muted = False
        self.last_volume_before_mute = 50
        self.connection_status = "Connected"
        
        # Visual feedback
        self.feedback_duration = 2.0
        self.last_feedback_time = 0
        self.current_feedback = ""
        
    def load_config(self, config_file):
        """Load configuration from JSON file or create default"""
        default_config = {
            "camera": {
                "width": 640,
                "height": 480,
                "fps": 30
            },
            "volume": {
                "step_size": 5,
                "min_volume": 0,
                "max_volume": 100,
                "smooth_transitions": True
            },
            "gesture": {
                "cooldown": 0.8,
                "history_size": 5,
                "smoothing": 0.7,
                "confidence_threshold": 0.6
            },
            "performance": {
                "frame_skip": 2,
                "enable_fps_display": True
            },
            "ui": {
                "show_confidence_bar": True,
                "show_volume_bar": True,
                "show_instructions": True
            }
        }
        
        try:
            if os.path.exists(config_file):
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                    # Merge user config with defaults
                    self.merge_configs(default_config, user_config)
                    print(f"Configuration loaded from {config_file}")
            else:
                # Save default config
                with open(config_file, 'w') as f:
                    json.dump(default_config, f, indent=2)
                print(f"Default configuration saved to {config_file}")
        except Exception as e:
            print(f"Error loading config: {e}, using defaults")
        
        return default_config
    
    def merge_configs(self, default_config, user_config):
        """Recursively merge user configuration with defaults"""
        for key, value in user_config.items():
            if key in default_config:
                if isinstance(value, dict) and isinstance(default_config[key], dict):
                    self.merge_configs(default_config[key], value)
                else:
                    default_config[key] = value
    
    def get_system_volume(self):
        """Get current system volume"""
        try:
            if platform.system() == "Windows":
                try:
                    # Use pycaw for volume control
                    devices = AudioUtilities.GetSpeakers()
                    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                    volume = cast(interface, POINTER(IAudioEndpointVolume))
                    current_vol = volume.GetMasterVolumeLevelScalar()
                    return int(current_vol * 100)
                except Exception:
                    return 50
            else:
                return 50
        except:
            return 50
    
    def set_system_volume(self, volume):
        """Set system volume (0-100) with smoothing and limits"""
        # Apply volume limits
        volume = max(self.min_volume, min(self.max_volume, volume))
        
        # Smooth volume transitions if enabled
        if self.config['volume']['smooth_transitions']:
            current_vol = self.current_volume
            step = (volume - current_vol) / 3  # Smooth in 3 steps
            for i in range(3):
                smooth_vol = int(current_vol + step * (i + 1))
                self._set_volume_direct(smooth_vol)
                time.sleep(0.05)  # Small delay for smooth effect
        
        # Set final volume
        self._set_volume_direct(volume)
        self.current_volume = volume
        
        # Update feedback
        self.current_feedback = f"Volume: {volume}%"
        self.last_feedback_time = time.time()
    
    def _set_volume_direct(self, volume):
        """Direct volume setting without smoothing"""
        try:
            if platform.system() == "Windows":
                try:
                    # Use pycaw for volume control
                    devices = AudioUtilities.GetSpeakers()
                    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                    volume_interface = cast(interface, POINTER(IAudioEndpointVolume))
                    
                    # Set volume (0.0 to 1.0)
                    volume_interface.SetMasterVolumeLevelScalar(volume / 100.0, None)
                    
                except Exception as e:
                    print(f"Error setting volume with pycaw: {e}")
                    # Fallback: try using PowerShell
                    try:
                        subprocess.run(['powershell', '-command', 
                                      f'(Get-WmiObject -Class MSFT_MixerVolumeLevel -Namespace root/standardcimv2).MasterVolume = {volume}'], 
                                      capture_output=True, check=True)
                    except Exception:
                        print(f"Volume would be set to: {volume}% (no volume control method available)")
                    
            else:
                print(f"Volume would be set to: {volume}%")
        except Exception as e:
            print(f"Error setting volume: {e}")
            print("Note: You may need to run as administrator for volume control")
    
    def toggle_mute(self):
        """Toggle mute state"""
        if self.is_muted:
            # Unmute and restore previous volume
            self.is_muted = False
            self.set_system_volume(self.last_volume_before_mute)
            self.current_feedback = "Unmuted"
        else:
            # Mute and store current volume
            self.is_muted = True
            self.last_volume_before_mute = self.current_volume
            self._set_volume_direct(0)
            self.current_feedback = "Muted"
        
        self.last_feedback_time = time.time()
    
    def process_gesture(self, gesture, finger_count, orientation):
        """Process detected gesture and control volume with enhanced logic"""
        current_time = time.time()
        
        # Add gesture to history
        self.gesture_history.append({
            'gesture': gesture,
            'finger_count': finger_count,
            'orientation': orientation,
            'timestamp': current_time
        })
        
        # Keep only recent history
        if len(self.gesture_history) > self.max_gesture_history:
            self.gesture_history.pop(0)
        
        # Check if enough time has passed since last gesture
        if (current_time - self.last_gesture_time) > self.gesture_cooldown:
            
            # Analyze gesture confidence based on history
            gesture_confidence = self.analyze_gesture_confidence(gesture, finger_count)
            
            if gesture_confidence > self.config['gesture']['confidence_threshold']:
                if gesture == "VOLUME_UP":
                    new_volume = min(self.max_volume, self.current_volume + self.volume_step)
                    if new_volume != self.current_volume:
                        self.set_system_volume(new_volume)
                    
                elif gesture == "VOLUME_DOWN":
                    new_volume = max(self.min_volume, self.current_volume - self.volume_step)
                    if new_volume != self.current_volume:
                        self.set_system_volume(new_volume)
                    
                elif gesture == "MUTE_TOGGLE":
                    self.toggle_mute()
                
                self.last_gesture_time = current_time
                
                # Visual feedback
                self.show_gesture_feedback(gesture, gesture_confidence)
    
    def analyze_gesture_confidence(self, current_gesture, current_finger_count):
        """Analyze confidence of current gesture based on history with smoothing"""
        if not self.gesture_history:
            return 0.0
        
        # Count how many times this gesture appeared recently
        recent_gestures = [g for g in self.gesture_history[-3:] if g['gesture'] == current_gesture]
        
        # Count how many times this finger count appeared recently
        recent_finger_counts = [g for g in self.gesture_history[-3:] if g['finger_count'] == current_finger_count]
        
        # Calculate confidence based on consistency
        gesture_consistency = len(recent_gestures) / min(3, len(self.gesture_history))
        finger_consistency = len(recent_finger_counts) / min(3, len(self.gesture_history))
        
        # Apply smoothing
        if len(self.gesture_history) > 1:
            prev_confidence = self.gesture_history[-2].get('confidence', 0.0)
            current_confidence = (gesture_consistency + finger_consistency) / 2.0
            smoothed_confidence = (self.gesture_smoothing * prev_confidence + 
                                 (1 - self.gesture_smoothing) * current_confidence)
        else:
            smoothed_confidence = (gesture_consistency + finger_consistency) / 2.0
        
        # Store confidence in history
        if self.gesture_history:
            self.gesture_history[-1]['confidence'] = smoothed_confidence
        
        return smoothed_confidence
    
    def show_gesture_feedback(self, gesture, confidence):
        """Show visual feedback for detected gesture"""
        # Enhanced feedback system
        feedback_messages = {
            "VOLUME_UP": f"Volume +{self.volume_step}",
            "VOLUME_DOWN": f"Volume -{self.volume_step}",
            "MUTE_TOGGLE": "Mute Toggle"
        }
        
        if gesture in feedback_messages:
            self.current_feedback = feedback_messages[gesture]
            self.last_feedback_time = time.time()
    
    def calculate_fps(self):
        """Calculate and display FPS"""
        self.fps_counter += 1
        current_time = time.time()
        
        if current_time - self.fps_start_time >= 1.0:
            fps = self.fps_counter / (current_time - self.fps_start_time)
            self.fps_counter = 0
            self.fps_start_time = current_time
            return fps
        
        return None
    
    def draw_ui(self, frame, gesture, finger_count, orientation, fps=None):
        """Draw enhanced user interface elements"""
        # Draw current volume with status
        volume_color = (0, 255, 0) if not self.is_muted else (0, 0, 255)
        cv2.putText(frame, f"Volume: {self.current_volume}%", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, volume_color, 2)
        
        # Draw mute status
        if self.is_muted:
            cv2.putText(frame, "MUTED", (200, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        # Draw gesture info
        if gesture:
            cv2.putText(frame, f"Gesture: {gesture}", 
                       (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        # Draw finger count
        if finger_count:
            cv2.putText(frame, f"Fingers: {finger_count}", 
                       (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
        
        # Draw orientation
        if orientation:
            cv2.putText(frame, f"Orientation: {orientation}", 
                       (10, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
        
        # Draw FPS if enabled
        if self.config['performance']['enable_fps_display'] and fps:
            cv2.putText(frame, f"FPS: {fps:.1f}", 
                       (10, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Draw volume bar if enabled
        if self.config['ui']['show_volume_bar']:
            bar_width = int(300 * (self.current_volume / 100))
            cv2.rectangle(frame, (10, 220), (10 + bar_width, 240), (0, 255, 0), -1)
            cv2.rectangle(frame, (10, 220), (310, 240), (255, 255, 255), 2)
            cv2.putText(frame, f"{self.current_volume}%", 
                       (320, 235), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        
        # Draw confidence bar if enabled
        if self.config['ui']['show_confidence_bar'] and gesture and self.gesture_history:
            confidence = self.analyze_gesture_confidence(gesture, finger_count)
            bar_width = int(200 * confidence)
            cv2.rectangle(frame, (10, 260), (10 + bar_width, 275), (0, 255, 0), -1)
            cv2.rectangle(frame, (10, 260), (210, 275), (255, 255, 255), 2)
            cv2.putText(frame, f"Confidence: {confidence:.2f}", 
                       (220, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Draw current feedback
        if time.time() - self.last_feedback_time < self.feedback_duration:
            cv2.putText(frame, self.current_feedback, 
                       (10, 300), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        
        # Draw instructions if enabled
        if self.config['ui']['show_instructions']:
            cv2.putText(frame, "1 finger UP = Volume + | 2 fingers DOWN = Volume - | 5 fingers = Mute", 
                       (10, 450), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(frame, "Press 'q' to quit | Press 'c' to change volume step | Press 'm' to toggle mute", 
                       (10, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Draw connection status
        status_color = (0, 255, 0) if self.connection_status == "Connected" else (0, 0, 255)
        cv2.putText(frame, f"Status: {self.connection_status}", 
                   (500, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)
    
    def handle_keyboard_input(self, key):
        """Handle keyboard input for additional controls"""
        if key == ord('c'):
            # Change volume step size
            current_steps = [1, 2, 5, 10, 15, 20]
            current_index = current_steps.index(self.volume_step) if self.volume_step in current_steps else 2
            next_index = (current_index + 1) % len(current_steps)
            self.volume_step = current_steps[next_index]
            self.current_feedback = f"Volume step: {self.volume_step}"
            self.last_feedback_time = time.time()
            print(f"Volume step changed to: {self.volume_step}")
            
        elif key == ord('m'):
            # Toggle mute
            self.toggle_mute()
            print(f"Mute {'enabled' if self.is_muted else 'disabled'}")
            
        elif key == ord('s'):
            # Save current configuration
            self.save_config()
            self.current_feedback = "Config saved"
            self.last_feedback_time = time.time()
            print("Configuration saved")
    
    def save_config(self):
        """Save current configuration to file"""
        try:
            with open("gesture_config.json", 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def run(self):
        """Main loop for enhanced gesture detection and volume control"""
        print("Enhanced Gesture Volume Control Started!")
        print("Features:")
        print("- Advanced finger counting with multiple algorithms")
        print("- Hand pose analysis and orientation detection")
        print("- Gesture confidence analysis with smoothing")
        print("- Volume limits and smooth transitions")
        print("- Performance optimization with frame skipping")
        print("- Configuration file support")
        print("\nControls:")
        print("- 1 finger pointing UP → Increase volume")
        print("- 2 fingers pointing DOWN → Decrease volume")
        print("- 3 fingers → Increase volume (alternative)")
        print("- 4 fingers → Decrease volume (alternative)")
        print("- 5 fingers → Mute toggle")
        print("- Press 'q' to quit")
        print("- Press 'c' to change volume step size")
        print("- Press 'm' to toggle mute manually")
        print("- Press 's' to save configuration")
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("Failed to grab frame")
                self.connection_status = "Camera Error"
                break
            
            # Frame skipping for performance
            self.frame_count += 1
            if self.frame_count % self.frame_skip != 0:
                continue
            
            # Flip frame horizontally for more intuitive control
            frame = cv2.flip(frame, 1)
            
            # Detect hand using enhanced detection
            try:
                contour, mask = self.hand_detector.detect_hand_enhanced(frame)
                
                # Classify gesture
                gesture, finger_count, orientation = self.hand_detector.classify_gesture(contour, frame)
                
                # Process gesture
                if gesture:
                    self.process_gesture(gesture, finger_count, orientation)
                    
                self.connection_status = "Connected"
                
            except Exception as e:
                print(f"Error in gesture detection: {e}")
                gesture, finger_count, orientation = None, None, None
                self.connection_status = "Detection Error"
            
            # Calculate FPS
            fps = self.calculate_fps()
            
            # Draw UI
            self.draw_ui(frame, gesture, finger_count, orientation, fps)
            
            # Show the frame
            cv2.imshow('Enhanced Gesture Volume Control', frame)
            
            # Show the mask for debugging
            cv2.imshow('Enhanced Hand Mask', mask)
            
            # Check for keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            else:
                self.handle_keyboard_input(key)
        
        self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        self.cap.release()
        cv2.destroyAllWindows()
        print("Enhanced Gesture Volume Control stopped.")

if __name__ == "__main__":
    try:
        controller = EnhancedGestureVolumeControl()
        controller.run()
    except KeyboardInterrupt:
        print("\nProgram interrupted by user")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
