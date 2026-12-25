 # AKPAR AI — Pydroid 3 үчүн жасалма интеллект чаты
# Керектүү китепкана: kivy (Pydroid -> Pip -> kivy)
import json, math, os, random, threading, urllib.request, urllib.error
from datetime import date
import certifi
os.environ["SSL_CERT_FILE"] = certifi.where()

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

Window.softinput_mode = "below_target"
Window.clearcolor = (0.04, 0.03, 0.12, 1)

KEY_FILE = "tonii_key.txt"
MODELS = ["gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"]
SYSTEM = ("Сенин атың AKPAR AI. Акылдуу, жылуу жардамчысың. "
          "Колдонуучу кайсы тилде жазса, ошол тилде жооп бер. "
          "Жооп толук, так жана текшерилген болсун, сабаттуу жаз. "
          "Фактыларды издөө аркылуу текшер, эсепти кадам-кадам чыгар. "
          "Суроо түшүнүксүз болсо, тактап сура.")


def ask_gemini(key, history):
    system = (SYSTEM + " Бүгүнкү күн: " + date.today().isoformat()
              + ". Так билбесең, ойлоп таппай, ачык айт.")
    error = "Белгисиз ката"
    # адегенде Google издөөсү менен, болбосо издөөсүз
    for search in (True, False):
        for model in MODELS:
            payload = {"system_instruction": {"parts": [{"text": system}]},
                       "contents": history}
            if search:
                payload["tools"] = [{"google_search": {}}]
            url = ("https://generativelanguage.googleapis.com/v1beta/models/"
                   + model + ":generateContent")
            req = urllib.request.Request(url, json.dumps(payload).encode(), {
                "Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.load(r)
                parts = data["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts)
                meta = data["candidates"][0].get("groundingMetadata", {})
                names = [c["web"].get("title", "")
                         for c in meta.get("groundingChunks", []) if "web" in c]
                if names:
                    text += "\n\nБулактар: " + ", ".join(list(dict.fromkeys(names))[:4])
                if not search:
                    text += "\n\n(Издөөсүз жооп: маалымат эски болушу мүмкүн.)"
                return True, text
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 403) and not search:
                    return False, "Ачкыч туура эмес окшойт. «Ачкыч» баскычын басып, кайра киргиз."
                error = ("Лимит бүттү, бир аздан кийин жаз." if e.code == 429
                         else "Сервер катасы: %s" % e.code)
            except (KeyError, IndexError):
                error = "Жооп бош келди, суроону башкача жаз."
            except Exception as e:
                error = "Интернетти текшер. (%s)" % e
    return False, error


class Orb(Widget):
    """Жандуу жаркыраган шар: ойлонгондо тезирээк согот."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.t = 0
        self.busy = False
        self.stars = [(random.random(), random.random(), random.random() * 6)
                      for _ in range(45)]
        Clock.schedule_interval(self.draw, 1 / 30)

    def draw(self, dt):
        self.t += dt * (5 if self.busy else 1.5)
        cx, cy = self.center
        base = self.height * 0.22 * (1 + 0.08 * math.sin(self.t * 2))
        self.canvas.clear()
        with self.canvas:
            for x, y, ph in self.stars:
                Color(1, 1, 1, 0.25 + 0.25 * math.sin(self.t + ph))
                Ellipse(pos=(self.x + x * self.width, self.y + y * self.height),
                        size=(dp(2), dp(2)))
            for i in range(9, 0, -1):
                r = base * (1 + i * 0.13)
                Color(0.25 + i * 0.05, 0.75 - i * 0.06, 1, 0.07)
                Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))
            Color(0.35, 0.85, 1, 0.95)
            Ellipse(pos=(cx - base, cy - base), size=(base * 2, base * 2))
            Color(1, 1, 1, 0.6)
            Ellipse(pos=(cx - base * 0.55, cy + base * 0.05),
                    size=(base * 0.6, base * 0.6))
            for k in range(3):
                Color(0.75, 0.5, 1, 0.7)
                a = (self.t * 50 + k * 120) % 360
                Line(circle=(cx, cy, base * (1.4 + k * 0.22), a, a + 110),
                     width=dp(1.4))


class Bubble(Label):
    def __init__(self, text, mine, **kw):
        super().__init__(text=text, font_size=sp(16), size_hint_y=None,
                         halign="left", valign="middle",
                         padding=(dp(14), dp(12)), **kw)
        with self.canvas.before:
            Color(*((0.36, 0.22, 0.75, 1) if mine else (0.10, 0.16, 0.32, 1)))
            self.bg = RoundedRectangle(radius=[dp(18)])
        self.bind(width=lambda *a: setattr(self, "text_size", (self.width, None)),
                  texture_size=lambda *a: setattr(self, "height", self.texture_size[1]),
                  pos=self.redraw, size=self.redraw)

    def redraw(self, *a):
        self.bg.pos, self.bg.size = self.pos, self.size


def button(text, color, action, width):
    b = Button(text=text, size_hint_x=None, width=dp(width), font_size=sp(14),
               background_normal="", background_color=color)
    b.bind(on_release=lambda *a: action())
    return b


class AkparApp(App):
    def build(self):
        self.history, self.last, self.busy = [], "", False
        self.key = ""
        if os.path.exists(KEY_FILE):
            with open(KEY_FILE) as f:
                self.key = f.read().strip()

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        top.add_widget(Label(text="AKPAR AI", font_size=sp(18), bold=True,
                             color=(0.55, 0.9, 1, 1)))
        dark = (0.16, 0.14, 0.34, 1)
        top.add_widget(button("Көчүрүү", dark, lambda: Clipboard.copy(self.last), 80))
        top.add_widget(button("Тазалоо", dark, self.clear, 75))
        top.add_widget(button("Ачкыч", dark, self.reset_key, 65))
        root.add_widget(top)

        self.orb = Orb(size_hint_y=0.28)
        root.add_widget(self.orb)

        self.chat = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.chat.bind(minimum_height=self.chat.setter("height"))
        self.scroll = ScrollView()
        self.scroll.add_widget(self.chat)
        root.add_widget(self.scroll)

        bottom = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        self.entry = TextInput(multiline=False, font_size=sp(17),
                               background_color=(0.92, 0.94, 1, 1),
                               padding=(dp(12), dp(16)))
        self.entry.bind(on_text_validate=lambda *a: self.send())
        bottom.add_widget(self.entry)
        bottom.add_widget(button("Жөнөт", (0.1, 0.62, 0.85, 1), self.send, 90))
        root.add_widget(bottom)
        self.greet()
        return root

    def add(self, text, mine=False):
        bubble = Bubble(text, mine)
        self.chat.add_widget(bubble)
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.2)
        return bubble

    def greet(self):
        if self.key:
            self.add("Салам! Мен AKPAR AI болом. Эмне жөнүндө сүйлөшөбүз?")
            self.entry.hint_text = "Суроо жаз..."
        else:
            self.add("Салам! Алгач aistudio.google.com сайтынан акысыз API ачкыч ал, "
                     "аны төмөнгө чаптап, «Жөнөт» бас.")
            self.entry.hint_text = "API ачкыч..."

    def clear(self):
        if self.busy:
            return
        self.history.clear()
        self.chat.clear_widgets()
        self.greet()

    def reset_key(self):
        if not self.busy:
            self.key = ""
            self.clear()

    def send(self):
        text = self.entry.text.strip()
        if not text or self.busy:
            return
        self.entry.text = ""
        if not self.key:
            self.key = text
            with open(KEY_FILE, "w") as f:
                f.write(text)
            self.clear()
            return
        self.add(text, mine=True)
        self.history.append({"role": "user", "parts": [{"text": text}]})
        self.busy = self.orb.busy = True
        wait = self.add("Ойлонуп жатам...")
        key, history = self.key, list(self.history[-20:])
        if history[0]["role"] != "user":
            history = history[1:]

        def work():
            ok, answer = ask_gemini(key, history)
            Clock.schedule_once(lambda dt: self.done(wait, ok, answer))
        threading.Thread(target=work, daemon=True).start()

    def done(self, wait, ok, answer):
        self.busy = self.orb.busy = False
        self.chat.remove_widget(wait)
        self.add(answer)
        if ok:
            self.last = answer
            self.history.append({"role": "model", "parts": [{"text": answer}]})
        else:
            self.history.pop()


AkparApp().run()
[25.12, 21:45] Абдыразак: [app]
title = AKPAR AI
package.name = akparai
package.domain = org.akpar
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy==2.3.0,certifi,openssl
orientation = portrait
android.permissions = INTERNET
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
[25.12, 21:45] Абдыразак: name: APK
on: [push, workflow_dispatch]
jobs:
  build:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with: {distribution: temurin, java-version: '17'}
      - uses: actions/setup-python@v5
        with: {python-version: '3.11'}
      - run: |
          sudo apt-get update
          sudo apt-get install -y zip unzip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libtinfo5 cmake libffi-dev libssl-dev automake autopoint gettext
          pip install buildozer cython==0.29.36 setuptools
      - run: yes | buildozer android debug
      - uses: actions/upload-artifact@v4
        with: {name: AKPAR-AI, path: bin/*.apk}
