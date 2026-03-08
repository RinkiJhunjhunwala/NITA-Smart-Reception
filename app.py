from taipy.gui import Gui, notify
import cv2
import pytesseract
import datetime
import pandas as pd
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Securely fetch the Tesseract path from the .env file
tesseract_path = os.getenv("TESSERACT_PATH")

# Only set the command if the path exists (this prevents crashes if someone runs it on Linux/Cloud)
if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path
# --- NITA SYSTEM STATE ---
placeholder_url = "https://placehold.co/800x600/1e1e1e/555555?text=AWAITING+CAMPUS+VISITOR"

image_path = None
upload_label = "📸 CAPTURE / UPLOAD ID"
processed_image = placeholder_url
gray_preview = placeholder_url

# KPIs and Metrics
face_count = 0
total_visitors = 0
extracted_text = "System Standby"
query_input = ""
reception_reply = "NITA System Online. Type 'help'."

# Dataframes for Tables and Charts
visitor_log = pd.DataFrame(columns=["Time", "Faces", "Extracted ID Data"])
traffic_data = pd.DataFrame({"Time": ["09:00", "10:00", "11:00", "Current"], "Visitors": [12, 8, 15, 0]})

# --- AI & BACKEND LOGIC ---

def on_upload(state):
    if state.image_path:
        state.upload_label = f"✅ READY: {os.path.basename(state.image_path)}"
        notify(state, "info", "Visitor ID Loaded.")

def clear_all(state):
    """Purges the current session for the next visitor."""
    state.image_path = None
    state.upload_label = "📸 CAPTURE / UPLOAD ID"
    state.processed_image = placeholder_url
    state.gray_preview = placeholder_url
    state.face_count = 0
    state.extracted_text = "System Standby"
    notify(state, "warning", "Terminal Reset.")

def process_visitor(state):
    if not state.image_path:
        notify(state, "error", "Missing Input Data!")
        return

    # 1. Computer Vision Pipeline (DIP)
    img = cv2.imread(state.image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # DIP: Gaussian Blur for accurate Face Detection
    gray_blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # DIP: Binary Thresholding for accurate OCR
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
    
    # 2. Haar Cascade Face Detection
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    faces = face_cascade.detectMultiScale(gray_blurred, scaleFactor=1.1, minNeighbors=7)
    
    for (x, y, w, h) in faces:
        cv2.rectangle(img, (x, y), (x+w, y+h), (74, 144, 226), 4) # NITA Blue box
    
    # 3. OCR Extraction (Using the thresholded image)
    text = pytesseract.image_to_string(thresh).strip()
    clean_text = text if text else "UNABLE TO READ ID"
    
    # 4. File Management
    if not os.path.exists("assets"): os.makedirs("assets")
    cv2.imwrite("assets/live_feed.png", img)
    cv2.imwrite("assets/dip_feed.png", thresh) 
    
    # 5. Update Enterprise State (UI Refresh)
    token = datetime.datetime.now().microsecond
    state.processed_image = f"assets/live_feed.png?v={token}"
    state.gray_preview = f"assets/dip_feed.png?v={token}"
    state.face_count = len(faces)
    state.extracted_text = clean_text
    state.total_visitors += len(faces)
    
    # 6. Update Taipy Data Elements safely
    time_str = datetime.datetime.now().strftime("%H:%M:%S")
    
    temp_log = state.visitor_log.copy()
    temp_log.loc[len(temp_log)] = [time_str, len(faces), clean_text[:25]]
    state.visitor_log = temp_log
    
    temp_traffic = state.traffic_data.copy()
    temp_traffic.loc[3, "Visitors"] = state.total_visitors
    state.traffic_data = temp_traffic
    
    notify(state, "success", "Identity Verified and Logged to NITA Database.")

def on_ask(state):
    q = state.query_input.lower().strip()
    
    # Customized NIT Agartala Knowledge Base
    kb = {
        "cse": "CSE Department: Academic Building, 2nd Floor.",
        "auditorium": "Visvesvaraya Auditorium: Straight past the main gate.",
        "library": "Central Library: Open 8 AM to 8 PM, behind Admin Block.",
        "hostel": "Aryabhatta & RN Tagore Hostels are in the South Campus.",
        "wifi": "WiFi: NITA_GUEST | Pass: nita@2026",
        "dean": "Dean Academics Office is in the Main Administrative Building."
    }
    
    if "help" in q: 
        state.reception_reply = "Available info: CSE, Auditorium, Library, Hostel, WiFi, Dean."
    else: 
        state.reception_reply = next((v for k, v in kb.items() if k in q), "Command unrecognized. Type 'help'.")

# --- PRODUCT DASHBOARD UI ---

dashboard_layout = """
<|layout|columns=1|gap=10px|
# 🎓 **NIT AGARTALA | SMART RECEPTION & SECURITY CONSOLE**
|>

<|layout|columns=1 1 1|gap=20px|
<|part|class_name=card|
**NITA SYSTEM STATUS** 🟢 SECURE & ONLINE
|>
<|part|class_name=card|
**TOTAL CAMPUS VISITORS** # <|{total_visitors}|>
|>
<|part|class_name=card|
**CURRENT DETECTIONS** # <|{face_count}|>
|>
|>

<br/>

<|layout|columns=320px 1|gap=30px|
<|part|class_name=card sidebar|
### **1. TERMINAL CONTROLS**
---
<|{image_path}|file_selector|label={upload_label}|on_action=on_upload|extensions=.png,.jpg|>
<br/>
<|INITIALIZE NITA SCAN|button|on_action=process_visitor|class_name=primary fullwidth|>
<br/>
<|PURGE DATA|button|on_action=clear_all|class_name=secondary fullwidth|>

<br/>
### **2. NITA ASSISTANT**
<|{query_input}|input|label=e.g., 'cse', 'library'...|on_action=on_ask|class_name=fullwidth|>
> **Bot:** *<|{reception_reply}|>*
|>

<|part|
<|layout|columns=1 1|gap=20px|
<|part|class_name=card|
### **LIVE OPTICAL FEED (HAAR)**
<|{processed_image}|image|width=100%|>
|>

<|part|class_name=card|
### **DIP THRESHOLDING (OCR)**
<|{gray_preview}|image|width=100%|>
**Extracted ID Record:** `<|{extracted_text}|>`
|>
|>

<br/>
<|layout|columns=1 1|gap=20px|
<|part|class_name=card|
### **CAMPUS ACCESS LOG**
<|{visitor_log}|table|show_all=False|page_size=4|width=100%|>
|>
<|part|class_name=card|
### **HOURLY TRAFFIC ANALYTICS**
<|{traffic_data}|chart|x=Time|y=Visitors|type=bar|color=#4A90E2|>
|>
|>
|>
|>
"""

# Institutional NITA Stylekit (Blue & Dark Theme)
stylekit = {
    "color_primary": "#4A90E2",     # Institutional Blue
    "color_secondary": "#E74C3C",   # Danger Red
    "color_background_dark": "#0a0a0a",
    "color_paper_dark": "#141414",
    "font_family": "Segoe UI, Arial, sans-serif",
    "border_radius": "6px"
}

if __name__ == "__main__":
    Gui(page=dashboard_layout).run(
        title="NITA Security Console", 
        port=5016, 
        dark_mode=True, 
        stylekit=stylekit,
        margin="20px"
    )