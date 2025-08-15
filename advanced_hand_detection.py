import cv2
import numpy as np
import time
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib
import os

class AdvancedHandDetection:
    def __init__(self):
        # Enhanced skin detection parameters
        self.lower_skin = np.array([0, 20, 70], dtype=np.uint8)
        self.upper_skin = np.array([20, 255, 255], dtype=np.uint8)
        
        # Alternative skin detection ranges for different lighting
        self.skin_ranges = [
            (np.array([0, 20, 70], dtype=np.uint8), np.array([20, 255, 255], dtype=np.uint8)),
            (np.array([0, 30, 60], dtype=np.uint8), np.array([20, 255, 255], dtype=np.uint8)),
            (np.array([0, 10, 80], dtype=np.uint8), np.array([25, 255, 255], dtype=np.uint8))
        ]
        
        # Machine learning model for gesture classification
        self.classifier = None
        self.scaler = StandardScaler()
        self.model_path = "hand_gesture_model.pkl"
        self.scaler_path = "hand_gesture_scaler.pkl"
        
        # Load or initialize the model
        self.initialize_model()
        
        # Hand tracking
        self.prev_hand_center = None
        self.hand_history = []
        self.max_history = 10
        
    def initialize_model(self):
        """Initialize or load the machine learning model"""
        if os.path.exists(self.model_path) and os.path.exists(self.scaler_path):
            try:
                self.classifier = joblib.load(self.model_path)
                self.scaler = joblib.load(self.scaler_path)
                print("Loaded pre-trained hand gesture model")
            except:
                print("Error loading model, creating new one")
                self.create_new_model()
        else:
            self.create_new_model()
    
    def create_new_model(self):
        """Create a new machine learning model"""
        print("Creating new hand gesture model...")
        self.classifier = RandomForestClassifier(n_estimators=100, random_state=42)
        # For now, we'll use the geometric approach, but the model is ready for training
        
    def extract_hand_features(self, contour):
        """Extract features from hand contour for machine learning"""
        if contour is None:
            return None
        
        features = []
        
        # Basic geometric features
        area = cv2.contourArea(contour)
        perimeter = cv2.arcLength(contour, True)
        features.append(area)
        features.append(perimeter)
        
        # Aspect ratio
        x, y, w, h = cv2.boundingRect(contour)
        aspect_ratio = w / float(h) if h > 0 else 0
        features.append(aspect_ratio)
        
        # Convexity features
        hull = cv2.convexHull(contour, returnPoints=False)
        hull_area = cv2.contourArea(contour)
        solidity = float(area) / hull_area if hull_area > 0 else 0
        features.append(solidity)
        
        # Finger-like protrusions
        defects = cv2.convexityDefects(contour, hull) if len(hull) > 3 else None
        if defects is not None:
            defect_count = 0
            total_defect_depth = 0
            for i in range(defects.shape[0]):
                s, e, f, d = defects[i][0]
                start = tuple(contour[s][0])
                end = tuple(contour[e][0])
                far = tuple(contour[f][0])
                
                # Calculate defect depth
                a = np.sqrt((end[0] - start[0])**2 + (end[1] - start[1])**2)
                b = np.sqrt((far[0] - start[0])**2 + (far[1] - start[1])**2)
                c = np.sqrt((end[0] - far[0])**2 + (end[1] - far[1])**2)
                
                if b > 0 and c > 0:
                    angle = np.arccos((b**2 + c**2 - a**2)/(2*b*c)) * 57
                    if angle <= 90:
                        defect_count += 1
                        total_defect_depth += d
            
            features.append(defect_count)
            features.append(total_defect_depth / 1000.0 if defect_count > 0 else 0)
        else:
            features.extend([0, 0])
        
        # Shape moments
        moments = cv2.moments(contour)
        if moments['m00'] != 0:
            cx = int(moments['m10']/moments['m00'])
            cy = int(moments['m01']/moments['m00'])
            features.append(cx)
            features.append(cy)
        else:
            features.extend([0, 0])
        
        return np.array(features)
    
    def enhanced_finger_counting(self, contour, frame):
        """Enhanced finger counting using multiple algorithms"""
        if contour is None:
            return 0, None, None
        
        # Method 1: Convexity defects (improved)
        finger_count_1, defects_info = self.count_fingers_convexity(contour, frame)
        
        # Method 2: Contour analysis
        finger_count_2, peaks_info = self.count_fingers_contour_analysis(contour, frame)
        
        # Method 3: Distance transform
        finger_count_3, distance_info = self.count_fingers_distance_transform(contour, frame)
        
        # Combine results using voting
        counts = [finger_count_1, finger_count_2, finger_count_3]
        # Remove outliers (counts that are too different from others)
        counts = [c for c in counts if c > 0]
        if len(counts) >= 2:
            # Use median for more robust counting
            finger_count = int(np.median(counts))
        else:
            finger_count = finger_count_1 if finger_count_1 > 0 else 1
        
        # Find the topmost point (fingertip)
        topmost = tuple(contour[contour[:, :, 1].argmin()][0])
        
        return finger_count, topmost, defects_info
    
    def count_fingers_convexity(self, contour, frame):
        """Count fingers using improved convexity defects analysis"""
        hull = cv2.convexHull(contour, returnPoints=False)
        defects = cv2.convexityDefects(contour, hull) if len(hull) > 3 else None
        
        finger_count = 0
        defects_info = []
        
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
                if b > 0 and c > 0:
                    angle = np.arccos((b**2 + c**2 - a**2)/(2*b*c)) * 57
                    
                    # Improved filtering criteria
                    if angle <= 90 and d > 1000:  # Minimum defect depth
                        finger_count += 1
                        defects_info.append({
                            'start': start, 'end': end, 'far': far, 'depth': d, 'angle': angle
                        })
                        # Draw defect points
                        cv2.circle(frame, far, 3, [255, 0, 0], -1)
        
        # Add 1 for the base finger
        finger_count += 1
        
        return finger_count, defects_info
    
    def count_fingers_contour_analysis(self, contour, frame):
        """Count fingers using contour peak analysis"""
        # Find the topmost points (potential fingertips)
        contour_array = contour.reshape(-1, 2)
        y_coords = contour_array[:, 1]
        
        # Find local maxima (peaks)
        peaks = []
        window_size = 20
        
        for i in range(window_size, len(y_coords) - window_size):
            if all(y_coords[i] <= y_coords[i-j] for j in range(1, window_size+1)) and \
               all(y_coords[i] <= y_coords[i+j] for j in range(1, window_size+1)):
                peaks.append(i)
        
        # Filter peaks based on height and distance
        filtered_peaks = []
        for peak_idx in peaks:
            peak_y = y_coords[peak_idx]
            # Check if this peak is significantly higher than surrounding area
            surrounding_avg = np.mean(y_coords[max(0, peak_idx-30):min(len(y_coords), peak_idx+30)])
            if peak_y < surrounding_avg - 15:  # Peak should be at least 15 pixels higher
                filtered_peaks.append(peak_idx)
        
        # Count fingers based on peaks
        finger_count = len(filtered_peaks)
        
        # Draw peaks
        for peak_idx in filtered_peaks:
            peak_point = tuple(contour_array[peak_idx])
            cv2.circle(frame, peak_point, 5, [0, 255, 255], -1)
        
        return finger_count, filtered_peaks
    
    def count_fingers_distance_transform(self, contour, frame):
        """Count fingers using distance transform analysis"""
        # Create a mask from the contour
        mask = np.zeros(frame.shape[:2], dtype=np.uint8)
        cv2.fillPoly(mask, [contour], 255)
        
        # Apply distance transform
        dist_transform = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
        
        # Find local maxima in distance transform
        kernel_size = 15
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        local_max = cv2.dilate(dist_transform, kernel)
        
        # Find peaks
        peaks = np.where((dist_transform == local_max) & (dist_transform > 20))
        peak_count = len(peaks[0])
        
        # Draw peaks
        for y, x in zip(peaks[0], peaks[1]):
            cv2.circle(frame, (x, y), 3, [255, 255, 0], -1)
        
        return peak_count, peaks
    
    def detect_hand_enhanced(self, frame):
        """Enhanced hand detection using multiple skin detection ranges"""
        best_contour = None
        best_mask = None
        best_score = 0
        
        for lower_skin, upper_skin in self.skin_ranges:
            # Convert to HSV color space
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            
            # Create mask for skin color
            mask = cv2.inRange(hsv, lower_skin, upper_skin)
            
            # Apply morphological operations
            kernel = np.ones((5, 5), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            
            # Find contours
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # Find the best contour based on area and shape
                for contour in contours:
                    area = cv2.contourArea(contour)
                    if area > 3000:  # Minimum area threshold
                        # Calculate contour score based on area and perimeter ratio
                        perimeter = cv2.arcLength(contour, True)
                        if perimeter > 0:
                            score = area / (perimeter * perimeter)  # Higher score for more compact shapes
                            if score > best_score:
                                best_score = score
                                best_contour = contour
                                best_mask = mask
        
        return best_contour, best_mask
    
    def analyze_hand_pose(self, contour, frame):
        """Analyze hand pose and orientation"""
        if contour is None:
            return None, None
        
        # Get bounding rectangle
        x, y, w, h = cv2.boundingRect(contour)
        
        # Calculate hand center
        hand_center = (x + w // 2, y + h // 2)
        
        # Calculate hand orientation
        if len(contour) >= 5:
            # Fit ellipse to contour
            ellipse = cv2.fitEllipse(contour)
            angle = ellipse[2]  # Rotation angle
            
            # Determine if hand is pointing up/down/left/right
            if -45 <= angle <= 45:
                orientation = "RIGHT"
            elif 45 < angle <= 135:
                orientation = "DOWN"
            elif 135 < angle <= 225:
                orientation = "LEFT"
            else:
                orientation = "UP"
        else:
            orientation = "UNKNOWN"
        
        # Track hand movement
        if self.prev_hand_center is not None:
            movement = np.sqrt((hand_center[0] - self.prev_hand_center[0])**2 + 
                             (hand_center[1] - self.prev_hand_center[1])**2)
            
            # Add to history
            self.hand_history.append({
                'center': hand_center,
                'orientation': orientation,
                'movement': movement,
                'timestamp': time.time()
            })
            
            # Keep only recent history
            if len(self.hand_history) > self.max_history:
                self.hand_history.pop(0)
        
        self.prev_hand_center = hand_center
        
        return hand_center, orientation
    
    def classify_gesture(self, contour, frame):
        """Classify gesture using machine learning and geometric features"""
        if contour is None:
            return None, None, None
        
        # Extract features
        features = self.extract_hand_features(contour)
        if features is None:
            return None, None, None
        
        # Get geometric analysis
        finger_count, fingertip, defects_info = self.enhanced_finger_counting(contour, frame)
        hand_center, orientation = self.analyze_hand_pose(contour, frame)
        
        # Determine gesture based on finger count and orientation
        gesture = None
        
        if finger_count == 1:
            if fingertip and hand_center:
                # Check if finger is pointing upward
                if fingertip[1] < hand_center[1] - 30:
                    gesture = "VOLUME_UP"
        elif finger_count == 2:
            if fingertip and hand_center:
                # Check if fingers are pointing downward
                if fingertip[1] > hand_center[1] + 30:
                    gesture = "VOLUME_DOWN"
        elif finger_count == 3:
            gesture = "VOLUME_UP"
        elif finger_count == 4:
            gesture = "VOLUME_DOWN"
        elif finger_count == 5:
            # Open palm - could be used for mute/unmute
            gesture = "MUTE_TOGGLE"
        
        # Draw analysis information
        if hand_center:
            cv2.circle(frame, hand_center, 8, (0, 0, 255), -1)
            cv2.putText(frame, f"Orientation: {orientation}", 
                       (hand_center[0] + 20, hand_center[1]), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        if fingertip:
            cv2.circle(frame, fingertip, 10, (0, 255, 0), -1)
        
        # Display finger count
        if hand_center:
            cv2.putText(frame, f"Fingers: {finger_count}", 
                       (hand_center[0] - 50, hand_center[1] - 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return gesture, finger_count, orientation

# Example usage and testing
if __name__ == "__main__":
    # Test the advanced hand detection
    detector = AdvancedHandDetection()
    print("Advanced Hand Detection initialized successfully!")
    print("Features:")
    print("- Enhanced finger counting with multiple algorithms")
    print("- Hand pose analysis and orientation detection")
    print("- Machine learning ready for gesture classification")
    print("- Robust skin detection for different lighting conditions")
