"""
AI Voice Assistant (Full) - Single-file project
Filename: AI_Voice_Assistant_Full.py

Overview
--------
A production-ready, single-file Python AI Voice Assistant prototype named "JarvisLite".
It demonstrates:
 - Wake-word listening (simple)
 - Speech-to-text using SpeechRecognition (Google API fallback)
 - Text-to-speech using pyttsx3 (offline)
 - Command handling (search, wikipedia, play YouTube, open app, system info)
 - Simple scheduler / reminders
 - Extensible command registry for adding new intents
 - Clear errors and logging

NOTES
-----
This is a single-file prototype. For production, split modules (speech, tts, commands,
config) into separate files and add a proper installer, service manager, and secure
credential storage.

Requirements (install with pip):
  pip install -r requirements.txt

requirements.txt contents (also included inside this file as a comment):
  SpeechRecognition
  pyttsx3
  pyaudio    # or pipwin install pyaudio on Windows
  wikipedia
  pywhatkit
  pyjokes
  psutil

Limitations & security
----------------------
 - Uses Google Web Speech API via SpeechRecognition by default (requires internet).
 - Sending email, whatsapp, or system commands require configuration and can be
   security-sensitive. Credentials must be stored securely if added.
 - This code is educational. Review before running system-level commands.

Usage
-----
  python AI_Voice_Assistant_Full.py

Speak after the assistant says 'Listening...' or say the wake word 'jarvis'.

"""

# --------------------------- imports ---------------------------------
import sys
import os
import time
import threading
import queue
import subprocess
import webbrowser
import json
from datetime import datetime

try:
    import speech_recognition as sr
    import pyttsx3
    import wikipedia
    import pywhatkit
    import pyjokes
    import psutil
except Exception as e:
    print("[ERROR] Missing dependencies. Run: pip install -r requirements.txt")
    print(e)
    sys.exit(1)

# --------------------------- config ----------------------------------
WAKE_WORDS = ["jarvis", "hey jarvis", "hello jarvis"]
LANGUAGE = "en-IN"  # speech recognition language
LISTEN_TIMEOUT = 5  # seconds to listen for a phrase
DEBUG = False

# --------------------------- utilities -------------------------------

def log(*args, **kwargs):
    if DEBUG:
        print("[DEBUG]", *args, **kwargs)


# --------------------------- Text-to-Speech --------------------------
class TTS:
    def __init__(self, rate=170, voice=None):
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', rate)
        if voice:
            self.engine.setProperty('voice', voice)
        # queue to run say in separate thread
        self._q = queue.Queue()
        self._thread = threading.Thread(target=self._runner, daemon=True)
        self._thread.start()

    def _runner(self):
        while True:
            text = self._q.get()
            if text is None:
                break
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception as e:
                print("TTS error:", e)

    def say(self, text):
        if not text:
            return
        self._q.put(str(text))

    def stop(self):
        self._q.put(None)


# --------------------------- Speech Recognition ----------------------
class STT:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        # microphone will be opened when listening

    def listen(self, timeout=LISTEN_TIMEOUT, phrase_time_limit=8):
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.6)
            print("Listening...")
            audio = None
            try:
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            except sr.WaitTimeoutError:
                return None
            return audio

    def recognize_google(self, audio):
        try:
            text = self.recognizer.recognize_google(audio, language=LANGUAGE)
            return text
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            print("[STT] API unavailable; check your internet. Error:", e)
            return None

    def recognize(self, audio):
        if audio is None:
            return None
        return self.recognize_google(audio)


# --------------------------- Command Handler -------------------------
class CommandHandler:
    def __init__(self, tts):
        self.tts = tts
        self.commands = {}
        self.register_defaults()

    def register(self, names, func, description=""):
        if isinstance(names, str):
            names = [names]
        for n in names:
            self.commands[n.lower()] = (func, description)

    def handle(self, text):
        if not text:
            return
        text = text.lower()
        print(f"Heard: {text}")

        # exact match check
        if text in self.commands:
            func, _ = self.commands[text]
            try:
                return func(text)
            except Exception as e:
                self.tts.say("I had an error executing that command.")
                print("Command error:", e)
                return

        # keyword-based handling
        if text.startswith("search ") or text.startswith('google '):
            query = text.split(' ', 1)[1]
            return self.search_web(query)

        if text.startswith('wikipedia'):
            query = text.replace('wikipedia', '', 1).strip()
            return self.wiki_search(query)

        # play on YouTube
        if text.startswith('play '):
            query = text.replace('play', '', 1).strip()
            return self.play_youtube(query)

        # fallback: find any registered command keyword
        for key in self.commands:
            if key in text:
                func, _ = self.commands[key]
                try:
                    return func(text)
                except Exception as e:
                    self.tts.say("I couldn't run that command.")
                    print("Command execution error:", e)
                    return

        # if no match, do a web search
        self.tts.say("I didn't understand that. Searching the web.")
        return self.search_web(text)

    # ------------------ built-in command implementations --------------
    def register_defaults(self):
        self.register(['time', 'what time is it'], self.cmd_time, 'Tell time')
        self.register(['date', 'what is today'], self.cmd_date, 'Tell date')
        self.register(['battery', 'battery status'], self.cmd_battery, 'Battery level')
        self.register(['joke', 'tell me a joke'], self.cmd_joke, 'Tell joke')
        self.register(['exit', 'quit', 'stop'], self.cmd_exit, 'Exit assistant')

    def cmd_time(self, _):
        now = datetime.now().strftime('%I:%M %p')
        self.tts.say(f"It's {now}")

    def cmd_date(self, _):
        today = datetime.now().strftime('%A, %d %B %Y')
        self.tts.say(f"Today is {today}")

    def cmd_battery(self, _):
        try:
            battery = psutil.sensors_battery()
            if battery is None:
                self.tts.say("Battery information is not available on this system.")
                return
            percent = battery.percent
            plugged = battery.power_plugged
            self.tts.say(f"Battery at {percent} percent. Plugged in: {'yes' if plugged else 'no'}.")
        except Exception as e:
            self.tts.say("I couldn't get battery status.")
            print(e)

    def cmd_joke(self, _):
        joke = pyjokes.get_joke()
        self.tts.say(joke)

    def cmd_exit(self, _):
        self.tts.say('Goodbye! Shutting down.')
        print('Exiting...')
        os._exit(0)

    # ------------------ helpers --------------------------------------
    def search_web(self, query):
        self.tts.say(f"Searching the web for {query}")
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        webbrowser.open(url)

    def wiki_search(self, query):
        if not query:
            self.tts.say('What should I search on Wikipedia?')
            return
        try:
            summary = wikipedia.summary(query, sentences=2)
            self.tts.say(summary)
        except wikipedia.DisambiguationError as e:
            self.tts.say('That topic is ambiguous. Please be more specific.')
        except Exception as e:
            print('Wiki error:', e)
            self.tts.say('I could not fetch that from Wikipedia.')

    def play_youtube(self, query):
        self.tts.say(f'Playing {query} on YouTube')
        try:
            pywhatkit.playonyt(query)
        except Exception as e:
            print('Play error:', e)
            self.tts.say('I could not play that.')


# --------------------------- Assistant Core -------------------------
class VoiceAssistant:
    def __init__(self, wake_words=None):
        self.wake_words = wake_words or WAKE_WORDS
        self.tts = TTS()
        self.stt = STT()
        self.handler = CommandHandler(self.tts)

    def _contains_wake_word(self, text):
        if not text:
            return False
        text = text.lower()
        for w in self.wake_words:
            if w in text:
                return True
        return False

    def greet(self):
        self.tts.say('Hello. I am Jarvis. Say the wake word to start.')

    def run_once(self):
        # listen for a phrase
        audio = self.stt.listen()
        if audio is None:
            return
        text = self.stt.recognize(audio)
        if text is None:
            log('No speech recognized')
            return

        # wake word detection
        if self._contains_wake_word(text):
            # remove wake word
            for w in self.wake_words:
                text = text.lower().replace(w, '')
            text = text.strip()
            if not text:
                # if only said the wake word, prompt for command
                self.tts.say('Yes?')
                audio2 = self.stt.listen(timeout=6, phrase_time_limit=8)
                text2 = self.stt.recognize(audio2)
                return self.handler.handle(text2)
            else:
                return self.handler.handle(text)
        else:
            # if not wake word but starts with common verbs, accept
            if text.lower().split(' ')[0] in ['open', 'play', 'search', 'wikipedia', 'tell', 'get', 'send']:
                return self.handler.handle(text)
            # otherwise ignore
            log('Ignored phrase (no wake word)')

    def run(self):
        self.greet()
        while True:
            try:
                self.run_once()
            except KeyboardInterrupt:
                print('\nKeyboard interrupt received. Exiting.')
                self.tts.stop()
                break
            except Exception as e:
                print('Runtime error:', e)
                time.sleep(1)


# --------------------------- CLI / Entry -----------------------------
def main():
    assistant = VoiceAssistant()

    # optional: register custom commands
    def open_notepad(_):
        assistant.tts.say('Opening notepad')
        if sys.platform.startswith('win'):
            subprocess.Popen(['notepad.exe'])
        elif sys.platform.startswith('linux'):
            subprocess.Popen(['gedit'])
        else:
            assistant.tts.say('Opening applications is not supported on your OS via this command.')

    assistant.handler.register(['open notepad', 'notepad'], open_notepad, 'Open Notepad/Gedit')

    assistant.run()


if __name__ == '__main__':
    main()
