"""
╔════════════════════════════════════════════════════════════════════╗
║        AI-Powered Autonomous Smart Building BMS                    ║
║        One-Command Launcher                                        ║
╚════════════════════════════════════════════════════════════════════╝

Usage:
    python start.py              ← Start everything (recommended)
    python start.py --no-browser ← Start without opening browser
    python start.py --step-only  ← Don't auto-start loop (manual mode)

This launcher:
    1. Checks and creates .env from .env.example if missing
    2. Verifies critical dependencies
    3. Creates required directories
    4. Pre-warms the baseline simulation
    5. Starts the Flask server with SocketIO
    6. Opens the browser automatically
"""

import sys
import os
import time
import webbrowser
import threading
import argparse
import logging
from pathlib import Path

# ── Project root ──────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# ── Color output ──────────────────────────────────────────────────────────
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    G = Fore.GREEN; Y = Fore.YELLOW; R = Fore.RED; C = Fore.CYAN; W = Fore.WHITE; B = Fore.BLUE
    RESET = Style.RESET_ALL
    BOLD  = Style.BRIGHT
except ImportError:
    G = Y = R = C = W = B = RESET = BOLD = ''


def banner():
    print(f"""
{C}{BOLD}+------------------------------------------------------------------+
|   AI-POWERED AUTONOMOUS SMART BUILDING BMS                       |
|   5-Agent Pipeline | EnergyPlus | Kalman Observer                |
|   Groq LLM | Whisper STT | ASHRAE 55 | FastMCP                   |
+------------------------------------------------------------------+{RESET}
""")


def check_env():
    """Create .env from .env.example if missing."""
    env_path     = PROJECT_ROOT / '.env'
    example_path = PROJECT_ROOT / '.env.example'

    if not env_path.exists():
        if example_path.exists():
            import shutil
            shutil.copy(str(example_path), str(env_path))
            print(f"{Y}⚠️  Created .env from .env.example{RESET}")
            print(f"{Y}   ➡  Please add your GROQ_API_KEY to .env before running!{RESET}")
            print(f"{Y}   ➡  Get a free key at: https://console.groq.com{RESET}")
        else:
            print(f"{R}❌ No .env or .env.example found. Creating minimal .env...{RESET}")
            env_path.write_text('LLM_PROVIDER=groq\nGROQ_API_KEY=\nFLASK_PORT=5000\n')
    else:
        # Check for missing Groq key
        content = env_path.read_text()
        if 'GROQ_API_KEY=' in content:
            key_line = [l for l in content.splitlines() if l.startswith('GROQ_API_KEY=')]
            if key_line and key_line[0] == 'GROQ_API_KEY=':
                print(f"{Y}⚠️  GROQ_API_KEY is empty in .env!{RESET}")
                print(f"{Y}   System will use Mock LLM (reduced quality){RESET}")
                print(f"{Y}   Get free key: https://console.groq.com{RESET}")
                print()

    # Load env
    from dotenv import load_dotenv
    load_dotenv(env_path)


def check_dependencies():
    """Check critical Python packages."""
    print(f"{W}Checking dependencies...{RESET}")

    required = {
        'flask': 'Flask',
        'flask_socketio': 'Flask-SocketIO',
        'dotenv': 'python-dotenv',
        'numpy': 'numpy',
        'matplotlib': 'matplotlib',
    }
    optional = {
        'pythermalcomfort': 'pythermalcomfort (comfort physics)',
        'filterpy': 'filterpy (Kalman observer)',
        'whisper': 'openai-whisper (voice STT)',
        'pyttsx3': 'pyttsx3 (voice TTS)',
        'groq': 'groq (LLM API)',
        'eppy': 'eppy (EnergyPlus)',
        'fastmcp': 'fastmcp (MCP bridge)',
        'reportlab': 'reportlab (PDF tickets)',
    }

    missing_required = []
    missing_optional = []

    for module, name in required.items():
        try:
            __import__(module)
            print(f"  {G}✅ {name}{RESET}")
        except ImportError:
            missing_required.append(name)
            print(f"  {R}❌ {name} — REQUIRED{RESET}")

    for module, name in optional.items():
        try:
            __import__(module)
            print(f"  {G}✅ {name}{RESET}")
        except ImportError:
            missing_optional.append(name)
            print(f"  {Y}⚠️  {name} — optional (degraded mode){RESET}")

    if missing_required:
        print(f"\n{R}❌ Missing required packages. Run:{RESET}")
        print(f"  pip install -r requirements.txt\n")
        sys.exit(1)

    if missing_optional:
        print(f"\n{Y}Some optional packages missing. System will run in degraded mode.{RESET}")
        print(f"  pip install -r requirements.txt  (to install all)\n")
    else:
        print(f"\n{G}✅ All dependencies satisfied!{RESET}\n")


def create_directories():
    """Ensure all required directories exist."""
    dirs = [
        'data', 'data/tickets', 'tmp', 'tmp/ep_baseline',
        'tmp/ep_optimized', 'tmp/thermal'
    ]
    for d in dirs:
        (PROJECT_ROOT / d).mkdir(parents=True, exist_ok=True)
    print(f"{G}✅ Directories ready{RESET}")


def check_energyplus():
    """Check if EnergyPlus is installed."""
    ep_dir = os.getenv('ENERGYPLUS_DIR', r'C:\EnergyPlusV26-1-0')
    if not Path(ep_dir).exists():
        # Auto-detect C:\EnergyPlus*
        import glob
        matches = glob.glob(r'C:\EnergyPlus*')
        if matches:
            ep_dir = matches[0]
            os.environ['ENERGYPLUS_DIR'] = ep_dir

    ep_exe = Path(ep_dir) / 'energyplus.exe'

    if ep_exe.exists():
        print(f"{G}✅ EnergyPlus found: {ep_dir}{RESET}")
        return True
    else:
        print(f"{Y}⚠️  EnergyPlus not found at {ep_dir}{RESET}")
        print(f"{Y}   System will run in SYNTHETIC simulation mode{RESET}")
        print(f"{Y}   Download EnergyPlus: https://energyplus.net/downloads{RESET}")
        return False


def open_browser(port, delay=2.5):
    """Open the dashboard in browser after a short delay."""
    def _open():
        time.sleep(delay)
        url = f'http://localhost:{port}'
        print(f"\n{C}🌐 Opening dashboard at {url}{RESET}")
        webbrowser.open(url)
    threading.Thread(target=_open, daemon=True).start()


def start_server(port=5000, open_browser_flag=True, auto_start=False):
    """Start the Flask + SocketIO server."""
    print(f"\n{G}{BOLD}🚀 Starting AI Smart Building BMS Server...{RESET}")
    print(f"   Dashboard: {C}http://localhost:{port}{RESET}")
    print(f"   API:       {C}http://localhost:{port}/api{RESET}")
    print(f"\n{W}Press Ctrl+C to stop{RESET}\n")

    if open_browser_flag:
        open_browser(port)

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    )

    # Import and run app
    try:
        from api.app import socketio, app, get_orchestrator
        import eventlet
        import eventlet.wsgi

        # Pre-initialize orchestrator
        print(f"{W}Initializing building model and agents...{RESET}")
        try:
            orch = get_orchestrator()
            print(f"{G}✅ Orchestrator ready: {orch.sim_engine.mode} mode{RESET}")
            print(f"{G}✅ LLM: {orch.llm_client.get_provider_info()}{RESET}")
            print(f"{G}✅ Kalman Observer initialized{RESET}")
            print(f"{G}✅ Baseline simulation warming up in background...{RESET}")

            # Auto-start only if explicitly requested
            if auto_start:
                cycle_interval = int(os.getenv('CYCLE_INTERVAL_SECONDS', '30'))
                print(f"\n{G}▶ Auto-starting autonomous loop (every {cycle_interval}s)...{RESET}\n")
                orch.start_loop(cycle_interval_seconds=cycle_interval)
            else:
                print(f"{G}⏸ System ready in Standby mode. Press START in UI to begin.{RESET}\n")

        except Exception as e:
            print(f"{Y}⚠️  Orchestrator init warning: {e}{RESET}")
            print(f"{Y}   System will initialize on first request{RESET}")

        # Start server
        socketio.run(
            app,
            host='0.0.0.0',
            port=port,
            debug=False,
            log_output=False,
            allow_unsafe_werkzeug=True
        )

    except KeyboardInterrupt:
        print(f"\n{Y}⏹ Shutdown requested. Stopping...{RESET}")
        try:
            orch = get_orchestrator()
            orch.stop_loop()
        except:
            pass
        print(f"{G}✅ Clean shutdown complete.{RESET}")
        sys.exit(0)

    except ImportError as e:
        print(f"{R}❌ Import error: {e}{RESET}")
        print(f"{R}   Run: pip install -r requirements.txt{RESET}")
        sys.exit(1)


# ── Main ──────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='AI Smart Building BMS Launcher')
    parser.add_argument('--no-browser',  action='store_true', help='Do not open browser automatically')
    parser.add_argument('--no-autostart',action='store_true', help='Do not auto-start agent loop')
    parser.add_argument('--port',        type=int, default=int(os.getenv('FLASK_PORT', '5000')))
    args = parser.parse_args()

    banner()
    check_env()
    check_dependencies()
    create_directories()
    check_energyplus()

    print(f"\n{G}{'─' * 60}{RESET}")

    start_server(
        port=args.port,
        open_browser_flag=not args.no_browser,
        auto_start=not args.no_autostart
    )
