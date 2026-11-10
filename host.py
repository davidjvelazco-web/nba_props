"""Serve the app to the internet from this PC: Streamlit on localhost + an ngrok tunnel at a fixed address.
Needs NGROK_DOMAIN in .streamlit/secrets.toml and `ngrok config add-authtoken ...` done once."""
import os
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).parent
PORT = 8501


def main():
    try:
        secrets = tomllib.loads((HERE / ".streamlit" / "secrets.toml").read_text(encoding="utf-8"))
    except FileNotFoundError:
        secrets = {}
    domain = str(secrets.get("NGROK_DOMAIN", "")).removeprefix("https://").strip("/ ")
    if not domain:
        sys.exit("Add NGROK_DOMAIN = \"your-name.ngrok-free.app\" to .streamlit/secrets.toml "
                 "(dashboard.ngrok.com > Domains).")
    ngrok = shutil.which("ngrok") or os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ngrok.exe")

    app = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true",
                            "--server.address", "127.0.0.1", "--server.port", str(PORT),
                            "--browser.gatherUsageStats", "false"], cwd=HERE)
    time.sleep(3)
    print(f"\n  Your site: https://{domain}\n  Close this window to take it offline.\n", flush=True)
    try:
        tunnel = subprocess.run([ngrok, "http", f"--url=https://{domain}", str(PORT), "--log=stdout",
                                 "--log-level=warn"])
        if tunnel.returncode:
            print("\nngrok stopped. If it says the authtoken is missing, run:  ngrok config add-authtoken <token>")
    finally:
        app.terminate()


if __name__ == "__main__":
    main()
