import pandas as pd
from sklearn.ensemble import IsolationForest
import joblib

print("Loading AquaSense dual-sensor data...")
data = pd.read_csv('sensor_data.csv')

features = data[['inlet_flow', 'outlet_flow']]

print("Training the updated Isolation Forest...")
model = IsolationForest(contamination=0.05, random_state=42)
model.fit(features)

data['prediction'] = model.predict(features)
leaks_detected = (data['prediction'] == -1).sum()
normal_flow = (data['prediction'] == 1).sum()

print(f"\n--- Training Complete ---")
print(f"Normal Data Points: {normal_flow}")
print(f"Leaks Detected: {leaks_detected}")

joblib.dump(model, 'isolation_forest_model.pkl')
print("\nModel saved successfully as 'isolation_forest_model.pkl'")