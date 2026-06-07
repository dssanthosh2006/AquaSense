import pandas as pd
import numpy as np
from datetime import datetime, timedelta

print("Generating AquaSense dual-sensor data...")

timestamps = [datetime.now() - timedelta(minutes=x) for x in range(1000)]

inlet_flows = np.random.normal(loc=15.0, scale=0.5, size=1000) 
outlet_flows = inlet_flows - np.random.normal(loc=0.1, scale=0.05, size=1000) 

df = pd.DataFrame({
    'timestamp': timestamps, 
    'inlet_flow': np.round(inlet_flows, 2), 
    'outlet_flow': np.round(outlet_flows, 2)
})

anomaly_indices = np.random.choice(df.index, size=50, replace=False)

df.loc[anomaly_indices, 'outlet_flow'] = np.round(np.random.uniform(2.0, 8.0, size=50), 2)

df.to_csv('sensor_data.csv', index=False)
print("Success! 'sensor_data.csv' has been created with perfect volumetric differentials.")