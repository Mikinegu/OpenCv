import cv2
import numpy as np
import time
import os
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
from advanced_hand_detection import AdvancedHandDetection

class HandGestureTrainer:
    def __init__(self):
        self.hand_detector = AdvancedHandDetection()
        self.data_dir = "gesture_data"
        self.model_path = "hand_gesture_model.pkl"
        self.scaler_path = "hand_gesture_scaler.pkl"
        
        # Create data directory if it doesn't exist
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
        
        # Gesture classes
        self.gesture_classes = {
            'VOLUME_UP': 0,
            'VOLUME_DOWN': 1,
            'MUTE_TOGGLE': 2,
            'NO_GESTURE': 3
        }
        
        # Training data
        self.features = []
        self.labels = []
        
    def collect_training_data(self):
        """Collect training data by recording gestures"""
        print("Hand Gesture Training Data Collection")
        print("=====================================")
        print("This will help improve gesture recognition accuracy.")
        print("Follow the instructions to record different gestures.")
        print("\nPress 'q' to quit, 's' to save current data")
        
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        current_gesture = None
        recording = False
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame = cv2.flip(frame, 1)
            
            # Detect hand
            contour, mask = self.hand_detector.detect_hand_enhanced(frame)
            
            if contour is not None:
                # Extract features
                features = self.hand_detector.extract_hand_features(contour)
                
                if features is not None and recording:
                    # Record features for current gesture
                    self.features.append(features)
                    self.labels.append(self.gesture_classes[current_gesture])
                    frame_count += 1
                    
                    # Draw recording indicator
                    cv2.circle(frame, (50, 50), 20, (0, 0, 255), -1)
                    cv2.putText(frame, f"Recording: {current_gesture} ({frame_count})", 
                               (80, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            # Draw instructions
            cv2.putText(frame, "Press keys to record gestures:", (10, 400), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            cv2.putText(frame, "1: Volume Up, 2: Volume Down, 3: Mute, 4: No Gesture", (10, 420), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            cv2.putText(frame, "Space: Start/Stop recording, S: Save data, Q: Quit", (10, 440), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            # Show frame
            cv2.imshow('Gesture Training', frame)
            cv2.imshow('Training Mask', mask)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q'):
                break
            elif key == ord('1'):
                current_gesture = 'VOLUME_UP'
                print(f"Selected gesture: {current_gesture}")
            elif key == ord('2'):
                current_gesture = 'VOLUME_DOWN'
                print(f"Selected gesture: {current_gesture}")
            elif key == ord('3'):
                current_gesture = 'MUTE_TOGGLE'
                print(f"Selected gesture: {current_gesture}")
            elif key == ord('4'):
                current_gesture = 'NO_GESTURE'
                print(f"Selected gesture: {current_gesture}")
            elif key == ord(' '):  # Spacebar
                if current_gesture and not recording:
                    recording = True
                    frame_count = 0
                    print(f"Started recording {current_gesture}")
                elif recording:
                    recording = False
                    print(f"Stopped recording {current_gesture}. Collected {frame_count} samples.")
            elif key == ord('s'):
                self.save_training_data()
        
        cap.release()
        cv2.destroyAllWindows()
    
    def load_training_data(self):
        """Load existing training data"""
        data_file = os.path.join(self.data_dir, "training_data.npz")
        if os.path.exists(data_file):
            data = np.load(data_file)
            self.features = data['features'].tolist()
            self.labels = data['labels'].tolist()
            print(f"Loaded {len(self.features)} training samples")
            return True
        return False
    
    def save_training_data(self):
        """Save training data"""
        if not self.features:
            print("No training data to save")
            return
        
        data_file = os.path.join(self.data_dir, "training_data.npz")
        np.savez(data_file, 
                 features=np.array(self.features), 
                 labels=np.array(self.labels))
        print(f"Saved {len(self.features)} training samples to {data_file}")
    
    def train_model(self):
        """Train the machine learning model"""
        if not self.features:
            print("No training data available. Please collect data first.")
            return
        
        print(f"\nTraining model with {len(self.features)} samples...")
        
        # Convert to numpy arrays
        X = np.array(self.features)
        y = np.array(self.labels)
        
        # Split data into training and testing sets
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        # Scale features
        self.hand_detector.scaler.fit(X_train)
        X_train_scaled = self.hand_detector.scaler.transform(X_train)
        X_test_scaled = self.hand_detector.scaler.transform(X_test)
        
        # Train model
        self.hand_detector.classifier.fit(X_train_scaled, y_train)
        
        # Evaluate model
        y_pred = self.hand_detector.classifier.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)
        
        print(f"\nModel Training Results:")
        print(f"Training samples: {len(X_train)}")
        print(f"Testing samples: {len(X_test)}")
        print(f"Accuracy: {accuracy:.3f}")
        print("\nClassification Report:")
        print(classification_report(y_test, y_pred, 
                                  target_names=list(self.gesture_classes.keys())))
        
        # Save model and scaler
        joblib.dump(self.hand_detector.classifier, self.model_path)
        joblib.dump(self.hand_detector.scaler, self.scaler_path)
        print(f"\nModel saved to {self.model_path}")
        print(f"Scaler saved to {self.scaler_path}")
        
        return accuracy
    
    def generate_synthetic_data(self):
        """Generate synthetic training data for better model performance"""
        print("Generating synthetic training data...")
        
        # This is a simplified approach - in practice, you'd want more sophisticated augmentation
        base_features = [
            [5000, 300, 1.2, 0.8, 2, 1500, 320, 240],  # Volume up gesture
            [4800, 280, 1.1, 0.75, 3, 2000, 310, 250], # Volume down gesture
            [6000, 350, 1.3, 0.9, 4, 2500, 330, 230],  # Mute gesture
            [3000, 200, 0.8, 0.6, 1, 800, 300, 260]    # No gesture
        ]
        
        base_labels = [0, 1, 2, 3]  # Corresponding to gesture classes
        
        for i, (features, label) in enumerate(zip(base_features, base_labels)):
            # Generate variations
            for j in range(50):  # 50 variations per gesture
                # Add noise and variations
                noisy_features = []
                for feature in features:
                    if feature > 0:
                        # Add 10% noise
                        noise = np.random.normal(0, feature * 0.1)
                        noisy_features.append(max(0, feature + noise))
                    else:
                        noisy_features.append(feature)
                
                self.features.append(noisy_features)
                self.labels.append(label)
        
        print(f"Generated {len(self.features)} synthetic training samples")
    
    def run_training_pipeline(self):
        """Run the complete training pipeline"""
        print("Hand Gesture Model Training Pipeline")
        print("====================================")
        
        # Try to load existing data
        if not self.load_training_data():
            print("No existing training data found.")
            
            # Ask user if they want to generate synthetic data
            response = input("Would you like to generate synthetic training data? (y/n): ")
            if response.lower() == 'y':
                self.generate_synthetic_data()
            else:
                print("Please collect training data manually.")
                self.collect_training_data()
        
        # Train model
        if self.features:
            accuracy = self.train_model()
            
            if accuracy > 0.8:
                print(f"\n✅ Model trained successfully with {accuracy:.1%} accuracy!")
                print("You can now use the enhanced gesture recognition.")
            else:
                print(f"\n⚠️  Model accuracy is {accuracy:.1%}. Consider collecting more training data.")
        else:
            print("No training data available. Please collect data first.")

if __name__ == "__main__":
    trainer = HandGestureTrainer()
    trainer.run_training_pipeline()
