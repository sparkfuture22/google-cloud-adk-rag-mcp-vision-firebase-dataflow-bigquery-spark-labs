# Roman Numeral Converter Lab

This is a simple Flask application that converts integer numbers into Roman numerals.

## 🚀 Getting Started

### 1. Setup Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the App
```bash
python main.py
```
The app will be available at http://localhost:8080.

## 🧪 Running Tests

To run the full test suite (logic and web routes):
```bash
python3 -m unittest discover tests
```

To run only the core logic tests:
```bash
python3 -m unittest tests/test_calendar.py
```

## 🛠️ Features
- **Accurate Conversion**: Supports standard Roman numeral notation including subtractive pairs (e.g., 4 -> IV, 9 -> IX).
- **Web Interface**: Simple form-based interaction.
- **Input Validation**: Gracefully handles non-numeric strings and None values.

---
*Based on the Antigravity CLI and Gemini CLI labs.*
