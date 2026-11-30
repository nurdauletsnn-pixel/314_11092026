"""python generate_submission_token.py <STUDENT_ID> '<STUDENT_NAME>'  -> device-bound HMAC-SHA256 token."""
import sys, hmac, hashlib, json, subprocess
from lab_kernels import gpu_env

sid = sys.argv[1] if len(sys.argv) > 1 else "230103358"
name = sys.argv[2] if len(sys.argv) > 2 else "Nurdaulet Serketay"
dev = gpu_env.device_info()
r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q"], capture_output=True, text=True)
summary = r.stdout.strip().splitlines()[-1]
msg = f"{sid}|{name}|{dev['name']}|{summary}".encode()
token = hmac.new(sid.encode(), msg, hashlib.sha256).hexdigest()[:32].upper()
out = {"student_id": sid, "name": name, "device": dev["name"], "simulated": dev["simulated"],
       "tests": summary, "token": token}
open("submission_token.json", "w").write(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
