"""
╔══════════════════════════════════════════════════════════════════╗
║      J.A.R.V.I.S  ADVANCED  —  Python AI Voice Assistant       ║
║               Just A Rather Very Intelligent System             ║
║                         Version  7.0                            ║
╠══════════════════════════════════════════════════════════════════╣
║  FEATURES:                                                      ║
║   ✦ Circular HUD with particle system & 3D-tilt rings           ║
║   ✦ Real-time voice waveform visualizer                         ║
║   ✦ AI brain via Anthropic / OpenAI API (or offline)            ║
║   ✦ Wake-word detection  ("Hey Jarvis")                         ║
║   ✦ Conversation memory  (last 20 exchanges)                    ║
║   ✦ Weather via wttr.in  (no key needed)                        ║
║   ✦ System monitoring    (CPU / RAM / disk)                     ║
║   ✦ App launcher + web search + YouTube                         ║
║   ✦ Animated status panels & scrolling telemetry               ║
║   ✦ Multi-threaded; never freezes the GUI                       ║
╠══════════════════════════════════════════════════════════════════╣
║  INSTALL:                                                       ║
║   pip install SpeechRecognition pyttsx3 pyaudio psutil requests ║
║  OPTIONAL (for AI responses):                                   ║
║   pip install openai          # then set OPENAI_API_KEY env var ║
║  RUN:                                                           ║
║   python jarvis_advanced.py                                     ║
╚══════════════════════════════════════════════════════════════════╝
"""

# ── stdlib ─────────────────────────────────────────────────────────────────
import tkinter as tk
import math, time, threading, random, sys, os, json, queue
import datetime, webbrowser, subprocess, platform
from collections import deque

# ── optional deps ──────────────────────────────────────────────────────────
try:
    import speech_recognition as sr
    SR_OK = True
except ImportError:
    SR_OK = False

try:
    import pyttsx3
    TTS_OK = True
except ImportError:
    TTS_OK = False

try:
    import psutil
    PSUTIL_OK = True
except ImportError:
    PSUTIL_OK = False

try:
    import requests
    REQ_OK = True
except ImportError:
    REQ_OK = False

try:
    import ollama
    AI_OK = True
except ImportError:
    AI_OK = False

# ══════════════════════════════════════════════════════════════════════════
#  COLOUR PALETTE
# ══════════════════════════════════════════════════════════════════════════
BG      = "#030a10"
CYAN    = "#00d4ff"
CYAN_DK = "#0088aa"
CYAN_XD = "#004455"
ORANGE  = "#ff6600"
GREEN   = "#00ff88"
WHITE   = "#e8f8ff"
GREY    = "#1a2a33"
DIM     = "#001a26"


def blend(hex1: str, alpha: float) -> str:
    """Blend hex1 colour toward black by alpha (0–1)."""
    r = int(hex1[1:3], 16)
    g = int(hex1[3:5], 16)
    b = int(hex1[5:7], 16)
    return f"#{int(r*alpha):02x}{int(g*alpha):02x}{int(b*alpha):02x}"


# ══════════════════════════════════════════════════════════════════════════
#  JARVIS BRAIN
# ══════════════════════════════════════════════════════════════════════════
class JarvisBrain:
    WAKE_WORDS = ["hey jarvis", "jarvis", "hey j.a.r.v.i.s"]

    def __init__(self):
        self.memory: deque = deque(maxlen=20)          # conversation pairs
        self.ai_client = None
        self._init_ai()

    def _init_ai(self):
        self.ollama_model = None
        self.ai_mode = "offline"
        self.ai_client = None

        # 1. Ollama (local, free, no key) — preferred
        if REQ_OK:
            try:
                r = requests.get("http://localhost:11434/api/tags", timeout=2)
                if r.status_code == 200:
                    models = [m["name"] for m in r.json().get("models", [])]
                    preferred = ["llama3", "llama3.2", "llama2", "mistral", "phi", "gemma"]
                    self.ollama_model = next(
                        (m for p in preferred for m in models if p in m),
                        models[0] if models else "llama3"
                    )
                    self.ai_mode = "ollama"
                    return
            except Exception:
                pass

        # 2. OpenAI fallback (needs key)
        if AI_OK:
            key = os.environ.get("OPENAI_API_KEY", "")
            if key:
                openai.api_key = key
                self.ai_client = openai
                self.ai_mode = "openai"

    def is_wake_word(self, text: str) -> bool:
        t = text.lower()
        return any(w in t for w in self.WAKE_WORDS)

    def strip_wake(self, text: str) -> str:
        t = text.lower()
        for w in self.WAKE_WORDS:
            t = t.replace(w, "").strip(" ,.")
        return t if t else text

    # ── Weather (no API key) ───────────────────────────────────────────────
    def get_weather(self, city: str = "Delhi") -> str:
        if not REQ_OK:
            return "Sir, requests library nahi mili. pip install requests."
        try:
            url = f"https://wttr.in/{city.replace(' ', '+')}?format=3"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                return f"Sir, {r.text.strip()}"
            return "Sir, weather service temporarily unavailable."
        except Exception as e:
            return f"Sir, weather fetch failed: {e}"

    # ── AI response (Ollama first, OpenAI fallback) ──────────────────────
    def ai_response(self, prompt: str) -> str:
        system_msg = ("You are J.A.R.V.I.S, Tony Stark's AI assistant. "
                      "Reply concisely in 1-3 sentences. Address the user as 'Sir'.")
        messages = [{"role": "system", "content": system_msg}]
        for u, a in self.memory:
            messages.append({"role": "user",      "content": u})
            messages.append({"role": "assistant", "content": a})
        messages.append({"role": "user", "content": prompt})

        # ── Ollama (local, no key needed) ──────────────────────────────────
        if self.ai_mode == "ollama" and REQ_OK:
            try:
                resp = requests.post(
                    "http://localhost:11434/api/chat",
                    json={"model": self.ollama_model,
                          "messages": messages,
                          "stream": False},
                    timeout=60
                )
                if resp.status_code == 200:
                    data = resp.json()
                    # Ollama response structure: data["message"]["content"]
                    if "message" in data and "content" in data["message"]:
                        answer = data["message"]["content"].strip()
                        return answer if answer else "Sir, Ollama ne khaali jawab diya."
                    # fallback for older Ollama versions
                    if "response" in data:
                        return data["response"].strip()
                    return f"Sir, unexpected response: {data}"
                elif resp.status_code == 404:
                    return f"Sir, model '{self.ollama_model}' nahi mila. Chalao: ollama pull {self.ollama_model}"
                else:
                    return f"Sir, Ollama error {resp.status_code}: {resp.text[:100]}"
            except requests.exceptions.ConnectionError:
                return "Sir, Ollama chal nahi raha. Task Manager mein check karo ya chalao: ollama serve"
            except requests.exceptions.Timeout:
                return "Sir, Ollama response timeout. Model bada ho sakta hai, thoda wait karo."
            except Exception as e:
                return f"Sir, Ollama error: {e}"

        # ── OpenAI fallback ────────────────────────────────────────────────
        if self.ai_mode == "openai" and self.ai_client:
            try:
                resp = self.ai_client.chat.completions.create(
                    model="gpt-3.5-turbo", messages=messages, max_tokens=120)
                return resp.choices[0].message.content.strip()
            except Exception as e:
                return f"Sir, OpenAI error: {e}"

        return None

    # ── System info ────────────────────────────────────────────────────────
    def system_status(self) -> str:
        if not PSUTIL_OK:
            return "Sir, psutil not installed. pip install psutil."
        cpu  = psutil.cpu_percent(interval=0.5)
        ram  = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        return (f"Sir, system nominal. CPU {cpu:.0f}%, "
                f"RAM {ram.percent:.0f}% used ({ram.used//1024**2} MB), "
                f"Disk {disk.percent:.0f}% used.")

    # ── Main dispatch ──────────────────────────────────────────────────────
    def respond(self, raw: str) -> str:
        cmd = raw.lower().strip()

        # ── greet ──────────────────────────────────────────────────────────
        if any(w in cmd for w in ["hello", "hi", "hey", "namaste", "helo", "namaskar"]):
            greet = random.choice([
                "Namaste Sir! Main haazir hoon. Kya hukum hai?",
                "Hello Sir! All systems operational. How may I assist?",
                "Good to see you, Sir. The arc reactor is at 100%.",
            ])
            self.memory.append((raw, greet)); return greet

        # ── time / date ────────────────────────────────────────────────────
        if any(w in cmd for w in ["time", "samay", "waqt"]):
            now = datetime.datetime.now().strftime("%I:%M:%S %p")
            r = f"Sir, current time is {now}."; self.memory.append((raw, r)); return r

        if any(w in cmd for w in ["date", "aaj", "today", "tarikh"]):
            d = datetime.datetime.now().strftime("%A, %d %B %Y")
            r = f"Sir, today is {d}."; self.memory.append((raw, r)); return r

        # ── weather ────────────────────────────────────────────────────────
        if any(w in cmd for w in ["weather", "mausam", "temp", "temperature"]):
            city = "Delhi"
            for word in cmd.split():
                if word not in ["weather", "mausam", "temp", "temperature", "in", "at", "ka", "ki"]:
                    if len(word) > 2:
                        city = word.capitalize()
                        break
            r = self.get_weather(city); self.memory.append((raw, r)); return r

        # ── system ─────────────────────────────────────────────────────────
        if any(w in cmd for w in ["system", "cpu", "ram", "memory", "disk", "status"]):
            r = self.system_status(); self.memory.append((raw, r)); return r

        # ── youtube ────────────────────────────────────────────────────────
        if any(w in cmd for w in ["youtube", "gaana", "music", "song", "video"]):
            query = cmd
            for rep in ["youtube", "gaana", "music", "song", "video", "play", "chalao", "open"]:
                query = query.replace(rep, "").strip()
            if query:
                webbrowser.open(f"https://youtube.com/results?search_query={query.replace(' ', '+')}")
                r = f"Sir, searching YouTube for '{query}'."
            else:
                webbrowser.open("https://youtube.com")
                r = "Sir, YouTube opened."
            self.memory.append((raw, r)); return r

        # ── google search ──────────────────────────────────────────────────
        if any(w in cmd for w in ["google", "search", "dhundho", "find", "khojo"]):
            query = cmd
            for rep in ["google", "search", "dhundho", "find", "khojo", "on", "please"]:
                query = query.replace(rep, "").strip()
            if query:
                webbrowser.open(f"https://google.com/search?q={query.replace(' ', '+')}")
                r = f"Sir, Google search for '{query}' launched."
            else:
                webbrowser.open("https://google.com")
                r = "Sir, Google opened."
            self.memory.append((raw, r)); return r

        # ── open apps ──────────────────────────────────────────────────────
        # skip app-launcher if the target is a web service handled above
        _web_targets = ["youtube", "google", "news", "music", "gaana", "song", "video"]
        if any(w in cmd for w in ["open", "launch", "start", "kholo", "chalao"]) \
                and not any(w in cmd for w in _web_targets):
            apps = {
                "calculator": ("calc" if platform.system()=="Windows"
                               else "gnome-calculator" if platform.system()=="Linux"
                               else "open -a Calculator"),
                "notepad":    ("notepad" if platform.system()=="Windows" else "gedit"),
                "paint":      ("mspaint" if platform.system()=="Windows" else ""),
                "chrome":     ("start chrome" if platform.system()=="Windows" else "google-chrome"),
            }
            for app, prog in apps.items():
                if app in cmd and prog:
                    try:
                        subprocess.Popen(prog.split())
                        r = f"Sir, {app.capitalize()} launched."; self.memory.append((raw, r)); return r
                    except Exception:
                        pass

        # ── jokes ──────────────────────────────────────────────────────────
        if any(w in cmd for w in ["joke", "mazak", "funny", "hasa", "laughter"]):
            jokes = [
                "Sir, ek programmer ne khwab dekha — wo soy nahi kyunki usne soch liya... 'just one more bug.'",
                "Sir, AI se poocha: Kya tum insaan ban sakte ho? AI: I'm already billable per hour, Sir.",
                "Sir, why did the robot cross the road? Because it was programmed to. Free will is a human luxury.",
                "Sir, 0 ne 1 se poocha: Kya tum akela mahsoos karte ho? 1: Haan, binary mein sirf hum dono hain.",
            ]
            r = random.choice(jokes); self.memory.append((raw, r)); return r

        # ── news ───────────────────────────────────────────────────────────
        if any(w in cmd for w in ["news", "khabar", "headlines"]):
            webbrowser.open("https://news.google.com")
            r = "Sir, Google News opened in your browser."; self.memory.append((raw, r)); return r

        # ── screenshot ─────────────────────────────────────────────────────
        if any(w in cmd for w in ["screenshot", "screen capture", "capture"]):
            try:
                import pyautogui
                fname = f"jarvis_screenshot_{int(time.time())}.png"
                pyautogui.screenshot(fname)
                r = f"Sir, screenshot saved as {fname}."; self.memory.append((raw, r)); return r
            except ImportError:
                r = "Sir, pyautogui not installed. pip install pyautogui."
                self.memory.append((raw, r)); return r

        # ── memory / history ───────────────────────────────────────────────
        if any(w in cmd for w in ["history", "memory", "remember", "yaad"]):
            if not self.memory:
                r = "Sir, conversation memory is empty."
            else:
                last = list(self.memory)[-3:]
                r = "Sir, recent exchanges: " + " | ".join(f"'{u}' → '{a[:30]}...'" for u, a in last)
            self.memory.append((raw, r)); return r

        # ── help ───────────────────────────────────────────────────────────
        if any(w in cmd for w in ["help", "kya kar sakte", "commands", "features"]):
            r = ("Sir, I understand: time, date, weather <city>, system status, "
                 "youtube <query>, google <query>, open <app>, joke, news, screenshot, "
                 "history, and free-form questions via AI. Say 'bye' to exit.")
            self.memory.append((raw, r)); return r

        # ── quit ───────────────────────────────────────────────────────────
        if any(w in cmd for w in ["bye", "exit", "band karo", "alvida", "quit", "shutdown"]):
            return "QUIT"

        # ── AI fallback (Ollama / OpenAI) ──────────────────────────────────
        ai = self.ai_response(raw)
        if ai is not None and ai.strip():
            self.memory.append((raw, ai)); return ai

        # ── default ────────────────────────────────────────────────────────
        r = (f"Sir, AI se baat nahi ho pa rahi. "
             f"Ollama chal raha hai? Terminal mein check karo: ollama list")
        self.memory.append((raw, r)); return r


# ══════════════════════════════════════════════════════════════════════════
#  PARTICLE SYSTEM
# ══════════════════════════════════════════════════════════════════════════
class Particle:
    def __init__(self, cx, cy):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(0.3, 1.2)
        r     = random.uniform(16, 155)
        self.x    = cx + math.cos(angle) * r
        self.y    = cy + math.sin(angle) * r
        self.vx   = math.cos(angle + math.pi/2) * speed * random.choice([-1, 1])
        self.vy   = math.sin(angle + math.pi/2) * speed * random.choice([-1, 1])
        self.life = random.randint(40, 120)
        self.max_life = self.life
        self.size = random.uniform(0.8, 2.2)

    def update(self):
        self.x += self.vx * 0.4
        self.y += self.vy * 0.4
        self.life -= 1

    @property
    def alpha(self):
        return self.life / self.max_life


# ══════════════════════════════════════════════════════════════════════════
#  JARVIS GUI
# ══════════════════════════════════════════════════════════════════════════
class JarvisApp:
    W, H  = 900, 700
    CX, CY = 290, 290          # canvas HUD centre
    CSIZE  = 580

    RINGS = [
        (20,  0.010,  0, 2.0, CYAN),
        (38, -0.006, 10, 0.9, CYAN_DK),
        (58,  0.014,  0, 0.6, CYAN),
        (76, -0.010,  8, 1.1, CYAN),
        (96,  0.007, 20, 0.7, CYAN_DK),
        (116,-0.005,  6, 1.4, CYAN),
        (132, 0.008, 28, 0.5, CYAN_DK),
        (148,-0.003,  0, 0.9, CYAN),
        (162, 0.004, 40, 0.4, CYAN_DK),
        (176,-0.002, 12, 0.7, CYAN),
    ]

    def __init__(self, root):
        self.root   = root
        self.brain  = JarvisBrain()
        self.speech_q: queue.Queue = queue.Queue()

        # animation state
        self.t            = 0.0
        self.voice_level  = 0.0
        self.target_level = 0.05
        self.listening    = False
        self.wake_mode    = False       # always-on wake-word
        self.scan_mode    = False
        self.scan_angle   = 0.0
        self.ring_off     = [random.uniform(0, math.tau) for _ in self.RINGS]
        self.pulse_waves  = []
        self.particles    = []
        self.waveform     = [0.0] * 64
        self.telemetry    = deque(maxlen=200)
        self.dot_angles   = [(random.uniform(0, math.tau),
                              [80,96,116,132,148][i % 5],
                              random.uniform(0.004, 0.012) * random.choice([-1,1]))
                             for i in range(28)]

        self._build_ui()
        self._start_telemetry()
        self._animate()

    # ── UI skeleton ────────────────────────────────────────────────────────
    def _build_ui(self):
        self.root.title("J.A.R.V.I.S  ·  Advanced AI Assistant  ·  v7.0")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.geometry(f"{self.W}x{self.H}+100+60")

        # ── left panel (HUD canvas) ────────────────────────────────────────
        left = tk.Frame(self.root, bg=BG, width=self.CSIZE, height=self.H)
        left.pack(side="left", fill="both")
        left.pack_propagate(False)

        tk.Label(left,
                 text="J.A.R.V.I.S   ·   ADVANCED INTELLIGENCE SYSTEM",
                 bg=BG, fg=CYAN_DK, font=("Courier", 8), pady=4).pack()

        self.cv = tk.Canvas(left, width=self.CSIZE, height=self.CSIZE - 40,
                            bg=BG, highlightthickness=0)
        self.cv.pack()

        # status row under canvas
        sf = tk.Frame(left, bg=BG)
        sf.pack(fill="x", padx=16)
        self.status_var = tk.StringVar(value="STANDBY")
        self.level_var  = tk.StringVar(value="LEVEL ── 00%")
        self.mode_var   = tk.StringVar(value="MODE ── OFFLINE")

        for var, col in [(self.status_var, CYAN),
                         (self.level_var,  CYAN_DK),
                         (self.mode_var,   ORANGE)]:
            tk.Label(sf, textvariable=var, bg=BG, fg=col,
                     font=("Courier", 8)).pack(side="left", padx=8)

        # ── right panel ────────────────────────────────────────────────────
        right = tk.Frame(self.root, bg=BG, width=self.W - self.CSIZE)
        right.pack(side="right", fill="both", expand=True)
        right.pack_propagate(False)

        tk.Label(right, text="NEURAL INTERFACE", bg=BG, fg=CYAN_DK,
                 font=("Courier", 9, "bold"), pady=6).pack()

        # conversation log
        log_frame = tk.Frame(right, bg=GREY, bd=0)
        log_frame.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        self.log = tk.Text(log_frame, bg="#040d14", fg=CYAN_DK,
                           font=("Courier", 9), state="disabled",
                           relief="flat", wrap="word", padx=8, pady=6,
                           selectbackground=CYAN_XD)
        sb = tk.Scrollbar(log_frame, command=self.log.yview, bg=BG)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("jarvis", foreground=CYAN)
        self.log.tag_configure("user",   foreground=GREEN)
        self.log.tag_configure("sys",    foreground=CYAN_DK)
        self.log.tag_configure("warn",   foreground=ORANGE)

        # waveform canvas
        self.wave_cv = tk.Canvas(right, width=310, height=48,
                                 bg="#040d14", highlightthickness=1,
                                 highlightbackground=CYAN_XD)
        self.wave_cv.pack(padx=10, pady=2)

        # text entry
        ef = tk.Frame(right, bg=BG)
        ef.pack(fill="x", padx=10, pady=4)
        self.input_var = tk.StringVar()
        self.entry = tk.Entry(ef, textvariable=self.input_var,
                              bg="#051520", fg=CYAN, insertbackground=CYAN,
                              font=("Courier", 10), relief="flat",
                              highlightbackground=CYAN_XD, highlightthickness=1)
        self.entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 6))
        self.entry.bind("<Return>", lambda e: self.send_text())

        bk = dict(bg=BG, fg=CYAN, activebackground=DIM,
                  activeforeground=WHITE, font=("Courier", 8),
                  relief="flat", highlightbackground=CYAN_DK,
                  highlightthickness=1, cursor="hand2",
                  padx=8, pady=5)
        tk.Button(ef, text="SEND ▶", command=self.send_text, **bk).pack(side="left")

        # button row
        bf = tk.Frame(right, bg=BG)
        bf.pack(fill="x", padx=10, pady=2)
        self.listen_btn = tk.Button(bf, text="⬤  MIC", command=self.toggle_listen, **bk)
        self.listen_btn.pack(side="left", padx=3)
        self.wake_btn = tk.Button(bf, text="◈  WAKE", command=self.toggle_wake, **bk)
        self.wake_btn.pack(side="left", padx=3)
        tk.Button(bf, text="◉  PULSE", command=self.do_pulse, **bk).pack(side="left", padx=3)
        tk.Button(bf, text="⬡  SCAN",  command=self.toggle_scan, **bk).pack(side="left", padx=3)

        # telemetry strip
        tk.Label(right, text="SYSTEM TELEMETRY", bg=BG, fg=CYAN_DK,
                 font=("Courier", 7)).pack()
        self.tele_cv = tk.Canvas(right, width=310, height=52,
                                 bg="#040d14", highlightthickness=1,
                                 highlightbackground=CYAN_XD)
        self.tele_cv.pack(padx=10, pady=(0, 4))

        # missing deps warning
        missing = []
        if not SR_OK:  missing.append("SpeechRecognition pyaudio")
        if not TTS_OK: missing.append("pyttsx3")
        if not PSUTIL_OK: missing.append("psutil")
        if missing:
            tk.Label(right, text="⚠  pip install " + " ".join(missing),
                     bg=BG, fg=ORANGE, font=("Courier", 7),
                     wraplength=290).pack()

        mode = self.brain.ai_mode
        if mode == "ollama":
            self.mode_var.set(f"MODE ── OLLAMA ({self.brain.ollama_model})")
        elif mode == "openai":
            self.mode_var.set("MODE ── OPENAI")
        else:
            self.mode_var.set("MODE ── OFFLINE")

        self._log("J.A.R.V.I.S v7.0 initialised. All systems nominal, Sir.", "sys")
        ai_msg = {"ollama": f"Ollama connected — model: {self.brain.ollama_model}",
                  "openai": "OpenAI connected.",
                  "offline": "No AI connected. Ollama install: https://ollama.com"}
        self._log(ai_msg[self.brain.ai_mode], "sys")
        self._log("Type a command or click MIC to speak.", "sys")

    # ── Logging ───────────────────────────────────────────────────────────
    def _log(self, msg, tag="sys"):
        prefix = {"sys": "  >  ", "jarvis": "JAR: ", "user": "YOU: ", "warn": "  !  "}[tag]
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{ts}] {prefix}{msg}\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    # ── TTS ───────────────────────────────────────────────────────────────
    def _speak(self, text: str):
        if not TTS_OK:
            return
        def _run():
            try:
                engine = pyttsx3.init()
                engine.setProperty("rate", 168)
                engine.setProperty("volume", 0.9)
                voices = engine.getProperty("voices")
                for v in voices:
                    if any(k in v.name.lower() for k in ["david", "male", "mark"]):
                        engine.setProperty("voice", v.id); break
                engine.say(text); engine.runAndWait()
            except Exception:
                pass
        threading.Thread(target=_run, daemon=True).start()

    # ── Handle command ─────────────────────────────────────────────────────
    def _handle(self, raw: str, from_voice=False):
        raw = raw.strip()
        if not raw:
            return
        self._log(raw, "user")
        self.target_level = 0.95
        self.root.after(900, lambda: setattr(self, "target_level", 0.08))

        def _bg():
            resp = self.brain.respond(raw)
            self.root.after(0, self._on_response, resp)

        threading.Thread(target=_bg, daemon=True).start()

    def _on_response(self, resp: str):
        if resp == "QUIT":
            self._log("Goodbye Sir. Shutting down.", "jarvis")
            self._speak("Goodbye Sir. Shutting down.")
            self.root.after(1800, self.root.destroy)
            return
        self._log(resp, "jarvis")
        self._speak(resp)
        # burst particles on response
        CX, CY = self.CX, self.CY
        for _ in range(12):
            self.particles.append(Particle(CX, CY))

    def send_text(self):
        cmd = self.input_var.get()
        self.input_var.set("")
        self._handle(cmd)

    # ── Voice ──────────────────────────────────────────────────────────────
    def toggle_listen(self):
        if not SR_OK:
            self._log("SpeechRecognition not installed!", "warn"); return
        if self.listening:
            self.listening = False
            self.listen_btn.configure(text="⬤  MIC")
            self.status_var.set("STANDBY")
        else:
            self.listening = True
            self.listen_btn.configure(text="◼  STOP")
            self.status_var.set("LISTENING")
            threading.Thread(target=self._listen_once, daemon=True).start()

    def _listen_once(self):
        rec = sr.Recognizer()
        mic = sr.Microphone()
        try:
            with mic as source:
                rec.adjust_for_ambient_noise(source, duration=0.4)
                audio = rec.listen(source, timeout=6, phrase_time_limit=8)
            text = rec.recognize_google(audio, language="hi-IN")
            self.root.after(0, self._handle, text, True)
        except sr.WaitTimeoutError:
            self.root.after(0, self._log, "Timeout — no speech detected.", "warn")
        except sr.UnknownValueError:
            self.root.after(0, self._log, "Could not understand audio.", "warn")
        except Exception as e:
            self.root.after(0, self._log, str(e), "warn")
        finally:
            self.root.after(0, self._done_listening)

    def _done_listening(self):
        self.listening = False
        if not self.wake_mode:
            self.listen_btn.configure(text="⬤  MIC")
            self.status_var.set("STANDBY")

    def toggle_wake(self):
        self.wake_mode = not self.wake_mode
        if self.wake_mode:
            self.wake_btn.configure(text="◈  WAKE ON")
            self._log("Always-on wake mode enabled. Say 'Hey Jarvis'.", "sys")
            threading.Thread(target=self._wake_loop, daemon=True).start()
        else:
            self.wake_btn.configure(text="◈  WAKE")
            self._log("Wake mode disabled.", "sys")

    def _wake_loop(self):
        rec = sr.Recognizer()
        mic = sr.Microphone()
        while self.wake_mode:
            try:
                with mic as source:
                    rec.adjust_for_ambient_noise(source, duration=0.3)
                    audio = rec.listen(source, timeout=3, phrase_time_limit=6)
                text = rec.recognize_google(audio, language="hi-IN")
                if self.brain.is_wake_word(text):
                    cmd = self.brain.strip_wake(text)
                    self.root.after(0, self.status_var.set, "ACTIVE")
                    self.root.after(0, self._handle, cmd or "hello", True)
            except Exception:
                pass

    # ── Buttons ────────────────────────────────────────────────────────────
    def do_pulse(self):
        for i in range(5):
            self.root.after(i * 160, lambda: self.pulse_waves.append(16))
        self._log("Arc pulse emitted.", "sys")

    def toggle_scan(self):
        self.scan_mode = not self.scan_mode
        if self.scan_mode:
            self.status_var.set("SCANNING")
            self._log("360° radar scan initiated.", "sys")
        else:
            self.status_var.set("STANDBY")
            self._log("Scan complete. No threats detected.", "sys")

    # ── Telemetry thread ───────────────────────────────────────────────────
    def _start_telemetry(self):
        def _run():
            while True:
                cpu = psutil.cpu_percent() if PSUTIL_OK else random.uniform(10, 60)
                self.telemetry.append(cpu)
                time.sleep(0.5)
        threading.Thread(target=_run, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════
    #  ANIMATION
    # ══════════════════════════════════════════════════════════════════════
    def _animate(self):
        self.t += 0.016

        # voice level smoothing
        self.voice_level += (self.target_level - self.voice_level) * 0.10

        # waveform
        for i in range(len(self.waveform)):
            noise = (math.sin(self.t * 6 + i * 0.4) * 0.5 + 0.5) * self.voice_level
            self.waveform[i] = self.waveform[i] * 0.7 + noise * 0.3

        # ring offsets
        for i in range(len(self.ring_off)):
            self.ring_off[i] += self.RINGS[i][1]

        # scan
        if self.scan_mode:
            self.scan_angle += 0.025

        # pulse waves
        self.pulse_waves = [r + 2.2 for r in self.pulse_waves if r < 185]

        # particles
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.update()
        if random.random() < 0.12 + self.voice_level * 0.3:
            self.particles.append(Particle(self.CX, self.CY))

        # dot angles
        for i, (a, r, s) in enumerate(self.dot_angles):
            self.dot_angles[i] = (a + s, r, s)

        self._draw_hud()
        self._draw_waveform()
        self._draw_telemetry()

        pct = int(self.voice_level * 100)
        self.level_var.set(f"LEVEL ── {pct:02d}%")
        self.root.after(16, self._animate)

    # ── HUD drawing ────────────────────────────────────────────────────────
    def _draw_hud(self):
        cv = self.cv
        cv.delete("all")
        CX, CY = self.CX, self.CY
        t = self.t
        lv = self.voice_level

        # radial glow
        for ri, alpha in [(180, 0.03), (140, 0.05), (90, 0.07)]:
            c = blend(CYAN, alpha)
            cv.create_oval(CX-ri, CY-ri, CX+ri, CY+ri,
                           fill=c, outline="")

        # crosshairs
        for angle in [0, math.pi/4, math.pi/2, 3*math.pi/4]:
            x1 = CX + math.cos(angle) * 185
            y1 = CY + math.sin(angle) * 185
            x2 = CX - math.cos(angle) * 185
            y2 = CY - math.sin(angle) * 185
            cv.create_line(x1, y1, x2, y2,
                           fill=blend(CYAN, 0.08), width=1,
                           dash=(3, 14))

        # tick marks
        for i in range(90):
            a = (i / 90) * math.tau
            length = 10 if i % 9 == 0 else 6 if i % 3 == 0 else 3
            r_in = 178
            alpha = 0.7 if i % 9 == 0 else 0.3
            x1 = CX + math.cos(a) * r_in
            y1 = CY + math.sin(a) * r_in
            x2 = CX + math.cos(a) * (r_in + length)
            y2 = CY + math.sin(a) * (r_in + length)
            cv.create_line(x1, y1, x2, y2, fill=blend(CYAN, alpha), width=1)

        # pulse waves
        for r in self.pulse_waves:
            alpha = (1 - r / 185) * 0.8
            cv.create_oval(CX-r, CY-r, CX+r, CY+r,
                           outline=blend(CYAN, alpha), width=1)

        # scan sweep
        if self.scan_mode:
            for i in range(40):
                a = self.scan_angle - (i / 40) * 0.9
                alpha = (1 - i/40) * 0.30
                col = blend(CYAN, alpha)
                x = CX + math.cos(a) * 176
                y = CY + math.sin(a) * 176
                cv.create_line(CX, CY, x, y, fill=col, width=max(1, 3 - i//14))
            # leading edge
            x2 = CX + math.cos(self.scan_angle) * 176
            y2 = CY + math.sin(self.scan_angle) * 176
            cv.create_line(CX, CY, x2, y2, fill=CYAN, width=1)

        # rings
        for idx, (r, speed, dashes, width, col) in enumerate(self.RINGS):
            tilt = math.sin(t * 0.3 + idx * 0.5) * 0.12   # subtle 3-D tilt
            rx = r
            ry = r * (1 - abs(tilt) * 0.15)
            if dashes == 0:
                cv.create_oval(CX-rx, CY-ry, CX+rx, CY+ry,
                               outline=blend(col, 0.55 + lv*0.3),
                               width=width + lv * 0.5)
            else:
                self._dashed_ellipse(cv, CX, CY, rx, ry, dashes,
                                     self.ring_off[idx], col, width)

        # 6-spoke arms
        for i in range(6):
            a = (i / 6) * math.tau + t * 0.12
            px = CX + math.cos(a + math.pi/2) * 7
            py = CY + math.sin(a + math.pi/2) * 7
            ex = CX + math.cos(a) * 58
            ey = CY + math.sin(a) * 58
            qx = CX + math.cos(a - math.pi/2) * 7
            qy = CY + math.sin(a - math.pi/2) * 7
            cv.create_line(px, py, ex, ey, qx, qy,
                           fill=blend(CYAN, 0.28), width=1)

        # orbit dots
        for (a, r, _) in self.dot_angles:
            x = CX + math.cos(a) * r
            y = CY + math.sin(a) * r
            cv.create_oval(x-2, y-2, x+2, y+2, fill=WHITE, outline="")

        # particles
        for p in self.particles:
            col = blend(CYAN, p.alpha * 0.9)
            s = p.size
            cv.create_oval(p.x-s, p.y-s, p.x+s, p.y+s, fill=col, outline="")

        # voice bars
        bars = 48
        inner = 22
        for i in range(bars):
            a = (i / bars) * math.tau
            wave = (math.sin(t * 9 + i * 0.65) * 0.5 + 0.5) * lv * 1.8
            outer = inner + (42 + lv * 22 - inner) * max(0.1, wave)
            x1 = CX + math.cos(a) * inner
            y1 = CY + math.sin(a) * inner
            x2 = CX + math.cos(a) * outer
            y2 = CY + math.sin(a) * outer
            cv.create_line(x1, y1, x2, y2,
                           fill=blend(CYAN, 0.5 + lv*0.5), width=1)

        # core glow layers
        pulse = 1 + math.sin(t * 3.5) * 0.07 * (1 + lv * 3)
        for ri, a in [(22, 0.15), (15, 0.30), (10, 0.55)]:
            col = blend(CYAN, a)
            cv.create_oval(CX - ri*pulse, CY - ri*pulse,
                           CX + ri*pulse, CY + ri*pulse,
                           fill=col, outline="")
        # core ring
        rc = 14 * pulse
        cv.create_oval(CX-rc, CY-rc, CX+rc, CY+rc, outline=CYAN, width=2)
        # bright centre
        cv.create_oval(CX-4, CY-4, CX+4, CY+4, fill=WHITE, outline="")

        # HUD data overlays
        cv.create_text(10, 10,
                       text=f"SYS: {self.status_var.get()}",
                       fill=blend(CYAN, 0.6), font=("Courier", 8), anchor="nw")
        now = datetime.datetime.now().strftime("%H:%M:%S")
        cv.create_text(self.CSIZE - 10, 10,
                       text=now,
                       fill=blend(CYAN, 0.6), font=("Courier", 8), anchor="ne")
        cv.create_text(10, self.CSIZE - 50,
                       text=f"VL: {int(lv*100):03d}%",
                       fill=blend(CYAN, 0.5), font=("Courier", 8), anchor="nw")
        cv.create_text(self.CSIZE - 10, self.CSIZE - 50,
                       text="J.A.R.V.I.S",
                       fill=blend(CYAN, 0.5), font=("Courier", 8), anchor="ne")

    def _dashed_ellipse(self, cv, cx, cy, rx, ry, n, offset, col, w):
        step = math.tau / (n * 2)
        for i in range(n):
            a0 = offset + i * 2 * step
            a1 = a0 + step
            pts = []
            for j in range(17):
                a = a0 + (a1 - a0) * j / 16
                pts += [cx + math.cos(a) * rx, cy + math.sin(a) * ry]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=blend(col, 0.55), width=w, smooth=True)

    # ── Waveform ───────────────────────────────────────────────────────────
    def _draw_waveform(self):
        cv = self.wave_cv
        cv.delete("all")
        W, H = 310, 48
        mid = H // 2
        n = len(self.waveform)
        step = W / n
        pts = []
        for i, v in enumerate(self.waveform):
            x = i * step
            y = mid - v * (mid - 4)
            pts += [x, y]
        # mirror
        for i, v in enumerate(reversed(self.waveform)):
            x = (n - 1 - i) * step
            y = mid + v * (mid - 4)
            pts += [x, y]
        if len(pts) >= 4:
            cv.create_polygon(*pts, fill=blend(CYAN, 0.15), outline="")
            cv.create_line(*pts[:len(pts)//2 * 2],
                           fill=CYAN, width=1, smooth=True)
        cv.create_line(0, mid, W, mid, fill=blend(CYAN, 0.15), width=1)

    # ── Telemetry ──────────────────────────────────────────────────────────
    def _draw_telemetry(self):
        cv = self.tele_cv
        cv.delete("all")
        W, H = 310, 52
        data = list(self.telemetry)
        if not data:
            return
        n = min(len(data), W)
        data = data[-n:]
        step = W / max(n, 1)
        pts = []
        for i, v in enumerate(data):
            x = i * step
            y = H - 4 - (v / 100) * (H - 8)
            pts += [x, y]
        if len(pts) >= 4:
            fill_pts = [0, H] + pts + [pts[-2], H]
            cv.create_polygon(*fill_pts, fill=blend(CYAN, 0.07), outline="")
            cv.create_line(*pts, fill=CYAN_DK, width=1, smooth=True)

        # labels
        cv.create_text(4, 4, text="CPU %", fill=blend(CYAN, 0.5),
                       font=("Courier", 7), anchor="nw")
        if data:
            cv.create_text(W - 4, 4, text=f"{data[-1]:.0f}%",
                           fill=CYAN, font=("Courier", 7), anchor="ne")


# ══════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════
def main():
    print("""
  ╔══════════════════════════════════════════════════╗
  ║    J.A.R.V.I.S  Advanced Python Assistant       ║
  ╠══════════════════════════════════════════════════╣
  ║  For AI responses:  export OPENAI_API_KEY=...   ║
  ║  Required:  pip install SpeechRecognition        ║
  ║                       pyttsx3 pyaudio            ║
  ║                       psutil requests            ║
  ╚══════════════════════════════════════════════════╝
""")
    root = tk.Tk()
    app  = JarvisApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
