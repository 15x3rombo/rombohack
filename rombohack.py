#!/usr/bin/env python3
# safe_insta_pro.py
# RoMboo — Safe Simulator & Manager (Enhanced, "professional" local-only edition)
# IMPORTANT: This script is strictly local-only. It never performs network actions or automations on Instagram.
# It's intended for simulation, scheduling placeholders, analytics, and safe UX improvements.

import os
import time
import json
import csv
import threading
import logging
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import deque

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.align import Align
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from rich.rule import Rule
from rich import box

console = Console()
DATA_DIR = "safe_insta_data"
PUBLISHED_DIR = os.path.join(DATA_DIR, "published_posts")
FOLLOWERS_FILE = os.path.join(DATA_DIR, "followers.json")
SCHEDULE_FILE = os.path.join(DATA_DIR, "scheduled_posts.json")
AUDIT_LOG = os.path.join(DATA_DIR, "audit.log")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PUBLISHED_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

# Setup logging (to file)
logging.basicConfig(
    filename=AUDIT_LOG,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

BANNER = r"""
██████╗░░█████╗░███╗░░░███╗██████╗░░█████╗░
██╔══██╗██╔══██╗████╗░████║██╔══██╗██╔══██╗
██████╔╝██║░░██║██╔████╔██║██████╦╝██║░░██║
██╔══██╗██║░░██║██║╚██╔╝██║██╔══██╗██║░░██║
██║░░██║╚█████╔╝██║░╚═╝░██║██████╦╝╚█████╔╝
╚═╝░░╚═╝░╚════╝░╚═╝░░░░░╚═╝╚═════╝░░╚════╝░▀ ░
▒▓▒░ ░  ░░░ ▒░ ░░▒▓▒ ▒ ▒ ░ ▒▓ ░▒▓░░ ░▒ ▒  ░
░▒ ░      ░ ░  ░░░▒░ ░ ░   ░▒ ░ ▒░  ░  ▒     
░░          ░     ░░░ ░ ░   ░░   ░ ░          
            ░  ░    ░        ░     ░ ░
     RoMboo Safe Simulator & Manager (Pro)
"""

# ------------- Utilities -------------
def log_action(level: str, msg: str):
    """Write to console and append to audit log via logging module."""
    if level.lower() == "info":
        logging.info(msg)
        console.print(f"[green]{msg}[/green]")
    elif level.lower() == "warning":
        logging.warning(msg)
        console.print(f"[yellow]{msg}[/yellow]")
    elif level.lower() == "error":
        logging.error(msg)
        console.print(f"[red]{msg}[/red]")
    else:
        logging.debug(msg)
        console.print(msg)

def load_json(path: str, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(path: str, data):
    # create a timestamped backup of the target file if it exists
    try:
        if os.path.exists(path):
            bname = os.path.join(BACKUP_DIR, f"{os.path.basename(path)}.{int(time.time())}.bak")
            with open(path, "r", encoding="utf-8") as rf, open(bname, "w", encoding="utf-8") as wf:
                wf.write(rf.read())
            logging.info(f"Backup created: {bname}")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.exception("Failed to save JSON")
        raise

def ensure_followers_file():
    if not os.path.exists(FOLLOWERS_FILE):
        init_followers_file(initial=100)

def iso_to_dt(iso: str) -> datetime:
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        # fallback: parse common formats
        try:
            return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S")
        except Exception:
            # ultimate fallback: return now
            return datetime.utcnow()

# ------------- Followers Simulation & Analytics -------------
def init_followers_file(initial: int = 100):
    data = {
        "created_at": datetime.utcnow().isoformat(),
        "followers": initial,
        "history": []
    }
    save_json(FOLLOWERS_FILE, data)
    log_action("info", f"Initialized followers file with {initial} followers at {FOLLOWERS_FILE}")

def show_followers_status():
    data = load_json(FOLLOWERS_FILE, None)
    if not data:
        log_action("warning", "No followers file found. Use 'Initialize followers' from the menu.")
        return
    table = Table(title="Followers Status", box=box.SIMPLE_HEAVY)
    table.add_column("Property", style="cyan", no_wrap=True)
    table.add_column("Value", style="magenta")
    table.add_row("Current followers", str(data.get("followers", 0)))
    table.add_row("Created at (UTC)", data.get("created_at", "N/A"))
    hist = data.get("history", [])
    if hist:
        last = hist[-1]
        table.add_row("Last change", f"{last['time']}  ({last['added']})")
        table.add_row("Total history records", str(len(hist)))
    console.print(table)

def simulate_add_followers(count: int, reason: str = "Local simulation"):
    data = load_json(FOLLOWERS_FILE, None)
    if data is None:
        init_followers_file()
        data = load_json(FOLLOWERS_FILE, None)

    prev = data.get("followers", 0)
    new = prev + count
    data["followers"] = new
    record = {
        "time": datetime.utcnow().isoformat(),
        "added": count,
        "prev": prev,
        "new": new,
        "reason": reason
    }
    data.setdefault("history", []).append(record)
    save_json(FOLLOWERS_FILE, data)
    log_action("info", f"Simulated add {count} followers. {prev} -> {new}")

def followers_report_csv(path: str, days: int = 30):
    data = load_json(FOLLOWERS_FILE, None)
    if not data:
        log_action("warning", "No data to export.")
        return
    cutoff = datetime.utcnow() - timedelta(days=days)
    hist = [h for h in data.get("history", []) if datetime.fromisoformat(h["time"]) > cutoff]
    if not hist:
        log_action("warning", "No changes in the selected time range.")
        return
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=["time","added","prev","new","reason"])
        writer.writeheader()
        for r in hist:
            writer.writerow(r)
    log_action("info", f"Followers report exported to: {path}")

# Analytics: moving average and a small ASCII chart using rich
def followers_analytics(days: int = 30, window: int = 3):
    data = load_json(FOLLOWERS_FILE, None)
    if not data or not data.get("history"):
        log_action("warning", "Not enough follower history for analytics.")
        return
    cutoff = datetime.utcnow() - timedelta(days=days)
    hist = [h for h in data["history"] if datetime.fromisoformat(h["time"]) > cutoff]
    if not hist:
        log_action("warning", "No follower changes in that period.")
        return
    # Build a simple time series of totals
    series = [(iso_to_dt(h["time"]), h["new"]) for h in hist]
    series.sort()
    times = [t for t, _ in series]
    vals = [v for _, v in series]

    # moving average
    ma = []
    dq = deque(maxlen=window)
    for v in vals:
        dq.append(v)
        ma.append(sum(dq)/len(dq))

    # Table summary
    table = Table(title=f"Followers Analytics (last {days} days)", box=box.SQUARE)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")
    table.add_row("Data points", str(len(vals)))
    table.add_row("Min", str(min(vals)))
    table.add_row("Max", str(max(vals)))
    table.add_row("Latest", str(vals[-1]))
    table.add_row(f"{window}-point moving average (latest)", f"{ma[-1]:.2f}")
    console.print(table)

    # Small textual chart (bars)
    max_val = max(vals)
    if max_val == 0:
        log_action("warning", "All values are zero; chart skipped.")
        return
    console.print(Rule("Simple Trend (text bars)"))
    for (t, v), mv in zip(series, ma):
        bar = "█" * max(1, int((v / max_val) * 40))
        console.print(f"{t.strftime('%Y-%m-%d %H:%M')} | {bar} {v} (MA:{int(mv)})")

# ------------- Scheduling (local-only) -------------
def schedule_post_local(caption: str, publish_at_iso: str):
    scheduled = load_json(SCHEDULE_FILE, {"jobs": []})
    job = {
        "id": len(scheduled["jobs"]) + 1,
        "caption": caption,
        "publish_at": publish_at_iso,
        "created_at": datetime.utcnow().isoformat(),
        "status": "scheduled"
    }
    scheduled["jobs"].append(job)
    save_json(SCHEDULE_FILE, scheduled)
    log_action("info", f"Scheduled local post ID {job['id']} at {publish_at_iso}")

def list_scheduled(show_all: bool = True):
    scheduled = load_json(SCHEDULE_FILE, {"jobs": []})
    if not scheduled["jobs"]:
        log_action("warning", "No scheduled posts.")
        return
    table = Table(title="Scheduled Posts", box=box.MINIMAL)
    table.add_column("ID", style="cyan")
    table.add_column("Publish At (ISO)", style="magenta")
    table.add_column("Status", style="green")
    table.add_column("Caption (snippet)", style="white")
    for job in scheduled["jobs"]:
        snippet = (job["caption"][:50] + "...") if len(job["caption"])>50 else job["caption"]
        table.add_row(str(job["id"]), job["publish_at"], job["status"], snippet)
    console.print(table)

def export_scheduled_csv(path: str):
    scheduled = load_json(SCHEDULE_FILE, {"jobs": []})
    if not scheduled["jobs"]:
        log_action("warning", "No scheduled posts to export.")
        return
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=["id","caption","publish_at","created_at","status"])
        writer.writeheader()
        for j in scheduled["jobs"]:
            writer.writerow(j)
    log_action("info", f"Scheduled posts exported to: {path}")

def import_scheduled_csv(path: str):
    if not os.path.exists(path):
        log_action("error", f"Import file not found: {path}")
        return
    scheduled = load_json(SCHEDULE_FILE, {"jobs": []})
    with open(path, "r", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            job = {
                "id": len(scheduled["jobs"]) + 1,
                "caption": row.get("caption", ""),
                "publish_at": row.get("publish_at", datetime.utcnow().isoformat()),
                "created_at": datetime.utcnow().isoformat(),
                "status": "scheduled"
            }
            scheduled["jobs"].append(job)
    save_json(SCHEDULE_FILE, scheduled)
    log_action("info", f"Imported scheduled posts from CSV: {path}")

# ------------- "Publishing" local-only (moves job -> published folder) -------------
PUBLISH_LOCK = threading.Lock()

def publish_job(job: Dict[str, Any]):
    """Simulate publishing by saving a file into published_posts and marking job completed."""
    try:
        post_id = job["id"]
        filename = os.path.join(PUBLISHED_DIR, f"post_{post_id}_{int(time.time())}.txt")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"Published at: {datetime.utcnow().isoformat()}\n")
            f.write(f"Original scheduled at: {job['publish_at']}\n\n")
            f.write(job["caption"])
        log_action("info", f"Locally 'published' post ID {post_id} -> {filename}")
    except Exception as e:
        log_action("error", f"Failed to publish job ID {job.get('id')}: {e}")

def run_scheduler_once():
    """Run a single scheduler pass: find due scheduled posts and publish them."""
    scheduled = load_json(SCHEDULE_FILE, {"jobs": []})
    if not scheduled["jobs"]:
        return
    now = datetime.utcnow()
    changed = False
    for job in scheduled["jobs"]:
        if job.get("status") == "scheduled":
            try:
                publish_at = iso_to_dt(job["publish_at"])
            except Exception:
                # If parse fails, skip
                continue
            if publish_at <= now:
                with PUBLISH_LOCK:
                    publish_job(job)
                    job["status"] = "published"
                    job["published_at"] = datetime.utcnow().isoformat()
                    changed = True
                    logging.info(f"Job {job['id']} marked published locally.")
    if changed:
        save_json(SCHEDULE_FILE, scheduled)

# Background scheduler thread
SCHEDULER_THREAD: Optional[threading.Thread] = None
SCHEDULER_STOP = threading.Event()

def scheduler_loop(poll_interval: float = 5.0):
    """Background loop that periodically checks scheduled posts and publishes due ones."""
    log_action("info", "Scheduler started (local-only). Poll interval: {:.1f}s".format(poll_interval))
    while not SCHEDULER_STOP.is_set():
        try:
            run_scheduler_once()
        except Exception as e:
            logging.exception("Scheduler error")
        time.sleep(poll_interval)
    log_action("info", "Scheduler stopped.")

def start_scheduler_in_background(poll_interval: float = 5.0):
    global SCHEDULER_THREAD, SCHEDULER_STOP
    if SCHEDULER_THREAD and SCHEDULER_THREAD.is_alive():
        log_action("warning", "Scheduler already running.")
        return
    SCHEDULER_STOP.clear()
    SCHEDULER_THREAD = threading.Thread(target=scheduler_loop, args=(poll_interval,), daemon=True)
    SCHEDULER_THREAD.start()

def stop_scheduler():
    global SCHEDULER_STOP, SCHEDULER_THREAD
    SCHEDULER_STOP.set()
    if SCHEDULER_THREAD:
        SCHEDULER_THREAD.join(timeout=2.0)
    log_action("info", "Scheduler shutdown requested.")

# ------------- Hacker-style safe animations -------------
def matrix_animation(duration_seconds: float = 2.0, intensity: int = 1):
    """Safe visual-only matrix animation. intensity 1-3 controls density."""
    try:
        chars = "01{}[]()<>/\\|,.-~!@#$%^&*abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        term_width = max(20, min(console.size.width, 80))
        cols = [""] * term_width
        end = time.time() + duration_seconds
        with Live(refresh_per_second=20) as live:
            while time.time() < end:
                rows = min(12, console.size.height - 4)
                frame = []
                for r in range(rows):
                    line = []
                    for c in range(term_width):
                        if random.random() < 0.01 * intensity:
                            cols[c] = random.choice(chars) + cols[c]
                        if len(cols[c]) > rows:
                            cols[c] = cols[c][:rows]
                        ch = cols[c][r] if r < len(cols[c]) else " "
                        if ch == " " and random.random() < 0.002 * intensity:
                            ch = random.choice(chars)
                        line.append(f"[green]{ch}[/green]" if ch != " " else " ")
                    frame.append("".join(line))
                live.update(Panel("\n".join(frame), title="MTHOD-RoMboo X Instagram", border_style="green"))
                time.sleep(0.04)
    except Exception:
        with Progress(SpinnerColumn(), TextColumn("animating...")) as progress:
            progress.add_task(description="animating...", total=None)
            time.sleep(0.8)

def typing_effect(text: str, delay: float = 0.01):
    for ch in text:
        console.print(ch, end="")
        time.sleep(delay)
    console.print()

# ------------- New: Hacker storm animation & simulated purge (menu 13) -------------
def hacker_storm_animation(duration_seconds: float = 2.5):
    """Short red 'hacker' storm animation (local-only visual)."""
    try:
        chars = "01{}[]()<>/\\|,.-~!@#$%^&*abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        term_width = max(20, min(console.size.width, 80))
        end = time.time() + duration_seconds
        with Live(refresh_per_second=20) as live:
            while time.time() < end:
                rows = min(12, console.size.height - 4)
                frame_lines = []
                for r in range(rows):
                    line = []
                    for c in range(term_width):
                        if random.random() < 0.02:
                            ch = random.choice(chars)
                        else:
                            ch = " "
                        # use red + bold to make it look "dangerous"
                        if ch != " ":
                            line.append(f"[bold red]{ch}[/bold red]")
                        else:
                            line.append(" ")
                    frame_lines.append("".join(line))
                live.update(Panel("\n".join(frame_lines), title="!!! INTRUSION SIMULATOR !!!", border_style="red"))
                time.sleep(0.03)
    except Exception:
        console.print("[red]Animation failed — running fallback spinner...[/red]")
        with Progress(SpinnerColumn(), TextColumn("simulating...")) as progress:
            progress.add_task(description="simulating...", total=None)
            time.sleep(0.8)

def fake_account_purge():
    """
    Local-only simulated "purge" for menu slot 13.
    - Asks for an Instagram account name (or Enter for local file simulation).
    - Confirms with the user (explicit).
    - Runs hacker animation and then simulates removing followers locally.
    """
    console.print(Rule("[bold red]SIMULATED ACCOUNT PURGE (LOCAL ONLY)[/bold red]"))
    console.print("[yellow]Warning:[/yellow] This is a purely local simulation. No network calls, no real Instagram actions.")
    acct = Prompt.ask("[cyan]Enter Instagram account name (leave blank to act on local followers file)[/cyan]", default="")
    confirm = Confirm.ask("[red]Proceed with local-only simulated purge? This will modify your local followers file.[/red]", default=False)
    if not confirm:
        log_action("info", "Simulated purge cancelled by user.")
        return

    # dramatic hacker animation
    hacker_storm_animation(duration_seconds=2.8)
    typing_effect(f"Target: {acct if acct else '<local-file>'} — engaging purge routines...\n", delay=0.004)
    time.sleep(0.4)

    # Load local followers file and simulate removal
    ensure_followers_file()
    data = load_json(FOLLOWERS_FILE, None)
    if not data:
        log_action("error", "Followers file missing; aborting simulated purge.")
        return

    prev = data.get("followers", 0)
    if prev <= 0:
        console.print("[yellow]No followers to remove (already zero).[/yellow]")
        return

    # Determine simulated removal amount:
    # If user entered an account name, make it look dramatic: remove between 40%-95% (but safe).
    # If blank (local), remove a smaller controlled amount (10%-50%).
    if acct.strip():
        pct = random.uniform(0.40, 0.95)
    else:
        pct = random.uniform(0.10, 0.50)
    to_remove = max(1, int(prev * pct))
    new_count = max(0, prev - to_remove)

    # Animated decrement (visual)
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
        task = progress.add_task(f"[red]Purging followers...[/red]", total=to_remove)
        # remove in small chunks for animation effect
        remaining = to_remove
        chunk = max(1, to_remove // 60)
        displayed_prev = prev
        while remaining > 0:
            step = min(chunk, remaining)
            displayed_prev -= step
            remaining -= step
            progress.advance(task, step)
            # show a compact status line (use carriage return)
            console.print(f"[bold red]Removing[/bold red] {step} ... [magenta]current simulated followers:[/magenta] {displayed_prev}", end="\r")
            time.sleep(0.03)
        console.print()  # newline after progress

    # Update data and history (negative 'added' to indicate removal)
    record = {
        "time": datetime.utcnow().isoformat(),
        "added": -to_remove,
        "prev": prev,
        "new": new_count,
        "reason": f"Simulated purge on target: {acct if acct else '<local-file>'}"
    }
    data["followers"] = new_count
    data.setdefault("history", []).append(record)
    save_json(FOLLOWERS_FILE, data)
    log_action("info", f"[SIMULATION] Purged {to_remove} followers locally. New total: {new_count}")

    # Final flashy summary
    console.print(Panel.fit(f"[bold red]SIMULATION COMPLETE[/bold red]\nTarget: {acct if acct else '<local-file>'}\nPurged (simulated): {to_remove}\nNew local follower count: {new_count}", border_style="red"))
    typing_effect("Audit log updated. (local-only) \n", delay=0.006)
    time.sleep(0.6)

# ------------- Small interactive login (local only) -------------
USER_OPTIONS = {"hacker_mode": True, "animation_intensity": 1}

def fake_login(hacker_mode: bool = False):
    console.print(Panel(Text("★ Welcome to RoMboo Safe Manager ★", justify="center"), border_style="cyan"))
    username = Prompt.ask("[cyan]Enter username[/cyan]", default="rombo")
    password = Prompt.ask("[cyan]Enter password[/cyan]", password=True)
    if username == "rombo" and password == "15x3":
        if hacker_mode:
            console.print(Panel(Text(BANNER), border_style="green"))
            matrix_animation(duration_seconds=1.8, intensity=USER_OPTIONS.get("animation_intensity", 1))
            typing_effect("Access granted. Initializing safe environment...\n", delay=0.005)
        else:
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
                progress.add_task(description="Authenticating...", total=None)
                time.sleep(0.6)
            console.print("[green]Logged in![/green]")
        return True
    else:
        console.print("[red]Invalid credentials (local check).[/red]")
        return False

# ------------- Main menu and CLI -------------
def show_banner():
    console.clear()
    console.print(Align.center(Text(BANNER)))
    console.print()

def main_menu() -> int:
    show_banner()
    console.print("[bold]Main Menu:[/bold]")
    console.print("  [cyan]1)[/cyan] Followers status & analytics")
    console.print("  [cyan]2)[/cyan] Simulate adding followers")
    console.print("  [cyan]3)[/cyan] Export followers report -> CSV")
    console.print("  [cyan]4)[/cyan] Schedule post (local)")
    console.print("  [cyan]5)[/cyan] List scheduled posts")
    console.print("  [cyan]6)[/cyan] Import scheduled posts from CSV")
    console.print("  [cyan]7)[/cyan] Export scheduled posts -> CSV")
    console.print("  [cyan]8)[/cyan] Start/Stop background scheduler (local-only)")
    console.print("  [cyan]9)[/cyan] Toggle hacker animation mode (current: {})".format("ON" if USER_OPTIONS["hacker_mode"] else "OFF"))
    console.print("  [cyan]10)[/cyan] Settings (animation intensity, poll interval)")
    console.print("  [cyan]11)[/cyan] Initialize followers file (create/overwrite)")
    console.print("  [cyan]12)[/cyan] (reserved)")
    console.print("  [cyan]13)[/cyan] Simulated account purge (hacker-style, local-only)")
    console.print("  [cyan]0)[/cyan] Exit")
    # choices include up to 13
    choice = Prompt.ask("Choose number", choices=[str(i) for i in range(0,14)])
    return int(choice)

def settings_menu():
    console.print(Rule("Settings"))
    console.print(f"1) Animation intensity (current: {USER_OPTIONS.get('animation_intensity',1)})")
    console.print("2) Scheduler poll interval (seconds)")
    console.print("0) Back")
    ch = Prompt.ask("Choice", choices=["0","1","2"])
    if ch == "1":
        val = IntPrompt.ask("Enter intensity (1-3)", default=USER_OPTIONS.get("animation_intensity",1))
        USER_OPTIONS["animation_intensity"] = max(1, min(3, val))
        log_action("info", f"Animation intensity set to {USER_OPTIONS['animation_intensity']}")
    elif ch == "2":
        val = IntPrompt.ask("Enter poll interval in seconds (min 1s)", default=5)
        SCHEDULER_POLL_INTERVAL = max(1, val)
        # store in options for later start
        USER_OPTIONS["poll_interval"] = SCHEDULER_POLL_INTERVAL
        log_action("info", f"Scheduler poll interval set to {SCHEDULER_POLL_INTERVAL}s")

def run_interactive():
    ensure_followers_file()
    ok = fake_login(hacker_mode=USER_OPTIONS.get("hacker_mode", False))
    if not ok:
        return
    # default poll interval
    poll_interval = USER_OPTIONS.get("poll_interval", 5)
    scheduler_running = False

    while True:
        choice = main_menu()
        if choice == 0:
            # ensure scheduler stopped before exit
            stop_scheduler()
            log_action("info", "Exiting. Bye!")
            break
        elif choice == 1:
            show_followers_status()
            sub = Prompt.ask("Analytics? (y/n)", choices=["y","n"], default="n")
            if sub == "y":
                days = IntPrompt.ask("How many days to analyze?", default=30)
                window = IntPrompt.ask("Moving average window size", default=3)
                followers_analytics(days=days, window=window)
        elif choice == 2:
            n = IntPrompt.ask("How many followers to add?", default=10)
            reason = Prompt.ask("Reason (optional)", default="Local simulation")
            if USER_OPTIONS.get("hacker_mode"):
                matrix_animation(duration_seconds=0.8, intensity=USER_OPTIONS.get("animation_intensity",1))
            simulate_add_followers(n, reason)
        elif choice == 3:
            days = IntPrompt.ask("How many past days to include in report?", default=30)
            path = Prompt.ask("Output CSV filename", default=os.path.join(DATA_DIR, f"followers_report_{int(time.time())}.csv"))
            followers_report_csv(path, days)
        elif choice == 4:
            caption = Prompt.ask("Post text (caption)")
            publish_at = Prompt.ask("Publish time (ISO example: 2025-10-20T12:00:00)",
                                    default=(datetime.utcnow()+timedelta(minutes=1)).isoformat(timespec='seconds'))
            schedule_post_local(caption, publish_at)
        elif choice == 5:
            list_scheduled()
        elif choice == 6:
            path = Prompt.ask("CSV file to import (scheduled posts)", default=os.path.join(DATA_DIR, "import_scheduled.csv"))
            import_scheduled_csv(path)
        elif choice == 7:
            path = Prompt.ask("Output CSV filename", default=os.path.join(DATA_DIR, f"scheduled_posts_{int(time.time())}.csv"))
            export_scheduled_csv(path)
        elif choice == 8:
            if not scheduler_running:
                start_scheduler_in_background(poll_interval=USER_OPTIONS.get("poll_interval",5))
                scheduler_running = True
                log_action("info", "Background scheduler started.")
            else:
                stop_scheduler()
                scheduler_running = False
        elif choice == 9:
            USER_OPTIONS["hacker_mode"] = not USER_OPTIONS.get("hacker_mode", False)
            log_action("info", f"Hacker animation mode is now: {'ON' if USER_OPTIONS['hacker_mode'] else 'OFF'}")
        elif choice == 10:
            settings_menu()
        elif choice == 11:
            n = IntPrompt.ask("Initial followers count?", default=100)
            confirm = Confirm.ask("Are you sure? This will create/overwrite the local followers file", default=False)
            if confirm:
                init_followers_file(n)
        elif choice == 12:
            console.print("[yellow]Reserved slot.[/yellow]")
        elif choice == 13:
            # NEW: simulated account purge (hacker-style)
            fake_account_purge()
        console.print("\n")
        time.sleep(0.3)

# ------------- Headless mode for automation (local-only) -------------
def run_headless(poll_interval: float = 5.0):
    """Run scheduler in headless mode (no interactive prompts)."""
    ensure_followers_file()
    log_action("info", "Running in headless scheduler mode (local-only).")
    start_scheduler_in_background(poll_interval=poll_interval)
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        log_action("info", "Headless mode interrupted by user.")
    finally:
        stop_scheduler()

# ------------- Entry point -------------
def print_usage():
    console.print("Usage: python safe_insta_pro.py")
    console.print("Interactive: run with no args")
    console.print("Headless scheduler (local-only): pass 'headless' as an argument")
    console.print("Examples:")
    console.print("  python safe_insta_pro.py")
    console.print("  python safe_insta_pro.py headless  # runs background scheduler")

if __name__ == "__main__":
    import sys
    # Simple CLI: if user passes headless, run scheduler only
    if len(sys.argv) > 1 and sys.argv[1].lower() in ("headless", "daemon"):
        interval = 5
        if len(sys.argv) > 2:
            try:
                interval = max(1, int(sys.argv[2]))
            except Exception:
                pass
        run_headless(poll_interval=interval)
    else:
        run_interactive()