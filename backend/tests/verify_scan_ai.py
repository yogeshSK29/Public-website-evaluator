import urllib.request
import json
import sys

def main():
    print("Sending scan request for https://www.w3.org/WAI/ ...")
    payload = json.dumps({"url": "https://www.w3.org/WAI/"}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/scan",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode())
            print("Scan completed successfully!")
            print(f"Scan ID: {data.get('id')}")
            print(f"Score: {data.get('score')}")
            print(f"Violations count: {len(data.get('violations', []))}")
            for idx, v in enumerate(data.get('violations', [])[:3]):
                rec = v.get("ai_recommendation")
                src = rec.get("source") if rec else "None"
                print(f"--- Violation {idx+1}: {v.get('rule_id')} ---")
                print(f"  Source: {src}")
                if rec:
                    print(f"  Note: {rec.get('note')}")
                    print(f"  Explanation: {rec.get('explanation')[:100]}")
                    print(f"  User Impact: {rec.get('user_impact')[:100]}")
                    print(f"  Suggested Solution: {rec.get('suggested_solution')[:100]}")
                    print(f"  Corrected Code: {rec.get('corrected_code')[:100]}")
                    print(f"  Verification Steps: {rec.get('verification_steps')[:100]}")
    except Exception as exc:
        print(f"Scan request failed: {type(exc).__name__}: {exc}")
        sys.exit(1)

if __name__ == "__main__":
    main()
