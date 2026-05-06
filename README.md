# AI Agent - Cattle Comfort Alert System

## 1. Project Title
AI Agent - Cattle Comfort Alert System

## 2. Short Project Overview
This project is a Python desktop application for monitoring cattle comfort conditions using a wired ESP32 sensor setup. It displays live environmental readings in a Tkinter dashboard, calculates Temperature-Humidity Index (THI), predicts comfort status with a trained machine learning model, gives visual and voice alerts, and allows CSV data export for record keeping.

## 3. Purpose of the Project
The purpose of this project is to support cattle welfare monitoring by combining environmental sensing, simple artificial intelligence, and a beginner-friendly graphical user interface. It is designed as a graduate class project that demonstrates how real-time monitoring, alert logic, and machine learning can be used together in an agricultural application.

## 4. Key Features
- Tkinter desktop GUI with light and dark themes
- Wired ESP32 serial communication over USB
- Real-time temperature, humidity, CO2, and THI display
- Embedded matplotlib live graph
- Demo Mode for presentation without hardware
- Open-Meteo weather integration for demo temperature and humidity
- Machine learning comfort prediction using `scikit-learn` and `joblib`
- Rule-based safety alerts for temperature, humidity, CO2, and THI
- Offline voice alerts using `pyttsx3`
- CSV export of recorded monitoring data

## 5. Hardware Used
- ESP32 microcontroller
- DHT22 temperature and humidity sensor
- CO2 / MH-Z19B sensor
- Breadboard
- Jumper wires
- USB cable
- Resistor
- Laptop or desktop computer

Note:
The project submission context mentions an MH-Z19B CO2 sensor. However, the existing `circuit_diagram.svg` currently labels an MQ-135-style CO2/air-quality module. Review the final hardware wording and diagram label before final public submission if you want them to match exactly.

## 6. Software and Libraries Used
### Core software
- Python
- Tkinter
- VS Code or Anaconda environment

### Python libraries used by the project
- `matplotlib`
- `pyserial`
- `pyttsx3`
- `joblib`
- `scikit-learn`

### Standard library modules used
- `tkinter`
- `threading`
- `ctypes`
- `re`
- `random`
- `math`
- `json`
- `csv`
- `os`
- `warnings`
- `urllib.request`
- `urllib.parse`
- `collections`
- `datetime`
- `pathlib`
- `time`

## 7. Project Modes
### Demo Mode
Demo Mode is used for classroom presentation when the physical ESP32 hardware is not connected. The application can fetch real outdoor weather data from Open-Meteo for a chosen location and combine that with simulated CO2 values so the dashboard, graph, AI pipeline, alerts, and CSV logging can still be demonstrated.

### Real-Time Monitoring and Prediction Mode
Real-Time Monitoring and Prediction Mode uses the wired ESP32 serial connection to receive live sensor readings. The application processes temperature, humidity, and CO2 values, calculates THI, updates the live graph, applies rule-based safety logic, predicts comfort status with the saved machine learning model, and speaks alerts when voice is enabled.

## 8. File Structure
```text
AI_Agent_Cattle_Comfort_Submission/
|-- main.py
|-- requirements.txt
|-- README.md
|-- .gitignore
|-- cattle_comfort_decision_tree.joblib
|-- ml_training_data_sample.csv
|-- circuit_diagram.jpg
|-- circuit_diagram.svg
|-- ml_pipeline/
|   |-- prepare_ml_dataset.py
|   |-- train_model.py
|-- project_book_output/
|-- project_report_output/
```

## 9. How to Run the Project
1. Open a terminal in the project folder.
2. Create or activate your Python or Conda environment.
3. Install the required packages:

```bash
pip install -r requirements.txt
```

4. Make sure the trained model file is present in the project root:
   `cattle_comfort_decision_tree.joblib`
5. Run the application:

```bash
python main.py
```

6. When the application starts, you can:
   - use Demo Mode for presentation
   - connect the ESP32 for live monitoring
   - save recorded data to CSV

## 10. How to Connect ESP32
1. Connect the ESP32 to the computer using a USB cable.
2. Make sure the DHT22 and CO2 / MH-Z19B sensor are connected to the ESP32 hardware setup.
3. Open the application.
4. Click `Refresh Ports` to detect available COM ports.
5. Select the correct ESP32 COM port from the dropdown.
6. Click `Connect`.
7. Confirm that live readings begin updating on the dashboard.

Notes:
- The current Python application uses serial communication at `9600` baud.
- The serial parser expects temperature, humidity, and CO2 values from the ESP32.
- Example simple serial format supported by the app:
  `25.5,65,800`

## 11. Notes About Model File and CSV
- `cattle_comfort_decision_tree.joblib` is the saved Decision Tree model used for comfort prediction.
- `ml_training_data_sample.csv` is the sample dataset used for training and demonstration.
- The GUI loads the model from the same folder as `main.py`.
- If `scikit-learn` or `joblib` is missing, the application still opens, but ML prediction will show as unavailable.
- CSV export is available from the GUI through the `Save CSV` button.

## 12. Screenshots / Diagram Placeholders
Add the following items here before final GitHub submission if available:
- Screenshot: GUI in light mode
- Screenshot: GUI in dark mode
- Screenshot: Demo Mode running
- Screenshot: Real-Time Monitoring Mode running
- Circuit diagram image

Suggested filenames:
- `gui_light_mode.png`
- `gui_dark_mode.png`
- `demo_mode_screen.png`
- `live_mode_screen.png`
- `circuit_diagram.jpg`

## 13. Graduate Class Submission Note
This repository is prepared as a graduate class final project submission. The focus of the project is educational demonstration of AI-assisted livestock environment monitoring using a wired ESP32 setup, a Tkinter-based GUI, a live graph, rule-based alerts, and a machine learning comfort prediction model.

## 14. Author
Author: [Your Name Here]

If you want, replace the placeholder above with your full name before final submission.
