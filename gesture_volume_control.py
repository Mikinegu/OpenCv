import cv2
import numpy as np
import time
import subprocess
import platform

# Windows volume control
if platform.system() == "Windows":
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    except ImportError:
        print("pycaw not available, using fallback volume control")

class GestureVolumeControl:
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # Volume control variables
        self.current_volume = self.get_system_volume()
        self.volume_step = 5
        self.last_gesture_time = 0
        self.gesture_cooldown = 1.0  # seconds
        
        # Hand detection parameters
        self.lower_skin = np.array([0, 20, 70], dtype=np.uint8)
        self.upper_skin = np.array([20, 255, 255], dtype=np.uint8)
        
        # Gesture states
        self.prev_hand_center = None
        self.gesture_threshold = 50
        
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
                    return self.current_volume
            else:
                # For Linux/Mac, you might need different commands
                return self.current_volume
        except:
            return self.current_volume
    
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
                # For Linux/Mac, you might need different commands
                print(f"Volume would be set to: {volume}%")
        except Exception as e:
            print(f"Error setting volume: {e}")
            print("Note: You may need to run as administrator for volume control")
    
    def detect_hand(self, frame):
        """Detect hand using color segmentation"""
        # Convert to HSV color space
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Create mask for skin color
        mask = cv2.inRange(hsv, self.lower_skin, self.upper_skin)
        
        # Apply morphological operations to clean up the mask
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            # Find the largest contour (assumed to be the hand)
            largest_contour = max(contours, key=cv2.contourArea)
            
            if cv2.contourArea(largest_contour) > 3000:  # Minimum area threshold
                return largest_contour, mask
        
        return None, mask
    
    def count_fingers(self, contour, frame):
        """Count fingers and detect finger positions"""
        if contour is None:
            return 0, None
        
        # Get convex hull and defects
        hull = cv2.convexHull(contour, returnPoints=False)
        defects = cv2.convexityDefects(contour, hull) if len(hull) > 3 else None
        
        # Find the topmost point (fingertip)
        topmost = tuple(contour[contour[:, :, 1].argmin()][0])
        
        # Count fingers based on convexity defects
        finger_count = 0
        if defects is not None:
            for i in range(defects.shape[0]):
                s, e, f, d = defects[i][0]
                start = tuple(contour[s][0])
                end = tuple(contour[e][0])
                far = tuple(contour[f][0])
                
                # Calculate distances
                a = np.sqrt((end[0] - start[0])**2 + (end[1] - start[1])**2)
                b = np.sqrt((far[0] - start[0])**2 + (far[1] - start[1])**2)
                c = np.sqrt((end[0] - far[0])**2 + (end[1] - far[1])**2)
                
                # Calculate angle
                angle = np.arccos((b**2 + c**2 - a**2)/(2*b*c)) * 57
                
                # Filter defects based on angle
                if angle <= 90:
                    finger_count += 1
                    # Draw defect points
                    cv2.circle(frame, far, 3, [255, 0, 0], -1)
        
        # Add 1 for the base finger
        finger_count += 1
        
        # Draw fingertip
        cv2.circle(frame, topmost, 8, [0, 255, 0], -1)
        
        return finger_count, topmost
    
    def analyze_gesture(self, contour, frame):
        """Analyze hand gesture and return gesture type"""
        if contour is None:
            return None
        
        # Get bounding rectangle
        x, y, w, h = cv2.boundingRect(contour)
        
        # Calculate hand center
        hand_center = (x + w // 2, y + h // 2)
        
        # Count fingers
        finger_count, fingertip = self.count_fingers(contour, frame)
        
        # Analyze gesture based on finger count and position
        gesture = None
        
        # Volume up: 1 finger pointing up
        if finger_count == 1 and fingertip:
            # Check if finger is pointing upward (fingertip is above hand center)
            if fingertip[1] < hand_center[1] - 20:
                gesture = "VOLUME_UP"
        
        # Volume down: 2 fingers pointing down
        elif finger_count == 2 and fingertip:
            # Check if fingers are pointing downward
            if fingertip[1] > hand_center[1] + 20:
                gesture = "VOLUME_DOWN"
        
        # Alternative: 3 fingers for volume up, 4 fingers for volume down
        elif finger_count == 3:
            gesture = "VOLUME_UP"
        elif finger_count == 4:
            gesture = "VOLUME_DOWN"
        
        # Draw hand bounding box and center
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.circle(frame, hand_center, 5, (0, 0, 255), -1)
        
        # Display finger count
        cv2.putText(frame, f"Fingers: {finger_count}", 
                   (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return gesture
    
    def process_gesture(self, gesture):
        """Process detected gesture and control volume"""
        current_time = time.time()
        
        if gesture and (current_time - self.last_gesture_time) > self.gesture_cooldown:
            if gesture == "VOLUME_UP":
                self.current_volume = min(100, self.current_volume + self.volume_step)
                self.set_system_volume(self.current_volume)
                print(f"Volume increased to: {self.current_volume}%")
            elif gesture == "VOLUME_DOWN":
                self.current_volume = max(0, self.current_volume - self.volume_step)
                self.set_system_volume(self.current_volume)
                print(f"Volume decreased to: {self.current_volume}%")
            
            self.last_gesture_time = current_time
    
    def run(self):
        """Main loop for gesture detection and volume control"""
        print("Gesture Volume Control Started!")
        print("Show 1 finger pointing UP to increase volume")
        print("Show 2 fingers pointing DOWN to decrease volume")
        print("Or use 3 fingers for volume up, 4 fingers for volume down")
        print("Press 'q' to quit")
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("Failed to grab frame")
                break
            
            # Flip frame horizontally for more intuitive control
            frame = cv2.flip(frame, 1)
            
            # Detect hand
            contour, mask = self.detect_hand(frame)
            
            # Analyze gesture
            gesture = self.analyze_gesture(contour, frame)
            
            # Process gesture
            self.process_gesture(gesture)
            
            # Display current volume
            cv2.putText(frame, f"Volume: {self.current_volume}%", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Display gesture info
            if gesture:
                cv2.putText(frame, f"Gesture: {gesture}", 
                           (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            
            # Display instructions
            cv2.putText(frame, "1 finger UP = Volume + | 2 fingers DOWN = Volume -", 
                       (10, 450), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            # Show the frame
            cv2.imshow('Gesture Volume Control', frame)
            
            # Show the mask for debugging
            cv2.imshow('Hand Mask', mask)
            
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
        controller = GestureVolumeControl()
        controller.run()
    except KeyboardInterrupt:
        print("\nProgram interrupted by user")
    except Exception as e:
        print(f"Error: {e}")
