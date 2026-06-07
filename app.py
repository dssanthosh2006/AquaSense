from flask import Flask, render_template, jsonify, request
import joblib
import pandas as pd
import numpy as np
from datetime import datetime
import os
import csv
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)

# ==========================================
# EMAIL CONFIGURATION (UPDATE THESE!)
# ==========================================
SENDER_EMAIL = "dssanthosh2006@gmail.com"
APP_PASSWORD = "cvzz dmzj gcbb njjj"
RECEIVER_EMAIL = "brutalogontop@gmail.com"

# Load ML Model (if exists)
try:
    model = joblib.load('isolation_forest_model.pkl')
except:
    model = None

LOG_FILE = 'leak_logs.csv'

# Initialize CSV Headers exactly as expected by logs.html
if not os.path.exists(LOG_FILE):
    with open(LOG_FILE, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Timestamp', 'Location', 'Inlet_Flow', 'Outlet_Flow', 'Severity', 'Status'])

# ==========================================
# MEMORY BANK FOR ESP32 HARDWARE DATA
# ==========================================
device_state = {
    'last_seen': None,
    'inlet': 0.0,
    'outlet': 0.0,
    'leak_active': False  # Prevents CSV & Email Spam
}

def send_leak_email(inlet, outlet, severity, location):
    """Sends an emergency email when a leak is detected."""
    try:
        diff = round(abs(inlet - outlet), 2)
        msg = MIMEText(f"🚨 URGENT ALARM: {severity} 🚨\n\n"
                       f"Location: {location}\n"
                       f"Inlet Flow: {inlet} L/min\n"
                       f"Outlet Flow: {outlet} L/min\n"
                       f"Lost Flow: {diff} L/min\n\n"
                       f"Please check the AquaSense Dashboard and Incident Reports immediately.")
        
        msg['Subject'] = f'AquaSense Alert: {severity} Detected!'
        msg['From'] = SENDER_EMAIL
        msg['To'] = RECEIVER_EMAIL

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, APP_PASSWORD)
            server.send_message(msg)
        print(f"📧 Alert email sent successfully to {RECEIVER_EMAIL}.")
    except Exception as e:
        print(f"❌ Failed to send email: {e}")

# HTML Routes
@app.route('/')
def index():
    return render_template('login.html')

@app.route('/forgot')
def forgot():
    return render_template('forgot.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/reports')
def reports():
    return render_template('reports.html')

# ==========================================
# API: FETCH LOGS FOR REPORTS PAGE
# ==========================================
@app.route('/api/logs')
def get_logs():
    if os.path.exists(LOG_FILE):
        df = pd.read_csv(LOG_FILE)
        return df.to_json(orient='records')
    return jsonify([])

# ==========================================
# API: ACKNOWLEDGE A LEAK FROM DASHBOARD
# ==========================================
@app.route('/api/acknowledge', methods=['POST'])
def acknowledge_alert():
    data = request.get_json()
    if os.path.exists(LOG_FILE):
        df = pd.read_csv(LOG_FILE)
        df.loc[df['Location'] == data.get('location'), 'Status'] = 'Acknowledged'
        df.to_csv(LOG_FILE, index=False)
    return jsonify({"success": True})

# ==========================================
# DASHBOARD ROUTE (LIVE STATUS)
# ==========================================
@app.route('/api/data')
def get_live_data():
    global device_state
    
    # 1. CHECK THE "HEARTBEAT"
    is_offline = True
    if device_state['last_seen'] is not None:
        seconds_since_last_ping = (datetime.now() - device_state['last_seen']).total_seconds()
        if seconds_since_last_ping <= 10:
            is_offline = False

    # 2. IF OFFLINE: SHUT DOWN THE DASHBOARD
    if is_offline:
        return jsonify({
            'timestamp': datetime.now().strftime("%I:%M:%S %p"),
            'flow_rate': 0.0, 
            'inlet': 0.0,
            'outlet': 0.0,
            'status': 0,
            'severity': "DEVICE OFFLINE",
            'location': "System Disconnected"
        })

    # 3. IF ONLINE: PASS DATA TO DASHBOARD
    inlet_flow = device_state['inlet']
    outlet_flow = device_state['outlet']
    
    status = 1
    severity = "Normal Flow"
    location = "Zone 1 (Main Pipe)"
        
    if model:
        df = pd.DataFrame({'inlet_flow': [inlet_flow], 'outlet_flow': [outlet_flow]})
        status = int(model.predict(df)[0])
    else:
        # DEMO FALLBACK
        if abs(inlet_flow - outlet_flow) > 3.0:
            status = -1
            
    if status == -1:
        if abs(inlet_flow - outlet_flow) > 3.0:
            severity = "CRITICAL Flow Loss"
        else:
            severity = "Major Flow Anomaly"

    return jsonify({
        'timestamp': datetime.now().strftime("%I:%M:%S %p"),
        'flow_rate': inlet_flow, 
        'inlet': inlet_flow,
        'outlet': outlet_flow,
        'status': status,
        'severity': severity,
        'location': location
    })

# ==========================================
# TELEMETRY ROUTE (CATCHES ESP32 DATA & SAVES TO LOGS)
# ==========================================
@app.route('/api/telemetry', methods=['POST'])
def receive_telemetry():
    global device_state
    
    data = request.get_json()
    inlet_flow = data.get('inlet', 0.0)
    outlet_flow = data.get('outlet', 0.0)
    
    # Update Memory
    device_state['inlet'] = inlet_flow
    device_state['outlet'] = outlet_flow
    device_state['last_seen'] = datetime.now()
    
    location = "Zone 1 (Main Pipe)"
    status = 1
    
    # Check for anomaly directly as data arrives
    if model:
        df = pd.DataFrame({'inlet_flow': [inlet_flow], 'outlet_flow': [outlet_flow]})
        status = int(model.predict(df)[0])
    else:
        if abs(inlet_flow - outlet_flow) > 3.0:
            status = -1
            
    # LOGGING AND EMAIL ALERT LOGIC
    if status == -1:
        # Only log and email if a leak wasn't already active (prevents spam)
        if not device_state['leak_active']:
            if abs(inlet_flow - outlet_flow) > 3.0:
                severity = "CRITICAL Flow Loss"
            else:
                severity = "Major Flow Anomaly"
                
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Write to CSV
            with open(LOG_FILE, mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([timestamp, location, inlet_flow, outlet_flow, severity, 'Unacknowledged'])
            
            print(f"\n[!] RECORDED TO CSV: {severity} in {location}")
            
            # Send Email Alert!
            send_leak_email(inlet_flow, outlet_flow, severity, location)
            
            device_state['leak_active'] = True
            
    else:
        # Reset the lock when flow goes back to normal
        device_state['leak_active'] = False
        
    print(f"🌊 HARDWARE DATA CAUGHT! Inlet: {inlet_flow} | Outlet: {outlet_flow}")
    
    return jsonify({"status": "success"}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)