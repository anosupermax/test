import requests

try:
    r = requests.get("https://www.youtube.com")
    print("Connected:", r.status_code)
except Exception as e:
    print("Error:", e)
