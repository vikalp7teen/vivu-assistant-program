import datetime
import hashlib
import os
import platform
import random
import re
import shutil
import smtplib
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, simpledialog
import webbrowser
import json
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import quote_plus

try:
    import requests
except ImportError:
    requests = None

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    
    
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import wikipedia
except ImportError:
    wikipedia = None

try:
    from PIL import ImageGrab, Image
except ImportError:
    ImageGrab = None
    Image = None

try:
    import pytesseract  # pyright: ignore[reportMissingImports]
except ImportError:
    pytesseract = None

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from googletrans import Translator
except ImportError:
    Translator = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import pyperclip
except ImportError:
    pyperclip = None

try:
    import pyautogui
except ImportError:
    pyautogui = None

try:
    import screen_brightness_control as sbc
except ImportError:
    sbc = None

try:
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
except ImportError:
    AudioUtilities = None
    IAudioEndpointVolume = None
    cast = None
    POINTER = None
    CLSCTX_ALL = None

APP_TITLE = "Sankalp"
NOTES_FILE = "sankalp_notes.txt"
USER_MEMORY_FILE = "sankalp_memory.json"
TASKS_FILE = "sankalp_tasks.json"
REMINDERS_FILE = "sankalp_reminders.json"

class DesktopAssistant:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("520x560")
        self.root.resizable(False, False)

        self.voice_engine = None
        self.recognizer = None
        self.wake_word_active = False
        self.screen_record_process = None
        self.user_memory = self._load_user_memory()
        self.reminders = self.user_memory.get("reminders", [])
        self.tasks = self.user_memory.get("tasks", [])
        self.custom_commands = self.user_memory.get("custom_commands", {})
        self.password_hash = self.user_memory.get("password_hash")
        self._init_voice_support()

        # If speech recognition is available, enable wake-word listener on startup
        if self.recognizer:
            self.wake_word_active = True
            threading.Thread(target=self._wake_word_listener, daemon=True).start()
            try:
                self._display_message("assistant", "Voice input enabled. Say 'Sankalp' to wake me or click 'Voice Command'.")
                self._speak("Voice input enabled. Say Sankalp to wake me.")
            except Exception:
                pass

        self._build_gui()
        greeting_intro = "Hello I am Sankalp Tripathi, am here to help you."
        greeting_prompt = "What can I help you sir ?"
        self._display_message("assistant", greeting_intro)
        self._speak(greeting_intro)
        self._display_message("assistant", greeting_prompt)
        self._speak(greeting_prompt)

    def _build_gui(self):
        self.chat_area = tk.Text(self.root, wrap=tk.WORD, state=tk.DISABLED, bg="#1e1e1e", fg="#f1f1f1", padx=10, pady=10)
        self.chat_area.place(x=10, y=10, width=500, height=380)

        self.entry_var = tk.StringVar()
        self.entry_field = tk.Entry(self.root, textvariable=self.entry_var, font=("Arial", 12))
        self.entry_field.place(x=10, y=405, width=380, height=35)
        self.entry_field.bind("<Return>", self._on_enter)

        self.send_button = tk.Button(self.root, text="Send", command=self._on_enter, bg="#0a74da", fg="white", font=("Arial", 11, "bold"))
        self.send_button.place(x=400, y=405, width=110, height=35)

        self.note_button = tk.Button(self.root, text="Save Note", command=self._save_note, bg="#262626", fg="white", font=("Arial", 10))
        self.note_button.place(x=10, y=455, width=120, height=40)

        self.help_button = tk.Button(self.root, text="Help", command=self._show_help, bg="#262626", fg="white", font=("Arial", 10))
        self.help_button.place(x=140, y=455, width=120, height=40)

        self.clear_button = tk.Button(self.root, text="Clear Chat", command=self._clear_chat, bg="#262626", fg="white", font=("Arial", 10))
        self.clear_button.place(x=270, y=455, width=120, height=40)

        self.voice_button = tk.Button(self.root, text="Voice Command", command=self._listen_for_voice, bg="#262626", fg="white", font=("Arial", 10))
        self.voice_button.place(x=400, y=455, width=110, height=40)

        self.wake_button = tk.Button(self.root, text="Wake Word", command=self._wake_word_button, bg="#0a74da", fg="white", font=("Arial", 10, "bold"))
        self.wake_button.place(x=10, y=505, width=120, height=40)

    def _display_message(self, sender: str, message: str):
        self.chat_area.configure(state=tk.NORMAL)
        prefix = "You: " if sender == "user" else "Assistant: "
        self.chat_area.insert(tk.END, f"{prefix}{message}\n\n")
        self.chat_area.configure(state=tk.DISABLED)
        self.chat_area.see(tk.END)

    def _init_voice_support(self):
        if pyttsx3:
            try:
                self.voice_engine = pyttsx3.init()
                self.voice_engine.setProperty("rate", 155)
            except Exception:
                self.voice_engine = None

        if sr:
            try:
                self.recognizer = sr.Recognizer()
            except Exception:
                self.recognizer = None

    def _speak(self, text: str):
        if not text:
            return
        if self.voice_engine:
            try:
                self.voice_engine.say(text)
                self.voice_engine.runAndWait()
            except Exception:
                self.voice_engine = None

    def _listen_for_voice(self):
        if not self.recognizer:
            self._display_message(
                "assistant",
                "Voice command support is not installed. Install SpeechRecognition and a microphone driver, then restart."
            )
            return

        self._display_message("assistant", "Listening for your command now. Please speak clearly.")
        threading.Thread(target=self._voice_thread, daemon=True).start()

    def _voice_thread(self):
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
                audio = self.recognizer.listen(source, timeout=6, phrase_time_limit=8)

            voice_text = self.recognizer.recognize_google(audio)
            self.entry_var.set("")
            self._display_message("user", voice_text)
            self._respond(voice_text)
        except sr.UnknownValueError:
            error_message = "Sorry, I did not understand that. Please try again."
            self._display_message("assistant", error_message)
            self._speak(error_message)
        except sr.RequestError as exc:
            error_message = f"Speech service error: {exc}"
            self._display_message("assistant", error_message)
            self._speak("Speech recognition service error.")
        except Exception as exc:
            error_message = f"Voice input error: {exc}"
            self._display_message("assistant", error_message)
            self._speak("Voice input error occurred.")

    def _on_enter(self, event=None):
        user_input = self.entry_var.get().strip()
        if not user_input:
            return
        self.entry_var.set("")
        self._display_message("user", user_input)
        threading.Thread(target=self._respond, args=(user_input,), daemon=True).start()

    def _respond(self, user_input: str):
        normalized = user_input.lower()

        if any(word in normalized for word in ["hello", "hi", "hey"]):
            response = "Hi there! How can I help you today?"
        elif "time" in normalized:
            now = datetime.datetime.now().strftime("%H:%M:%S")
            response = f"The current time is {now}."
        elif "date" in normalized:
            today = datetime.datetime.now().strftime("%A, %B %d, %Y")
            response = f"Today is {today}."
        elif normalized.startswith("play "):
            query = user_input[5:].strip()
            if query.lower().endswith(" song"):
                query = query[:-5].strip()
            if query:
                response = self._play_youtube_song(query)
            else:
                response = "Please tell me which song or audio you want to play. For example: play Shape of You."
        elif normalized.startswith("download "):
            item = user_input[9:].strip()
            if item:
                download_query = item
                if not any(word in download_query.lower() for word in ["download", "app", "file", "setup", "installer"]):
                    download_query = f"download {download_query}"
                search_url = f"https://www.google.com/search?q={download_query.replace(' ', '+')}"
                webbrowser.open(search_url)
                response = f"Opening download link search for {item}."
            else:
                response = "Please tell me what file or app you want to download."
        elif "open google" in normalized:
            webbrowser.open("https://www.google.com")
            response = "Opening Google in your web browser."
        elif "open youtube" in normalized:
            webbrowser.open("https://www.youtube.com")
            response = "Opening YouTube."
        elif "google search for" in normalized or "search google for" in normalized:
            search = normalized.replace("google search for", "").replace("search google for", "").strip()
            if search:
                url = f"https://www.google.com/search?q={quote_plus(search)}"
                try:
                    self._open_in_chrome(url)
                except Exception:
                    webbrowser.open(url)
                response = f"Google search results for {search}."
            else:
                response = "Please tell me what to search for on Google."
        elif "youtube search for" in normalized or "search youtube for" in normalized:
            search = normalized.replace("youtube search for", "").replace("search youtube for", "").strip()
            if search:
                url = f"https://www.youtube.com/results?search_query={quote_plus(search)}"
                webbrowser.open(url)
                response = f"YouTube search results for {search}."
            else:
                response = "Please tell me what to search for on YouTube."
        elif "play music online" in normalized or "play online music" in normalized or (normalized.startswith("play ") and "music" in normalized):
            search = normalized.replace("play music online", "").replace("play online music", "").replace("play music", "").strip()
            if not search:
                search = user_input[5:].strip()
            if search:
                url = f"https://www.youtube.com/results?search_query={quote_plus(search)}"
                webbrowser.open(url)
                response = f"Playing music online for: {search}."
            else:
                response = "Please say which song or music you want to play online."
        elif "weather update" in normalized or "weather report" in normalized or normalized == "weather":
            response = self._get_weather_update(user_input)
        elif "latest news" in normalized or "news update" in normalized or "what's new" in normalized or "news" in normalized and "latest" in normalized:
            response = self._get_latest_news()
        elif "send email" in normalized or "email to" in normalized:
            response = self._send_email(user_input)
        elif "whatsapp" in normalized or "send whatsapp" in normalized or "whatsapp message" in normalized:
            response = self._send_whatsapp_message(user_input)
        elif "ocr" in normalized or "image to text" in normalized or "extract text" in normalized:
            response = self._perform_ocr(user_input)
        elif "screen understanding" in normalized or "screen understanding ai" in normalized or "screen ai" in normalized:
            response = self._screen_understanding(user_input)
        elif "object detection" in normalized:
            response = self._object_detection(user_input)
        elif "gesture control" in normalized:
            response = self._gesture_control(user_input)
        elif "offline mode" in normalized:
            response = self._offline_mode()
        elif "translate" in normalized or "translation" in normalized:
            response = self._translate_text(user_input)
        elif "ai coding" in normalized or "coding assistant" in normalized:
            response = self._coding_assistant(user_input)
        elif "system monitoring" in normalized or "monitor system" in normalized:
            response = self._system_monitoring()
        elif "battery" in normalized and "status" in normalized or "battery status" in normalized:
            response = self._battery_status()
        elif "clipboard" in normalized:
            response = self._clipboard_manager(user_input)
        elif "app usage" in normalized or "app usage tracking" in normalized:
            response = self._app_usage_tracking(user_input)
        elif "keyboard shortcut" in normalized or "shortcut" in normalized:
            response = self._keyboard_shortcut(user_input)
        elif "custom command" in normalized or "create custom command" in normalized:
            response = self._create_custom_command(user_input)
        elif normalized in self.user_memory.get("custom_commands", {}):
            response = self._execute_custom_command(normalized)
        elif "auto update" in normalized or "auto updates" in normalized:
            response = self._auto_updates(user_input)
        elif "cloud sync" in normalized or "cloud sync support" in normalized:
            response = self._cloud_sync(user_input)
        elif "delete file" in normalized or "delete folder" in normalized or "remove file" in normalized or "remove folder" in normalized:
            response = self._delete_file_or_folder(user_input)
        elif "rename file" in normalized or "rename folder" in normalized:
            response = self._rename_file_or_folder(user_input)
        elif "move file" in normalized or "move folder" in normalized:
            response = self._move_or_copy_file(user_input, action="move")
        elif "copy file" in normalized or "copy folder" in normalized or "duplicate file" in normalized:
            response = self._move_or_copy_file(user_input, action="copy")
        elif "sort files" in normalized or "sort folder" in normalized or "file sorting" in normalized:
            response = self._sort_files_in_folder(user_input)
        elif "duplicate files" in normalized or "find duplicates" in normalized or "duplicate file finder" in normalized:
            response = self._find_duplicate_files(user_input)
        elif "clean downloads" in normalized or "downloads cleaner" in normalized:
            response = self._clean_downloads()
        elif normalized.startswith("remember ") or "remember that" in normalized:
            response = self._remember_memory(user_input)
        elif "what do you remember" in normalized or "what did i tell you" in normalized or "recall memory" in normalized:
            response = self._recall_memory()
        elif "forget memory" in normalized or "delete memory" in normalized:
            response = self._forget_memory(user_input)
        elif "chat with" in normalized or "talk to ai" in normalized or "ask ai" in normalized or "ai chatbot" in normalized:
            response = self._chat_with_ai(user_input)
        elif normalized.startswith("open website") or normalized.startswith("go to ") or "open website" in normalized:
            target = user_input.lower().replace("open website", "").replace("go to", "").strip()
            if target:
                if not target.startswith("http"):
                    target = "https://" + target
                webbrowser.open(target)
                response = f"Opening website: {target}."
            else:
                response = "Please tell me which website to open."

        elif normalized.startswith("tell me about "):
            query = user_input[len("tell me about "):].strip()
            if query:
                response = f"Ok, I am telling you about {query}."
                search_url = f"https://www.google.com/search?q={quote_plus(query)}"
                try:
                    self._open_in_chrome(search_url)
                except Exception:
                    webbrowser.open(search_url)
            else:
                response = "Please tell me who or what you'd like me to tell you about."

        elif "who is" in normalized or "information about" in normalized or ("tell me about" in normalized and not normalized.startswith("tell me about ")):
            # Enhanced celebrity/famous person query (fallback for other phrasing)
            response = self._handle_celebrity_query(user_input)
        elif "from internet" in normalized or "from the internet" in normalized or "lookup" in normalized or "what is" in normalized:
            # try to extract a query and fetch a short summary from the web
            query = user_input
            for prefix in ("from internet", "from the internet", "lookup", "what is", "who is", "search"):
                if query.lower().startswith(prefix):
                    query = query[len(prefix):].strip()
                    break
            if not query:
                response = "Please tell me what to look up from the internet."
            else:
                summary = self._fetch_internet_summary(query)
                if summary:
                    response = f"From the internet: {summary}"
                else:
                    # fallback to opening a web search
                    url = f"https://www.google.com/search?q={quote_plus(query)}"
                    webbrowser.open(url)
                    response = f"I couldn't fetch a short summary, so I opened search results for: {query}."
        elif normalized.startswith("search "):
            search_query = user_input[7:].strip()
            if search_query:
                url = f"https://www.google.com/search?q={quote_plus(search_query)}"
                try:
                    self._open_in_chrome(url)
                except Exception:
                    webbrowser.open(url)
                response = f"Searching the web for: {search_query}."
            else:
                response = "Tell me what you want to search for."
        elif "search" in normalized and len(normalized.split()) > 1:
            query = user_input.lower().replace("search", "", 1).strip()
            if query:
                url = f"https://www.google.com/search?q={quote_plus(query)}"
                try:
                    self._open_in_chrome(url)
                except Exception:
                    webbrowser.open(url)
                response = f"Searching the web for: {query}."
            else:
                response = "Tell me what you want to search for."
        elif "open notepad" in normalized or "notepad" in normalized:
            self._launch_windows_app("notepad")
            response = "Opening Notepad."
        elif "open calculator" in normalized or "calculator" in normalized:
            self._launch_windows_app("calc")
            response = "Opening Calculator."
        elif "open explorer" in normalized or "file explorer" in normalized or "explorer" in normalized:
            self._launch_windows_app("explorer")
            response = "Opening File Explorer."
        elif "wake word" in normalized:
            if "stop" in normalized or "off" in normalized:
                response = self._toggle_wake_word(start=False)
            else:
                response = self._toggle_wake_word(start=True)
        elif normalized.startswith("close ") or "close application" in normalized:
            item = user_input.lower().replace("close ", "").replace("application", "").strip()
            if item:
                response = self._close_application(item)
            else:
                response = "Please tell me which application to close."
        elif "shutdown" in normalized and "pc" in normalized or "shutdown pc" in normalized:
            response = self._shutdown_pc()
        elif "restart" in normalized or "reboot" in normalized:
            response = self._restart_pc()
        elif "sleep" in normalized or "sleep mode" in normalized or "hibernate" in normalized:
            response = self._sleep_pc()
        elif "volume up" in normalized or "increase volume" in normalized:
            response = self._change_volume(10)
        elif "volume down" in normalized or "decrease volume" in normalized:
            response = self._change_volume(-10)
        elif "mute" in normalized and "unmute" not in normalized:
            response = self._set_volume(0)
        elif "unmute" in normalized:
            response = self._set_volume(50)
        elif "set volume" in normalized:
            match = re.search(r"(\d+)", normalized)
            if match:
                response = self._set_volume(int(match.group(1)))
            else:
                response = "Please tell me the volume percentage, for example: set volume to 50."
        elif "brightness up" in normalized or "increase brightness" in normalized:
            response = self._change_brightness(10)
        elif "brightness down" in normalized or "decrease brightness" in normalized:
            response = self._change_brightness(-10)
        elif "set brightness" in normalized:
            match = re.search(r"(\d+)", normalized)
            if match:
                response = self._set_brightness(int(match.group(1)))
            else:
                response = "Please tell me the brightness level, for example: set brightness to 60."
        elif "wifi on" in normalized or "turn on wifi" in normalized or "enable wifi" in normalized:
            response = self._control_wifi(True)
        elif "wifi off" in normalized or "turn off wifi" in normalized or "disable wifi" in normalized:
            response = self._control_wifi(False)
        elif "bluetooth on" in normalized or "turn on bluetooth" in normalized or "enable bluetooth" in normalized:
            response = self._control_bluetooth(True)
        elif "bluetooth off" in normalized or "turn off bluetooth" in normalized or "disable bluetooth" in normalized:
            response = self._control_bluetooth(False)
        elif "screenshot" in normalized or "capture screen" in normalized:
            response = self._capture_screenshot()
        elif "start screen recording" in normalized or "record screen" in normalized:
            response = self._start_screen_recording()
        elif "stop screen recording" in normalized or "end screen recording" in normalized:
            response = self._stop_screen_recording()
        elif "search file" in normalized or "find file" in normalized:
            item = user_input.lower().replace("search file", "").replace("find file", "").strip()
            if item:
                response = self._search_files(item)
            else:
                response = "Please tell me the file name to search for."
        elif "create file" in normalized or "create folder" in normalized or "make folder" in normalized:
            response = self._create_file_or_folder(user_input)
        elif any(word in normalized for word in ["kaise ho", "kya haal", "namaste", "dhanyavaad", "shukriya"]):
            response = "Main theek hoon. Aap kaise hain? How can I help you?"
        elif normalized.startswith("open "):
            item = user_input[5:].strip()
            response = self._open_local_resource(item)
        elif "note" in normalized and "save" not in normalized:
            note_text = user_input[len("note"):].strip() if user_input.lower().startswith("note") else user_input
            if note_text:
                self._append_note(note_text)
                response = f"Saved note: {note_text}"
            else:
                response = "Send me a note line after the word 'note'. For example: note buy milk."
        elif "tell me a joke" in normalized or "joke" in normalized:
            response = random.choice([
                "Why did the computer show up at work late? It had a hard drive.",
                "Why do programmers prefer dark mode? Because the light attracts bugs.",
                "Why was the math book sad? It had too many problems."
            ])
        elif "who are you" in normalized or "your name" in normalized:
            response = f"I am {APP_TITLE}, your simple desktop AI assistant. I can open apps, search the web, save notes, and chat with you."
        elif "weather" in normalized:
            response = "I can't fetch live weather yet, but I can open a weather website for you."
            webbrowser.open("https://www.weather.com")
        elif "exit" in normalized or "quit" in normalized or "close" in normalized:
            response = "Closing the assistant. Goodbye!"
            self._display_message("assistant", response)
            self.root.after(500, self.root.quit)
            return
        else:
            response = self._generate_fallback_response(normalized)

        self._display_message("assistant", response)
        self._speak(response)

    def _generate_fallback_response(self, normalized: str) -> str:
        if "how are you" in normalized:
            return "I'm doing great, thank you! What would you like me to do?"
        
        # Handle general questions (who, where, when, what, why, how)
        question_words = ["who", "where", "when", "what", "why", "how"]
        if any(word in normalized for word in question_words):
            response = self._answer_general_question(normalized)
            if response:
                return response

        return (
            "I can answer any question you ask. Try asking me 'Who is...?', 'Where is...?', 'When did...?', 'What is...?', or any other question!"
        )
    
    def _answer_general_question(self, question: str) -> str:
        """Answer general questions using Wikipedia or web search."""
        # Try to extract keywords from the question
        keywords = question.replace("?", "").strip()
        
        # Remove common question words to get the actual query
        for word in ["who", "what", "where", "when", "why", "how", "is", "are", "do", "does", "did", "can"]:
            if keywords.startswith(word):
                keywords = keywords[len(word):].strip()
                break
        
        if not keywords:
            return ""
        
        # Try Wikipedia first
        if wikipedia:
            try:
                summary = wikipedia.summary(keywords, sentences=3)
                # Open in browser as well
                try:
                    webbrowser.open(f"https://en.wikipedia.org/wiki/{keywords.replace(' ', '_')}")
                except:
                    pass
                return summary
            except wikipedia.exceptions.DisambiguationError as e:
                options = e.options[:3]
                response = f"I found multiple results. Here are some: {', '.join(options)}. Let me open a search for you."
                try:
                    webbrowser.open(f"https://www.google.com/search?q={keywords.replace(' ', '+')}")
                except:
                    pass
                return response
            except wikipedia.exceptions.PageError:
                # Not found on Wikipedia, try web search
                try:
                    webbrowser.open(f"https://www.google.com/search?q={keywords.replace(' ', '+')}")
                except:
                    pass
                return f"Let me search the web for information about {keywords}."
            except Exception:
                pass
        
        # Fallback to web search
        try:
            webbrowser.open(f"https://www.google.com/search?q={keywords.replace(' ', '+')}")
        except:
            pass
        return f"Searching the web for {keywords}."

    def _handle_celebrity_query(self, user_input: str) -> str:
        """Handle 'who is', 'tell me about', and general information queries."""
        # Extract the query from the user input
        query = user_input.lower()
        for prefix in ["who is", "who are", "tell me about", "information about", "search for"]:
            if query.startswith(prefix):
                query = user_input[len(prefix):].strip()
                break
        
        if not query:
            return "Please tell me what you'd like to know about."
        
        # Try to get information from Wikipedia, then fall back to internet summary
        if wikipedia:
            try:
                summary = wikipedia.summary(query, sentences=3)
                try:
                    page = wikipedia.page(query)
                    webbrowser.open(page.url)
                except Exception:
                    try:
                        webbrowser.open(f"https://en.wikipedia.org/wiki/{query.replace(' ', '_')}")
                    except Exception:
                        pass
                return summary
            except wikipedia.exceptions.DisambiguationError as e:
                options = e.options[:3]
                response = f"I found multiple results for {query}. Here are some options: {', '.join(options)}."
                try:
                    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
                except Exception:
                    pass
                return response
            except wikipedia.exceptions.PageError:
                # Not found on Wikipedia, try a broader internet summary
                summary = self._fetch_internet_summary(query)
                if summary:
                    return summary
                try:
                    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
                except Exception:
                    pass
                return f"I'm searching the internet for information about {query}."
            except Exception:
                summary = self._fetch_internet_summary(query)
                if summary:
                    return summary
                try:
                    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
                except Exception:
                    pass
                return f"Let me search for {query} on the internet."
        summary = self._fetch_internet_summary(query)
        if summary:
            return summary
        try:
            webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        except Exception:
            pass
        return f"Searching the internet for {query}."

    def _fetch_internet_summary(self, query: str) -> str:
        """Try to fetch a short summary for `query` using DuckDuckGo instant answer API.

        Returns a short text summary or empty string if none available or on error.
        """
        # Prefer wikipedia module when available for concise summaries
        if wikipedia:
            try:
                summary = wikipedia.summary(query, sentences=2)
                return summary if len(summary) < 600 else summary[:597] + "..."
            except Exception:
                # fall through to DuckDuckGo
                pass

        if not requests:
            return "(requests module not installed — run: pip install requests or install wikipedia)"

        try:
            params = {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}
            resp = requests.get("https://api.duckduckgo.com/", params=params, timeout=6)
            if resp.status_code != 200:
                return ""
            data = resp.json()
            abstract = data.get("AbstractText", "")
            if abstract:
                # keep it short
                return abstract if len(abstract) < 400 else abstract[:397] + "..."

            # try RelatedTopics
            related = data.get("RelatedTopics", [])
            if related and isinstance(related, list):
                for item in related:
                    # some items are dicts with 'Text'
                    text = item.get("Text") if isinstance(item, dict) else None
                    if text:
                        return text if len(text) < 400 else text[:397] + "..."

            return ""
        except Exception:
            return ""

    def _play_youtube_song(self, query: str) -> str:
        """Search YouTube for a song and open the best matching result."""
        search_query = quote_plus(query)
        search_url = f"https://www.youtube.com/results?search_query={search_query}"
        if requests:
            try:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
                }
                resp = requests.get(search_url, headers=headers, timeout=8)
                if resp.status_code == 200:
                    match = re.search(r'href="/watch\?v=([^"]+?)"', resp.text)
                    if match:
                        video_id = match.group(1).split('&')[0]
                        video_url = f"https://www.youtube.com/watch?v={video_id}"
                        webbrowser.open(video_url)
                        return f"Playing {query} on YouTube."
            except Exception:
                pass

        webbrowser.open(search_url)
        return f"Searching YouTube for {query}."

    def _append_note(self, text: str):
        try:
            with open(NOTES_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
        except Exception as exc:
            self._display_message("assistant", f"Failed to save note: {exc}")

    def _save_note(self):
        note_text = self.entry_var.get().strip()
        if not note_text:
            self._display_message("assistant", "Please type a note and press Save Note.")
            return
        self.entry_var.set("")
        self._append_note(note_text)
        self._display_message("assistant", f"Note saved: {note_text}")

    def _clear_chat(self):
        self.chat_area.configure(state=tk.NORMAL)
        self.chat_area.delete("1.0", tk.END)
        self.chat_area.configure(state=tk.DISABLED)

    def _show_help(self):
        help_text = (
            "I'm Sankalp! I can answer your questions and control your PC:\n"
            "- General Questions: 'Who is Albert Einstein?' 'Where is Paris?' 'What is Python?'\n"
            "- Web Search: 'search AI assistants' or 'google search for AI assistants' or 'open website example.com'\n"
            "- Local Open: 'open notepad' or 'open myfile.pdf' or 'open report.xlsx'\n"
            "- YouTube: 'youtube search for workout music' or 'play music online Believer'\n"
            "- Music: 'play Shape of You song'\n"
            "- Download: 'download chrome' or 'download spotify'\n"
            "- Apps: 'open notepad' 'open calculator' 'open explorer'\n"
            "- Close Apps: 'close notepad' or 'close calculator'\n"
            "- Files: 'delete file demo.txt' 'rename file old.txt to new.txt'\n"
            "- File Management: 'move file a.txt to backup' 'copy file report.docx to archive'\n"
            "- File Sorting: 'sort files in downloads by type'\n"
            "- Duplicate Finder: 'find duplicates in documents'\n"
            "- Downloads Cleaner: 'clean downloads'\n"
            "- Productivity: 'add todo buy milk' 'list todos' 'complete todo buy milk'\n"
            "- Reminders: 'remind me to call mom at 9pm' or 'set reminder to study at 7pm'\n"
            "- Calendar: 'open calendar'\n"
            "- Alarm & Timer: 'set alarm 7 am' 'set timer 10 minutes'\n"
            "- Calculator: 'calculate 5 + 2 * 3'\n"
            "- Unit Converter: 'convert km to miles' 'convert celsius to fahrenheit'\n"
            "- PDF Reader: 'open pdf invoice.pdf'\n"
            "- Excel Sorting: 'sort excel sales.xlsx by date'\n"
            "- Data Summarizer: 'summarize data ...'\n"
            "- Image Viewer: 'open image photo.jpg'\n"
            "- Voice Recorder: 'record voice for 30 seconds'\n"
            "- Security: 'set password mypass' 'voice authentication' 'face recognition'\n"
            "- PC Control: 'shutdown pc' 'restart' 'sleep mode'\n"
            "- Volume: 'volume up' 'volume down' 'mute' 'set volume to 40'\n"
            "- Brightness: 'brightness up' 'brightness down' 'set brightness to 70'\n"
            "- Network: 'wifi on' 'wifi off' 'bluetooth on' 'bluetooth off'\n"
            "- Screen: 'screenshot' 'start screen recording' 'stop screen recording'\n"
            "- Weather: 'weather update' or 'weather report'\n"
            "- News: 'latest news' or 'news update'\n"
            "- Messaging: 'send email to someone@example.com' 'send whatsapp to +911234567890 Hi'\n"
            "- OCR: 'ocr your-image.png' or 'extract text from image'\n"
            "- Translation: 'translate hello to spanish'\n"
            "- AI Coding: 'ai coding help' or 'coding assistant'\n"
            "- Custom Commands: 'create custom command greet to open website example.com'\n"
            "- Memory: 'remember that my favorite food is pizza' 'what do you remember?'\n"
            "- Voice: Click 'Voice Command' or use wake word detection with 'wake word on'\n"
            "- Hindi Support: Ask in Hindi like 'kya haal hai' or 'namaste'\n"
            "- Notes: 'note buy groceries'\n"
            "- Exit: 'exit' or 'quit'\n"
        )
        self._display_message("assistant", help_text)

    def _launch_windows_app(self, app_name: str):
        try:
            if platform.system() == "Windows":
                subprocess.Popen([app_name], shell=True)
            else:
                subprocess.Popen([app_name])
        except Exception as exc:
            self._display_message("assistant", f"Could not launch {app_name}: {exc}")

    def _open_in_chrome(self, url: str) -> bool:
        """Try to open a URL specifically in Google Chrome; fall back to default browser."""
        candidates = [
            shutil.which("chrome"),
            shutil.which("google-chrome"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        for p in candidates:
            if not p:
                continue
            try:
                subprocess.Popen([p, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except Exception:
                continue
        # fallback
        webbrowser.open(url)
        return False

    def _open_local_resource(self, target: str) -> str:
        target = target.strip()
        if not target:
            return "Please tell me what you want to open."

        lower = target.lower()
        known_apps = {
            "notepad": "notepad",
            "calculator": "calc",
            "file explorer": "explorer",
            "explorer": "explorer",
            "command prompt": "cmd",
            "cmd": "cmd",
            "powershell": "powershell",
            "paint": "mspaint"
        }
        if lower in known_apps:
            self._launch_windows_app(known_apps[lower])
            return f"Opening {target}."

        path = Path(target).expanduser()
        if not path.is_absolute():
            candidate = Path.cwd() / target
            if candidate.exists():
                path = candidate
            else:
                desktop_candidate = Path.home() / "Desktop" / target
                if desktop_candidate.exists():
                    path = desktop_candidate

        if path.exists():
            try:
                if platform.system() == "Windows":
                    os.startfile(path)
                else:
                    subprocess.Popen(["xdg-open", str(path)])
                return f"Opened {path.name}."
            except Exception as exc:
                return f"Could not open {path.name}: {exc}"

        for base in [Path.cwd(), Path.home() / "Desktop", Path.home()]:
            if not base.exists():
                continue
            for p in base.rglob("*"):
                if p.name.lower() == lower or p.stem.lower() == lower:
                    try:
                        if platform.system() == "Windows":
                            os.startfile(p)
                        else:
                            subprocess.Popen(["xdg-open", str(p)])
                        return f"Opened {p.name}."
                    except Exception as exc:
                        return f"Could not open {p.name}: {exc}"

        try:
            if platform.system() == "Windows":
                subprocess.Popen([target], shell=True)
            else:
                subprocess.Popen([target])
            return f"Opening {target}."
        except Exception:
            return f"I couldn't find a file or app named '{target}'. Please check the name or include the file extension."

    def _wake_word_button(self):
        response = self._toggle_wake_word(start=not self.wake_word_active)
        self._display_message("assistant", response)
        self._speak(response)

    def _toggle_wake_word(self, start: bool = True) -> str:
        if not self.recognizer:
            return "Speech recognition is not installed. Install SpeechRecognition to use wake-word detection."
        if start:
            if self.wake_word_active:
                return "Wake word detection is already active."
            self.wake_word_active = True
            threading.Thread(target=self._wake_word_listener, daemon=True).start()
            return "Wake word detection enabled. Say 'Sankalp' to wake me."
        self.wake_word_active = False
        return "Wake word detection disabled."

    def _wake_word_listener(self):
        while self.wake_word_active:
            try:
                with sr.Microphone() as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=1)
                    audio = self.recognizer.listen(source, timeout=6, phrase_time_limit=5)
                voice_text = self.recognizer.recognize_google(audio, language="en-US")
                if "sankalp" in voice_text.lower():
                    self._display_message("assistant", "Yes, I am listening.")
                    self._speak("Yes, I am listening.")
                    command = voice_text.lower().replace("sankalp", "").strip()
                    if command:
                        self._display_message("user", command)
                        self._respond(command)
            except sr.UnknownValueError:
                continue
            except Exception:
                time.sleep(1)
                continue

    def _close_application(self, item: str) -> str:
        if platform.system() != "Windows":
            return "Application closing is only supported on Windows in this version."
        target = item.strip().lower()
        if not target.endswith(".exe"):
            target = f"{target}.exe"
        try:
            subprocess.run(["taskkill", "/F", "/IM", target], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Closed {item}."
        except Exception:
            return f"Could not close {item}. Please make sure the app name is correct."

    def _shutdown_pc(self) -> str:
        if platform.system() != "Windows":
            return "Shutdown is only supported on Windows in this version."
        try:
            subprocess.Popen(["shutdown", "/s", "/t", "5"])
            return "Shutting down the PC in 5 seconds."
        except Exception as exc:
            return f"Shutdown failed: {exc}"

    def _restart_pc(self) -> str:
        if platform.system() != "Windows":
            return "Restart is only supported on Windows in this version."
        try:
            subprocess.Popen(["shutdown", "/r", "/t", "5"])
            return "Restarting the PC in 5 seconds."
        except Exception as exc:
            return f"Restart failed: {exc}"

    def _sleep_pc(self) -> str:
        if platform.system() != "Windows":
            return "Sleep mode is only supported on Windows in this version."
        try:
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            return "Putting the PC to sleep."
        except Exception as exc:
            return f"Sleep mode failed: {exc}"

    def _set_volume(self, percent: int) -> str:
        percent = max(0, min(percent, 100))
        if platform.system() == "Windows" and AudioUtilities and IAudioEndpointVolume:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                volume.SetMasterVolumeLevelScalar(percent / 100.0, None)
                return f"Volume set to {percent}%."
            except Exception:
                pass
        return f"Could not set volume automatically. Please install pycaw to enable volume control."

    def _change_volume(self, delta: int) -> str:
        if platform.system() == "Windows" and AudioUtilities and IAudioEndpointVolume:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                current = volume.GetMasterVolumeLevelScalar()
                new_value = max(0.0, min(1.0, current + (delta / 100.0)))
                volume.SetMasterVolumeLevelScalar(new_value, None)
                return f"Volume changed to {int(new_value * 100)}%."
            except Exception:
                pass
        return "Could not change volume automatically. Please install pycaw to enable volume control."

    def _set_brightness(self, level: int) -> str:
        level = max(0, min(level, 100))
        if sbc:
            try:
                sbc.set_brightness(level)
                return f"Brightness set to {level}%."
            except Exception:
                pass
        if platform.system() == "Windows":
            try:
                subprocess.run(["powershell", "-Command", f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})"], check=True)
                return f"Brightness set to {level}%."
            except Exception:
                pass
        return "Could not change brightness automatically. Install screen_brightness_control or run with administrator rights."

    def _change_brightness(self, delta: int) -> str:
        if sbc:
            try:
                current = sbc.get_brightness()[0]
                return self._set_brightness(current + delta)
            except Exception:
                pass
        if platform.system() == "Windows":
            try:
                brightness = int(subprocess.check_output(["powershell", "-Command", "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness"], text=True).strip())
                return self._set_brightness(brightness + delta)
            except Exception:
                pass
        return "Could not change brightness automatically. Install screen_brightness_control or run with administrator rights."

    def _control_wifi(self, enable: bool) -> str:
        if platform.system() != "Windows":
            return "WiFi control is only supported on Windows in this version."
        state = "enable" if enable else "disable"
        try:
            subprocess.run(["netsh", "interface", "set", "interface", "Wi-Fi", f"admin={state}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"WiFi {'enabled' if enable else 'disabled'}."
        except Exception:
            return "Could not change WiFi state. Make sure the interface name is 'Wi-Fi' and you have administrator rights."

    def _control_bluetooth(self, enable: bool) -> str:
        if platform.system() != "Windows":
            return "Bluetooth control is only supported on Windows in this version."
        try:
            if enable:
                subprocess.run(["powershell", "-Command", "Start-Process ms-settings:bluetooth"], check=True)
                return "Bluetooth settings opened. Please enable Bluetooth from the settings pane."
            subprocess.run(["powershell", "-Command", "Start-Process ms-settings:bluetooth"], check=True)
            return "Bluetooth settings opened. Please disable Bluetooth from the settings pane."
        except Exception:
            return "Could not open Bluetooth settings automatically."

    def _capture_screenshot(self) -> str:
        try:
            filename = Path.cwd() / f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            if ImageGrab:
                screenshot = ImageGrab.grab()
                screenshot.save(filename)
            elif pyautogui:
                screenshot = pyautogui.screenshot()
                screenshot.save(filename)
            else:
                return "Screenshot support requires Pillow or PyAutoGUI."
            return f"Screenshot saved to {filename}."
        except Exception as exc:
            return f"Screenshot failed: {exc}"

    def _start_screen_recording(self) -> str:
        if self.screen_record_process:
            return "Screen recording is already running."
        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            return "FFmpeg is not installed or not found. Install FFmpeg to use screen recording."
        output_file = Path.cwd() / f"screen_record_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        try:
            cmd = [ffmpeg_path, "-y", "-f", "gdigrab", "-framerate", "15", "-i", "desktop", str(output_file)]
            self.screen_record_process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Screen recording started and saving to {output_file}. Say 'stop screen recording' to finish."
        except Exception as exc:
            self.screen_record_process = None
            return f"Could not start screen recording: {exc}"

    def _stop_screen_recording(self) -> str:
        if not self.screen_record_process:
            return "No screen recording is currently running."
        try:
            self.screen_record_process.terminate()
            self.screen_record_process.wait(timeout=5)
            self.screen_record_process = None
            return "Screen recording stopped."
        except Exception as exc:
            return f"Could not stop screen recording: {exc}"

    def _search_files(self, query: str) -> str:
        results = []
        match = query.lower()
        search_paths = [Path.cwd(), Path.home()]
        for base in search_paths:
            if len(results) >= 5:
                break
            for path in base.rglob("*"):
                if len(results) >= 5:
                    break
                if match in path.name.lower():
                    results.append(str(path))
        if not results:
            return f"No files found matching '{query}' in current and home directories."
        return "Found files:\n" + "\n".join(results[:5])

    def _create_file_or_folder(self, command: str) -> str:
        text = command.lower()
        if "create file" in text:
            name = command[command.lower().index("create file") + len("create file"):].strip()
            if not name:
                return "Please give a file name after 'create file'."
            path = Path.cwd() / name
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch(exist_ok=True)
                return f"File created: {path}."
            except Exception as exc:
                return f"Could not create file: {exc}"
        if "create folder" in text or "make folder" in text:
            marker = "create folder" if "create folder" in text else "make folder"
            name = command[command.lower().index(marker) + len(marker):].strip()
            if not name:
                return "Please give a folder name after 'create folder' or 'make folder'."
            path = Path.cwd() / name
            try:
                path.mkdir(parents=True, exist_ok=True)
                return f"Folder created: {path}."
            except Exception as exc:
                return f"Could not create folder: {exc}"
        return "Please use 'create file <name>' or 'create folder <name>'."

    def _load_user_memory(self) -> dict:
        try:
            memory_path = Path(USER_MEMORY_FILE)
            if memory_path.exists():
                with open(memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return {
                        "memory": data.get("memory", []),
                        "tasks": data.get("tasks", []),
                        "reminders": data.get("reminders", []),
                        "password_hash": data.get("password_hash")
                    }
        except Exception:
            pass
        return {"memory": [], "tasks": [], "reminders": [], "password_hash": None, "custom_commands": {}}

    def _save_user_memory(self) -> None:
        try:
            with open(USER_MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.user_memory, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _remember_memory(self, text: str) -> str:
        content = text.lower().replace("remember that", "").replace("remember", "").strip()
        if not content:
            return "Please tell me what to remember."
        index = len(self.user_memory) + 1
        key = f"memory_{index}"
        self.user_memory[key] = {
            "text": content,
            "timestamp": datetime.datetime.now().isoformat()
        }
        self._save_user_memory()
        return f"I've remembered that: {content}."

    def _recall_memory(self) -> str:
        memories = self.user_memory.get("memory", [])
        if not memories:
            return "I don't have anything stored yet."
        output = [f"{idx + 1}. {item['text']}" for idx, item in enumerate(memories)]
        return "Here is what I remember:\n" + "\n".join(output)

    def _forget_memory(self, text: str) -> str:
        if "forget all" in text or "clear memory" in text:
            self.user_memory["memory"] = []
            self._save_user_memory()
            return "All memories have been cleared."
        query = text.lower().replace("forget memory", "").replace("delete memory", "").strip()
        if not query:
            return "Please tell me which memory to forget."
        memories = self.user_memory.get("memory", [])
        remaining = [item for item in memories if query not in item["text"]]
        deleted = len(memories) - len(remaining)
        self.user_memory["memory"] = remaining
        self._save_user_memory()
        if deleted:
            return f"I forgot {deleted} memory item(s) related to '{query}'."
        return f"I couldn't find any memory matching '{query}'."

    def _delete_file_or_folder(self, command: str) -> str:
        path_text = command.lower().replace("delete file", "").replace("delete folder", "").replace("remove file", "").replace("remove folder", "").strip()
        if not path_text:
            return "Please tell me the file or folder to delete."
        path = Path(path_text).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        if not path.exists():
            return f"File or folder not found: {path}."
        try:
            if path.is_dir():
                shutil.rmtree(path)
                return f"Folder deleted: {path}."
            path.unlink()
            return f"File deleted: {path}."
        except Exception as exc:
            return f"Could not delete {path}: {exc}"

    def _rename_file_or_folder(self, command: str) -> str:
        match = re.search(r"rename (?:file|folder) (.+?) to (.+)", command, re.IGNORECASE)
        if not match:
            return "Please use 'rename file <old> to <new>' or 'rename folder <old> to <new>'."
        source = Path(match.group(1).strip()).expanduser()
        dest = Path(match.group(2).strip()).expanduser()
        if not source.is_absolute():
            source = Path.cwd() / source
        if not dest.is_absolute():
            dest = Path.cwd() / dest
        if not source.exists():
            return f"Source not found: {source}."
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            source.rename(dest)
            return f"Renamed {source} to {dest}."
        except Exception as exc:
            return f"Could not rename item: {exc}"

    def _move_or_copy_file(self, command: str, action: str) -> str:
        op = "move" if action == "move" else "copy"
        pattern = r"(?:move|copy) (?:file|folder) (.+?) to (.+)"
        match = re.search(pattern, command, re.IGNORECASE)
        if not match:
            return f"Please use '{op} file <source> to <destination>'."
        source = Path(match.group(1).strip()).expanduser()
        dest = Path(match.group(2).strip()).expanduser()
        if not source.is_absolute():
            source = Path.cwd() / source
        if not dest.is_absolute():
            dest = Path.cwd() / dest
        if not source.exists():
            return f"Source not found: {source}."
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if action == "copy":
                if source.is_dir():
                    shutil.copytree(source, dest, dirs_exist_ok=True)
                else:
                    shutil.copy2(source, dest)
            else:
                shutil.move(str(source), str(dest))
            return f"{op.title()}d {source} to {dest}."
        except Exception as exc:
            return f"Could not {op} item: {exc}"

    def _sort_files_in_folder(self, command: str) -> str:
        folder_text = command.lower().replace("sort files in", "").replace("sort folder", "").strip()
        if not folder_text:
            folder = Path.cwd()
            criteria = "name"
        else:
            parts = folder_text.split(" by ")
            folder = Path(parts[0].strip()) if parts[0].strip() else Path.cwd()
            criteria = parts[1].strip() if len(parts) > 1 else "name"
        if not folder.is_absolute():
            folder = Path.cwd() / folder
        if not folder.exists() or not folder.is_dir():
            return f"Folder not found: {folder}."
        items = [p for p in folder.iterdir() if p.is_file()]
        if not items:
            return f"No files found in {folder}."
        if criteria == "size":
            items.sort(key=lambda p: p.stat().st_size)
        elif criteria == "date":
            items.sort(key=lambda p: p.stat().st_mtime)
        elif criteria == "type":
            items.sort(key=lambda p: p.suffix)
        else:
            items.sort(key=lambda p: p.name.lower())
        sorted_names = [p.name for p in items[:10]]
        return f"Files sorted by {criteria} in {folder}:\n" + "\n".join(sorted_names)

    def _find_duplicate_files(self, command: str) -> str:
        folder_text = command.lower().replace("find duplicates in", "").replace("duplicate files", "").strip()
        folder = Path(folder_text) if folder_text else Path.cwd()
        if not folder.is_absolute():
            folder = Path.cwd() / folder
        if not folder.exists() or not folder.is_dir():
            return f"Folder not found: {folder}."
        hashes = {}
        duplicates = []
        for path in folder.rglob("*"):
            if path.is_file():
                try:
                    size = path.stat().st_size
                    key = (size, path.suffix)
                    if key not in hashes:
                        hashes[key] = [path]
                    else:
                        duplicates.append(str(path))
                except Exception:
                    continue
        if not duplicates:
            return f"No duplicate files found in {folder}."
        return "Possible duplicate files found:\n" + "\n".join(duplicates[:10])

    def _clean_downloads(self) -> str:
        downloads = Path.home() / "Downloads"
        if not downloads.exists() or not downloads.is_dir():
            return "Downloads folder not found."
        deleted = 0
        cutoff = time.time() - 30 * 24 * 3600
        for item in downloads.iterdir():
            try:
                if item.is_file() and item.stat().st_mtime < cutoff:
                    item.unlink()
                    deleted += 1
                elif item.is_dir() and any(child.stat().st_mtime < cutoff for child in item.rglob("*")):
                    shutil.rmtree(item)
                    deleted += 1
            except Exception:
                continue
        return f"Downloads cleaner finished. Removed {deleted} old items from Downloads." if deleted else "Downloads cleaner finished. No old files were removed."

    def _get_weather_update(self, command: str) -> str:
        if requests:
            query = ""
            if "weather in" in command.lower():
                query = command.lower().split("weather in", 1)[1].strip()
            url = f"https://wttr.in/{quote_plus(query)}?format=3"
            try:
                resp = requests.get(url, timeout=8)
                if resp.status_code == 200:
                    return resp.text
            except Exception:
                pass
        webbrowser.open("https://www.weather.com")
        return "I opened weather.com for the latest weather information."

    def _get_latest_news(self) -> str:
        if requests:
            try:
                resp = requests.get("https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en", timeout=8)
                if resp.status_code == 200:
                    headlines = re.findall(r"<title>(.*?)<\/title>", resp.text)
                    if len(headlines) > 1:
                        return "Latest news headlines:\n" + "\n".join(headlines[1:6])
            except Exception:
                pass
        webbrowser.open("https://news.google.com")
        return "I opened Google News for the latest headlines."

    def _send_email(self, command: str) -> str:
        match = re.search(r"(?:send email to|email to|send mail to)\s+([^\s]+)", command, re.IGNORECASE)
        if not match:
            return "Please tell me the email address to send to."
        recipient = match.group(1)
        subject = ""
        body = ""
        if "subject" in command.lower():
            parts = re.split(r"subject", command, flags=re.IGNORECASE)
            if len(parts) > 1:
                rest = parts[1].strip()
                if "body" in rest.lower():
                    subject, body = re.split(r"body", rest, maxsplit=1, flags=re.IGNORECASE)
                    subject = subject.strip(" :.")
                    body = body.strip(" :.")
                else:
                    subject = rest.strip(" :.")
        if "body" in command.lower() and not body:
            body = command.lower().split("body", 1)[1].strip()
        mailto = f"mailto:{recipient}?subject={quote_plus(subject)}&body={quote_plus(body)}"
        webbrowser.open(mailto)
        return f"Opened your email client to send a message to {recipient}."

    def _send_whatsapp_message(self, command: str) -> str:
        match = re.search(r"(?:whatsapp|send whatsapp message to|send whatsapp to)\s+([+\d]+)\s*(.*)", command, re.IGNORECASE)
        if not match:
            return "Please provide the phone number and message. Example: send whatsapp to +911234567890 Hi there."
        number = match.group(1).replace("+", "").strip()
        message = match.group(2).strip() or "Hello"
        url = f"https://wa.me/{number}?text={quote_plus(message)}"
        webbrowser.open(url)
        return f"Opening WhatsApp chat with {number}."

    def _chat_with_ai(self, command: str) -> str:
        prompt = command.lower().replace("chat with ai", "").replace("talk to ai", "").replace("ask ai", "").replace("ai chatbot", "").strip()
        if not prompt:
            return "I'm your AI chatbot. Ask me anything or tell me what you want to do."
        if "how are you" in prompt:
            return "I'm a smart AI assistant ready to help you."
        return f"Let's chat: {prompt}. I'm thinking... Unfortunately I don't have a full AI backend, but I can help with file and system commands."

    def _perform_ocr(self, command: str) -> str:
        path = command.lower().replace("ocr", "").replace("image to text", "").replace("extract text", "").strip()
        if not path:
            path = filedialog.askopenfilename(title="Select image for OCR", filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not path:
            return "No image selected for OCR."
        if not pytesseract or not Image:
            return "OCR support requires pytesseract and Pillow packages."
        try:
            image = Image.open(path)
            text = pytesseract.image_to_string(image)
            return f"Extracted text:\n{text.strip()}"
        except Exception as exc:
            return f"OCR failed: {exc}"

    def _screen_understanding(self, command: str) -> str:
        return "Screen understanding AI is not fully available in this version, but I can capture a screenshot for review. Use 'screenshot' to capture the screen."

    def _object_detection(self, command: str) -> str:
        return "Object detection requires OpenCV and a trained model. Currently this is not implemented, but I can open images for you."

    def _gesture_control(self, command: str) -> str:
        return "Gesture control is not supported in this version. It needs a camera input and gesture model."

    def _offline_mode(self) -> str:
        return "Offline mode is limited. I can perform local file, calculator, and note tasks without internet."

    def _translate_text(self, command: str) -> str:
        if Translator:
            translator = Translator()
            parts = command.lower().split("to")
            if len(parts) >= 2:
                text = parts[0].replace("translate", "").strip()
                lang = parts[1].strip()
                try:
                    translation = translator.translate(text, dest=lang)
                    return f"Translation ({translation.src} -> {translation.dest}): {translation.text}"
                except Exception as exc:
                    return f"Translation failed: {exc}"
        return "Translation support requires googletrans. Opening Google Translate for you."

    def _coding_assistant(self, command: str) -> str:
        if "help me code" in command.lower() or "write code" in command.lower():
            webbrowser.open("https://github.com/features/copilot")
            return "Opened GitHub Copilot page. I can help you with coding guidance."
        return "AI coding assistant support is limited. Describe your coding task and I will give guidance."

    def _system_monitoring(self) -> str:
        if psutil:
            cpu = psutil.cpu_percent(interval=1)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            return f"CPU: {cpu}% | RAM: {mem.percent}% | Disk: {disk.percent}%"
        return "System monitoring requires the psutil package."

    def _battery_status(self) -> str:
        if psutil and hasattr(psutil, "sensors_battery") and psutil.sensors_battery():
            batt = psutil.sensors_battery()
            return f"Battery: {batt.percent}% {'plugged in' if batt.power_plugged else 'not plugged in'}."
        return "Battery status is unavailable on this system or psutil is not installed."

    def _clipboard_manager(self, command: str) -> str:
        if not pyperclip:
            return "Clipboard support requires the pyperclip package."
        if "copy" in command:
            text = command.split("copy", 1)[1].strip()
            if text:
                pyperclip.copy(text)
                return "Text copied to clipboard."
        if "paste" in command:
            return f"Clipboard contains: {pyperclip.paste()}"
        return "Clipboard manager can copy or paste text. Try 'copy hello' or 'paste'."

    def _app_usage_tracking(self, command: str) -> str:
        return "App usage tracking is not available in this version."

    def _keyboard_shortcut(self, command: str) -> str:
        return "Keyboard shortcut automation is not implemented yet. Use your OS settings to configure shortcuts."

    def _create_custom_command(self, command: str) -> str:
        match = re.search(r"create custom command (.+?) to (.+)", command, re.IGNORECASE)
        if not match:
            return "Please say 'create custom command <name> to <action>'."
        name = match.group(1).strip().lower()
        action = match.group(2).strip()
        self.user_memory.setdefault("custom_commands", {})[name] = action
        self._save_user_memory()
        return f"Custom command '{name}' created."

    def _execute_custom_command(self, command: str) -> str:
        action = self.user_memory.get("custom_commands", {}).get(command.lower())
        if action:
            if action.startswith("open website") or action.startswith("go to"):
                target = action.replace("open website", "").replace("go to", "").strip()
                if target and not target.startswith("http"):
                    target = "https://" + target
                webbrowser.open(target)
                return f"Executed custom command '{command}': opened {target}."
            return f"Custom command '{command}' is saved, but automatic execution is not implemented for action: {action}."
        return ""

    def _auto_updates(self, command: str) -> str:
        return "Auto update support is not configured. Please update this assistant manually or install the latest version."

    def _cloud_sync(self, command: str) -> str:
        return "Cloud sync support is not available in this version. You can back up user files manually."

    def _personalized_suggestions(self) -> str:
        suggestions = []
        if self.user_memory.get("tasks"):
            suggestions.append("You have pending tasks. Consider reviewing your todo list.")
        if self.user_memory.get("reminders"):
            suggestions.append("You have upcoming reminders. Check your schedule.")
        if not suggestions:
            suggestions.append("Try adding tasks or reminders and I can suggest what to do next.")
        return " ".join(suggestions)

    def _automate_task(self, command: str) -> str:
        if "open" in command:
            return "I can automate opening apps or websites for you. Try a command like 'open notepad' or 'open website example.com'."
        return "Task automation lets me perform repeated actions, such as opening apps, searching, or managing files."

    def _manage_todo(self, command: str) -> str:
        text = command.lower()
        todos = self.user_memory.setdefault("tasks", [])
        if "add todo" in text or "add task" in text:
            item = command.split("to", 1)[-1].strip()
            if not item:
                return "Please tell me the task to add."
            todos.append({"task": item, "done": False})
            self._save_user_memory()
            return f"Added todo: {item}."
        if "complete todo" in text or "done task" in text or "mark task" in text:
            item = command.split("task", 1)[-1].strip()
            for task in todos:
                if item in task["task"]:
                    task["done"] = True
                    self._save_user_memory()
                    return f"Marked as done: {task['task']}."
            return "Could not find that task to mark complete."
        if "list todos" in text or "show todos" in text or "show tasks" in text:
            if not todos:
                return "Your todo list is empty."
            output = [f"{idx + 1}. [{'x' if task['done'] else ' '}] {task['task']}" for idx, task in enumerate(todos)]
            return "Your todos:\n" + "\n".join(output)
        return "Please use 'add todo', 'list todos', or 'complete todo'."

    def _schedule_reminder(self, command: str) -> str:
        task = command.lower().replace("remind me to", "").replace("set reminder to", "").replace("schedule reminder", "").strip()
        if not task:
            return "Please tell me what reminder to set."
        time_match = re.search(r"at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", command, re.IGNORECASE)
        if time_match:
            time_str = time_match.group(1)
            try:
                remind_time = datetime.datetime.strptime(time_str, "%I:%M%p")
            except ValueError:
                try:
                    remind_time = datetime.datetime.strptime(time_str, "%I%p")
                except ValueError:
                    remind_time = None
        else:
            remind_time = None
        if not remind_time:
            remind_time = datetime.datetime.now() + datetime.timedelta(minutes=10)
        reminder = {
            "text": task,
            "time": remind_time.isoformat()
        }
        self.user_memory.setdefault("reminders", []).append(reminder)
        self._save_user_memory()
        return f"Reminder set for {remind_time.strftime('%I:%M %p')}: {task}."

    def _reminder_worker(self) -> None:
        while True:
            now = datetime.datetime.now()
            reminders = self.user_memory.get("reminders", [])
            updated = []
            for reminder in reminders:
                try:
                    remind_time = datetime.datetime.fromisoformat(reminder["time"])
                    if remind_time <= now:
                        message = f"Reminder: {reminder['text']}"
                        self._display_message("assistant", message)
                        self._speak(message)
                    else:
                        updated.append(reminder)
                except Exception:
                    updated.append(reminder)
            if len(updated) != len(reminders):
                self.user_memory["reminders"] = updated
                self._save_user_memory()
            time.sleep(60)

    def _alarm_timer(self, command: str) -> str:
        if "set alarm" in command or "alarm" in command:
            match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", command, re.IGNORECASE)
            if not match:
                return "Please specify a time for the alarm."
            hour = int(match.group(1))
            minute = int(match.group(2) or 0)
            ampm = match.group(3)
            if ampm:
                if ampm.lower() == "pm" and hour < 12:
                    hour += 12
                if ampm.lower() == "am" and hour == 12:
                    hour = 0
            target = datetime.datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
            if target < datetime.datetime.now():
                target += datetime.timedelta(days=1)
            delay = (target - datetime.datetime.now()).total_seconds()
            threading.Timer(delay, lambda: self._speak("Alarm ringing. Time is up.")).start()
            return f"Alarm set for {target.strftime('%I:%M %p')}."
        if "set timer" in command or "timer" in command:
            match = re.search(r"(\d+)\s*(seconds|minutes|hours)?", command, re.IGNORECASE)
            if not match:
                return "Please tell me how long to set the timer."
            value = int(match.group(1))
            unit = match.group(2) or "seconds"
            seconds = value * (60 if "minute" in unit else 3600 if "hour" in unit else 1)
            threading.Timer(seconds, lambda: self._speak("Timer finished.")).start()
            return f"Timer set for {value} {unit}."
        return "Please say 'set alarm' or 'set timer'."

    def _calculate_expression(self, command: str) -> str:
        expression = command.lower().replace("calculate", "").strip()
        if not expression:
            return "Please tell me what to calculate."
        try:
            expression = re.sub(r"[^0-9\.\+\-\*\/\(\) ]", "", expression)
            result = eval(expression, {"__builtins__": None}, {})
            return f"The result is {result}."
        except Exception:
            return "I couldn't calculate that expression. Please use a valid numeric expression."

    def _convert_units(self, command: str) -> str:
        if "km to miles" in command:
            return "1 kilometer is 0.621371 miles."
        if "miles to km" in command or "miles to kilometers" in command:
            return "1 mile is 1.60934 kilometers."
        if "celsius to fahrenheit" in command or "°c to °f" in command:
            return "C to F formula: (C * 9/5) + 32."
        if "fahrenheit to celsius" in command or "°f to °c" in command:
            return "F to C formula: (F - 32) * 5/9."
        if "kg to lb" in command or "kilograms to pounds" in command:
            return "1 kilogram is 2.20462 pounds."
        if "lb to kg" in command or "pounds to kilograms" in command:
            return "1 pound is 0.453592 kilograms."
        return "I can convert km to miles, miles to km, Celsius to Fahrenheit, Fahrenheit to Celsius, kg to lb, and lb to kg."

    def _open_pdf_reader(self, command: str) -> str:
        filename = command.lower().replace("open pdf", "").replace("read pdf", "").strip()
        if not filename:
            filename = filedialog.askopenfilename(title="Select PDF file", filetypes=[("PDF files", "*.pdf")])
        path = Path(filename)
        if not path.exists():
            return "PDF file not found."
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            else:
                subprocess.Popen(["xdg-open", str(path)])
            return f"Opened PDF: {path.name}."
        except Exception as exc:
            return f"Could not open PDF: {exc}"

    def _sort_excel_data(self, command: str) -> str:
        filename = command.lower().replace("sort excel", "").replace("sort spreadsheet", "").strip()
        if not filename:
            filename = filedialog.askopenfilename(title="Select Excel file", filetypes=[("Excel files", "*.xlsx;*.xls")])
        path = Path(filename)
        if not path.exists():
            return "Excel file not found."
        if "by" in command:
            column = command.split("by", 1)[1].strip()
        else:
            column = None
        if not column:
            webbrowser.open(str(path))
            return f"Opened Excel file {path.name}. Please sort data in your spreadsheet application."
        return f"Open {path.name} and sort by {column} in your spreadsheet application."

    def _summarize_data(self, command: str) -> str:
        text = command.lower().replace("summarize data", "").replace("data summarizer", "").strip()
        if not text:
            return "Please provide the text or data you'd like summarized."
        sentences = re.split(r"(?<=[.!?]) ", text)
        return "Summary: " + " ".join(sentences[:2])

    def _open_media_file(self, command: str, file_type: str) -> str:
        filename = re.sub(r"open (?:image|music|video|photo|song|movie)", "", command, flags=re.IGNORECASE).strip()
        if not filename:
            filename = filedialog.askopenfilename(title=f"Select {file_type}", filetypes=[(f"{file_type.capitalize()} files", "*.*")])
        path = Path(filename)
        if not path.exists():
            return f"{file_type.capitalize()} file not found."
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            else:
                subprocess.Popen(["xdg-open", str(path)])
            return f"Opened {file_type}: {path.name}."
        except Exception as exc:
            return f"Could not open {file_type}: {exc}"

    def _record_voice(self, command: str) -> str:
        duration_match = re.search(r"(\d+)\s*(seconds|minutes)", command, re.IGNORECASE)
        duration = int(duration_match.group(1)) if duration_match else 10
        if "minute" in command.lower() and duration_match:
            duration *= 60
        return "Voice recorder requires additional audio libraries. Install sounddevice or a similar package."

    def _set_password(self, command: str) -> str:
        password = command.lower().replace("set password", "").strip()
        if not password:
            return "Please provide a password to set."
        self.user_memory["password_hash"] = hashlib.sha256(password.encode()).hexdigest()
        self._save_user_memory()
        return "Password protection enabled."

    def _authenticate_voice(self, command: str) -> str:
        return "Voice authentication requires a dedicated microphone model and is not fully implemented."

    def _face_recognition(self, command: str) -> str:
        return "Face recognition requires additional libraries such as OpenCV and is not implemented in this version."


def main() -> None:
    root = tk.Tk()
    assistant = DesktopAssistant(root)
    threading.Thread(target=assistant._reminder_worker, daemon=True).start()
    root.mainloop()


if __name__ == "__main__":
    main()
