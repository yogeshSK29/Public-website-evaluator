import os

env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if not os.path.exists(env_path):
    print("NO_ENV_FILE")
    exit(0)

with open(env_path, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line.startswith("GEMINI_API_KEY"):
            _, _, val = line.partition("=")
            val = val.strip().strip('"').strip("'")
            is_present = bool(val)
            is_placeholder = (val == "your-gemini-api-key-here")
            print(f"GEMINI_API_KEY: configured={is_present}, length={len(val)}, is_placeholder={is_placeholder}")
        elif line.startswith("GEMINI_MODEL"):
            _, _, val = line.partition("=")
            val = val.strip().strip('"').strip("'")
            print(f"GEMINI_MODEL: {val}")
