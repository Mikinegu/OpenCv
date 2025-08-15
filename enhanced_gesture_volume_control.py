import cv2
import numpy as np
import time
import subprocess
import platform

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
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # Initialize advanced hand detection
        self.hand_detector = AdvancedHandDetection()
        
        # Volume control variables
        self.current_volume = self.get_system_volume()
        self.volume_step = 5
        self.last_gesture_time = 0
        self.gesture_cooldown = 0.8  # Reduced cooldown for better responsiveness
        
        # Gesture tracking
        self.gesture_history = []
        self.max_gesture_history = 5
        
        # Performance tracking
        self.fps_counter = 0
        self.fps_start_time = time.time()
        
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
        """Set system volume (0-100)"""
        try:
            if platform.system() == "Windows":
                volume = max(0, min(100, volume))
                
                try:
                    # Use pycaw for volume control
                    devices = AudioUtilities.GetSpeakers()
                    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                    volume_interface = cast(interface, POINTER(IAudioEndpointVolume))
                    
                    # Set volume (0.0 to 1.0)
                    volume_interface.SetMasterVolumeLevelScalar(volume / 100.0, None)
                    print(f"Volume set to: {volume}%")
                    
                except Exception as e:
                    print(f"Error setting volume with pycaw: {e}")
                    # Fallback: try using PowerShell
                    try:
                        subprocess.run(['powershell', '-command', 
                                      f'(Get-WmiObject -Class MSFT_MixerVolumeLevel -Namespace root/standardcimv2).MasterVolume = {volume}'], 
                                      capture_output=True, check=True)
                        print(f"Volume set to: {volume}% (using PowerShell fallback)")
                    except Exception:
                        print(f"Volume would be set to: {volume}% (no volume control method available)")
                    
            else:
                print(f"Volume would be set to: {volume}%")
        except Exception as e:
            print(f"Error setting volume: {e}")
            print("Note: You may need to run as administrator for volume control")
    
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
            
            if gesture_confidence > 0.6:  # Require 60% confidence
                if gesture == "VOLUME_UP":
                    self.current_volume = min(100, self.current_volume + self.volume_step)
                    self.set_system_volume(self.current_volume)
                    print(f"Volume increased to: {self.current_volume}% (confidence: {gesture_confidence:.2f})")
                    
                elif gesture == "VOLUME_DOWN":
                    self.current_volume = max(0, self.current_volume - self.volume_step)
                    self.set_system_volume(self.current_volume)
                    print(f"Volume decreased to: {self.current_volume}% (confidence: {gesture_confidence:.2f})")
                    
                elif gesture == "MUTE_TOGGLE":
                    # Toggle mute (implement if needed)
                    print("Mute toggle gesture detected")
                
                self.last_gesture_time = current_time
                
                # Visual feedback
                self.show_gesture_feedback(gesture, gesture_confidence)
    
    def analyze_gesture_confidence(self, current_gesture, current_finger_count):
        """Analyze confidence of current gesture based on history"""
        if not self.gesture_history:
            return 0.0
        
        # Count how many times this gesture appeared recently
        recent_gestures = [g for g in self.gesture_history[-3:] if g['gesture'] == current_gesture]
        
        # Count how many times this finger count appeared recently
        recent_finger_counts = [g for g in self.gesture_history[-3:] if g['finger_count'] == current_finger_count]
        
        # Calculate confidence based on consistency
        gesture_consistency = len(recent_gestures) / min(3, len(self.gesture_history))
        finger_consistency = len(recent_finger_counts) / min(3, len(self.gesture_history))
        
        # Overall confidence
        confidence = (gesture_consistency + finger_consistency) / 2.0
        
        return confidence
    
    def show_gesture_feedback(self, gesture, confidence):
        """Show visual feedback for detected gesture"""
        # This could be enhanced with animations or sound effects
        pass
    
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
        """Draw user interface elements"""
        # Draw current volume
        cv2.putText(frame, f"Volume: {self.current_volume}%", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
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
        
        # Draw FPS
        if fps:
            cv2.putText(frame, f"FPS: {fps:.1f}", 
                       (10, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Draw instructions
        cv2.putText(frame, "1 finger UP = Volume + | 2 fingers DOWN = Volume - | 5 fingers = Mute", 
                   (10, 450), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Draw confidence bar if gesture detected
        if gesture and self.gesture_history:
            confidence = self.analyze_gesture_confidence(gesture, finger_count)
            bar_width = int(200 * confidence)
            cv2.rectangle(frame, (10, 470), (10 + bar_width, 485), (0, 255, 0), -1)
            cv2.rectangle(frame, (10, 470), (210, 485), (255, 255, 255), 2)
            cv2.putText(frame, f"Confidence: {confidence:.2f}", 
                       (220, 480), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    
    def run(self):
        """Main loop for enhanced gesture detection and volume control"""
        print("Enhanced Gesture Volume Control Started!")
        print("Features:")
        print("- Advanced finger counting with multiple algorithms")
        print("- Hand pose analysis and orientation detection")
        print("- Gesture confidence analysis")
        print("- Machine learning ready for future improvements")
        print("\nControls:")
        print("- 1 finger pointing UP → Increase volume")
        print("- 2 fingers pointing DOWN → Decrease volume")
        print("- 3 fingers → Increase volume (alternative)")
        print("- 4 fingers → Decrease volume (alternative)")
        print("- 5 fingers → Mute toggle")
        print("- Press 'q' to quit")
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("Failed to grab frame")
                break
            
            # Flip frame horizontally for more intuitive control
            frame = cv2.flip(frame, 1)
            
            # Detect hand using enhanced detection
            contour, mask = self.hand_detector.detect_hand_enhanced(frame)
            
            # Classify gesture
            try:
                gesture, finger_count, orientation = self.hand_detector.classify_gesture(contour, frame)
                
                # Process gesture
                if gesture:
                    self.process_gesture(gesture, finger_count, orientation)
            except Exception as e:
                print(f"Error in gesture classification: {e}")
                gesture, finger_count, orientation = None, None, None
            
            # Calculate FPS
            fps = self.calculate_fps()
            
            # Draw UI
            self.draw_ui(frame, gesture, finger_count, orientation, fps)
            
            # Show the frame
            cv2.imshow('Enhanced Gesture Volume Control', frame)
            
            # Show the mask for debugging
            cv2.imshow('Enhanced Hand Mask', mask)
            
            # Check for quit
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        self.cap.release()
        cv2.destroyAllWindows()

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
