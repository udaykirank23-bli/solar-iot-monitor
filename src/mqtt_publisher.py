import paho.mqtt.client as mqtt
import ssl
import json
import time
import pandas as pd

# AWS IoT Configuration
ENDPOINT = "aa3tk9fu9oxdt-ats.iot.ap-south-1.amazonaws.com"
PORT = 8883
TOPIC = "solar/inverter/telemetry"
CLIENT_ID = "inverter-publisher"

# Certificate paths
CERTS_DIR = "src/certs/"
CA_FILE = CERTS_DIR + "AmazonRootCA1.pem"
CERT_FILE = CERTS_DIR + "certificate.pem.crt"
KEY_FILE = CERTS_DIR + "private.pem.key"

# Load real Growatt data
df = pd.read_csv("data/real_processed_data.csv")
df['Time'] = pd.to_datetime(df['Time'])

print(f"Loaded {len(df)} real Growatt readings")

# MQTT callbacks
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Connected to AWS IoT Core!")
    else:
        print(f"Connection failed with code {rc}")

def on_publish(client, userdata, mid):
    print(f"Message published successfully")

# Setup MQTT client
client = mqtt.Client(client_id=CLIENT_ID)
client.on_connect = on_connect
client.on_publish = on_publish

# Setup SSL
client.tls_set(
    ca_certs=CA_FILE,
    certfile=CERT_FILE,
    keyfile=KEY_FILE,
    tls_version=ssl.PROTOCOL_TLSv1_2
)

# Connect
client.connect(ENDPOINT, PORT, keepalive=60)
client.loop_start()

time.sleep(2)

# Publish rows one by one
print(f"Publishing {len(df)} real Growatt readings to AWS IoT Core...")
for i, row in df.iterrows():
    payload = {
        "timestamp": str(row['Time']),
        "inverter_id": "5025KMTV256W0044",
        "plant": "25kWp GK Ramaiah",
        "v_mppt1": float(row['V_MPPT1']),
        "v_mppt2": float(row['V_MPPT2']),
        "i_mppt1": float(row['I_MPPT1']),
        "i_mppt2": float(row['I_MPPT2']),
        "power_w": float(row['Power_W']),
        "temperature": float(row['Temperature']),
        "v_imbalance": float(row['V_imbalance_12']),
        "i_imbalance": float(row['I_imbalance_12']),
        "anomaly": int(row['ANOMALY']),
        "fault_type": str(row['FAULT_TYPE'])
    }
    
    client.publish(TOPIC, json.dumps(payload), qos=1)
    print(f"Row {i+1}: {payload['timestamp']} | Fault: {payload['fault_type']}")
    time.sleep(0.3)

client.loop_stop()
client.disconnect()
print("Done!")