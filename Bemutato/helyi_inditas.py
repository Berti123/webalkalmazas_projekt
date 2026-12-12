"""A kiadott szerverek indítása elkülönített, ideiglenes W04-adatokkal.
A már meglévő szövegek kiolvasásához nincs szükség hangfelismerésre vagy Ollamára.
"""
from contextlib import ExitStack, closing
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import webbrowser

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
APP = PROJECT / "OmegaAI_Install_API" / "app"
WEB = PROJECT / "MeetingNotes_HTML5"
SOURCE = PROJECT / "MeetingNotesAPI_NET10" / "MeetingNotesAPI"
SITE = "http://localhost:5500"
API = "http://localhost:5200"
OMEGA = "http://127.0.0.1:8768"


def seed(db_file, home, email, samples):
    """Csak az indításkor létrehozott külön adatbázist és OmegaAI könyvtárat használjuk."""
    from offlineai.main import current_owner, write_json
    if not db_file.is_file():
        raise RuntimeError("A külön SQLite-adatbázis nem jött létre.")
    with closing(sqlite3.connect(db_file)) as db, db:
        owner = db.execute("SELECT Id FROM AspNetUsers WHERE Email = ?", (email,)).fetchone()
        if owner is None:
            raise RuntimeError("Hiányzik az ideiglenes fiók.")
        for sample in samples:
            job_id = uuid.uuid4().hex
            # A minták decemberi, közép-európai időpontjai.
            start = datetime.fromisoformat(sample["started_at"] + "+01:00")
            created = (start + timedelta(minutes=10)).astimezone(timezone.utc)
            folder = home / "data" / "jobs" / job_id
            folder.mkdir(parents=True)
            status = sample.get("status", "completed")
            for kind in ("transcript", "summary"):
                if sample.get(kind):
                    (folder / (kind + ".txt")).write_text(sample[kind], encoding="utf-8")
            write_json(folder, "job.json", {
                "id": job_id, "owner_id": current_owner(owner[0]), "title": sample["title"],
                "started_at": sample["started_at"], "created_at_utc": created.isoformat(),
                "status": status, "stage": "completed" if status == "completed" else "whisper",
                "progress": 100 if status == "completed" else 45, "job_mode": "audio",
                "message": "W04 mintaadat", "summary_requested": bool(sample.get("summary"))
            })
            db.execute("INSERT INTO MeetingJobs (Id, OwnerId, Title, CreatedAtUtc) VALUES (?, ?, ?, ?)",
                       (job_id, owner[0], sample["title"], created.strftime("%Y-%m-%d %H:%M:%S")))


def wait_ready(process, url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError("A szolgáltatás leállt. Ellenőrizd a fenti naplót. " + url)
        try:
            with opener.open(url, timeout=1) as response:
                if response.status == 200 and json.load(response).get("status") == "running":
                    return
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(0.25)
    raise RuntimeError("A szolgáltatás nem indult el időben. " + url)


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def check_samples(emails, password, samples):
    """Az ideiglenes fiókokkal a valódi .NET útvonalakon olvassuk a két mintát."""
    for email, expected in zip(emails, (len(samples), 1)):
        session = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                              urllib.request.HTTPCookieProcessor(CookieJar()))
        with session.open(API + "/api/auth/csrf", timeout=10) as response:
            token = json.load(response)["csrfToken"]
        login = urllib.request.Request(API + "/api/auth/login",
            data=json.dumps({"email": email, "password": password}).encode(),
            headers={"Content-Type": "application/json", "X-CSRF-TOKEN": token, "Origin": SITE})
        with session.open(login, timeout=10) as response:
            if not json.load(response).get("authenticated"):
                raise RuntimeError("A próba-bejelentkezés nem sikerült.")
        with session.open(API + "/api/meetings", timeout=10) as response:
            meetings = json.load(response)
        if len(meetings) != expected:
            raise RuntimeError("A saját lista elemszáma hibás.")
        if email == emails[0]:
            ids = {item["title"]: item["id"] for item in meetings}
            for sample in samples[:2]:
                job = API + "/api/meetings/" + ids[sample["title"]]
                with session.open(job, timeout=10) as response:
                    if json.load(response)["started_at"] != sample["started_at"]:
                        raise RuntimeError("Az időpont eltér a mintától.")
                for kind in ("transcript", "summary"):
                    with session.open(job + "/" + kind, timeout=10) as response:
                        if response.read().decode("utf-8").replace("\r\n", "\n") != sample[kind]:
                            raise RuntimeError("A visszaadott szöveg eltér a mintától.")
        elif meetings[0]["title"] != "Második fiók – saját értekezlet":
            raise RuntimeError("A második fiók listája hibás.")
    print("[OK] A két fiók saját listája, valamint a két minta dátuma, átirata és összesítője rendben.")


def start():
    for port in (5200, 5500, 8768):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as error:
                raise RuntimeError(f"A {port} port foglalt. Zárd be a korábbi példányt.") from error
    with tempfile.TemporaryDirectory(prefix="GDE_W04_") as folder, ExitStack() as stack:
        root = Path(folder)
        home, api = root / "OmegaAI", root / "API"
        os.environ["OFFLINEAI_HOME"] = str(home)
        sys.path.insert(0, str(APP))
        from offlineai.core import ensure_folders, api_key
        ensure_folders()
        print("[2/4] A kiadott MeetingNotesAPI fordítása…", flush=True)
        copy = shutil.copytree(SOURCE, root / "src", ignore=shutil.ignore_patterns(
            "private", "bin", "obj", ".vs", "publish", "*.user", "PublishProfiles"))
        subprocess.run(["dotnet", "publish", "MeetingNotesAPI.csproj", "-c", "Release",
                        "-o", str(api), "--nologo", "--no-self-contained", "-p:UseAppHost=false"],
                       cwd=copy, check=True)
        db_file = api / "private" / "meetingnotes-auth.sqlite"
        env = dict(os.environ, MeetingNotes__OmegaAi__BaseUrl=OMEGA, MeetingNotes__OmegaAi__ApiKey=api_key(),
                   MeetingNotes__SqliteDatabaseFile=str(db_file), ASPNETCORE_ENVIRONMENT="Production",
                   Logging__LogLevel__Default="Warning")
        dll = ["dotnet", "MeetingNotesAPI.dll"]
        emails = ["bemutato@example.test", "masik@example.test"]
        pwd = "W04!" + secrets.token_hex(6) + "a"
        print("[3/4] Ideiglenes felhasználók és példaadatok…", flush=True)
        for email in emails:
            subprocess.run(dll + ["--create-user"], cwd=api, check=True,
                           env=dict(env, MEETINGNOTES_NEW_USER_EMAIL=email, MEETINGNOTES_NEW_USER_PASSWORD=pwd))
        omega = subprocess.Popen([sys.executable, "-B", "-m", "offlineai"], cwd=APP,
                                 env=dict(os.environ, PYTHONPATH=str(APP)))
        stack.callback(stop, omega)
        wait_ready(omega, OMEGA + "/health/live")
        # A futó állapotú példa csak az induláskori helyreállítás után kerül a tesztmappába.
        samples = json.loads((BASE / "mintak.json").read_text(encoding="utf-8"))
        seed(db_file, home, emails[0], samples)
        seed(db_file, home, emails[1], [dict(samples[0], title="Második fiók – saját értekezlet")])
        net = subprocess.Popen(dll + ["--urls", API], cwd=api, env=env)
        stack.callback(stop, net)
        wait_ready(net, API + "/api/health/live")
        try:
            check_samples(emails, pwd, samples)
        except (RuntimeError, ValueError, OSError, KeyError) as error:
            print("[FIGYELEM] Az automatikus API-ellenőrzés nem sikerült:", error)
            print("A böngészőben külön ellenőrizd a belépést és a megbeszéléseket.")
        handler = partial(SimpleHTTPRequestHandler, directory=str(WEB))
        http = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 5500), handler))
        threading.Thread(target=http.serve_forever, daemon=True).start()
        stack.callback(http.shutdown)
        print(f"\n[4/4] {SITE}  |  W04 – kizárólag mintaadatok")
        print(f"Belépés: {emails[0]}       Második fiók: {emails[1]}")
        print(f"Mindkét ideiglenes fiók jelszava: {pwd}")
        print("Válaszd az Összehasonlítás menüpontot. A hangfeldolgozó modellek nem futnak.")
        print("A leállításhoz nyomj Ctrl+C-t. Ezzel az ideiglenes adatok is törlődnek.\n", flush=True)
        webbrowser.open(SITE)
        while net.poll() is None and omega.poll() is None:
            time.sleep(1)
        raise RuntimeError("Az egyik szerver leállt.")


if __name__ == "__main__":
    try:
        start()
    except KeyboardInterrupt:
        print("\nA W04 bemutató leállt.")
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        print("\nIndítási hiba:", error, file=sys.stderr)
        sys.exit(1)
