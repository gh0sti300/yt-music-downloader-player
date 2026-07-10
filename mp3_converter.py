#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox, filedialog
import subprocess
import os
import json
import socket
import random
from typing import Optional
from PIL import Image, ImageTk


# ── CONFIG ────────────────────────────────────────────────────────────────────

class Config:
    CARTELLA_MUSICA: str = "/home/viktor/arch-backup/music"
    FONT_MONO: tuple = ("JetBrains Mono", 10)
    FONT_TITLE: tuple = ("JetBrains Mono", 12, "bold")
    WIDGET_BG: str = "#0a0700"
    WIDGET_FG: str = "#ffb300"
    WIDGET_BD: int = 0
    ACCENT: str = "#ff6a00"
    BORDER: str = "#ff6a00"
    MPV_SOCKET: str = "/tmp/mpv_socket"
    COOKIES_PATH: str = "/home/viktor/www.youtube.com_cookies.txt"
    
    QUALITA: dict = {"Bassa": "128", "Media": "192", "Alta": "320"}
    FORMATI_AUDIO: tuple = (".mp3", ".wav", ".flac", ".m4a", ".ogg")
    DOWNLOAD_TIMEOUT: int = 3600
    SEARCH_TIMEOUT: int = 30


config = Config()


# ── STATE ───────────────────────────────────────────────────────────────────

class PlayerState:
    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.in_pausa: bool = False
        self.indice_attuale: Optional[int] = None
        self.loop_attivo: bool = False
        self.shuffle_attivo: bool = False
        self.play_button: Optional[tk.Button] = None
    
    def is_playing(self) -> bool:
        return self.process is not None and self.process.poll() is None


player_state = PlayerState()


# ── IPC helpers ─────────────────────────────────────────────────────────────

def mpv_command(*args) -> None:
    """Invia un comando JSON al socket IPC di mpv."""
    if not os.path.exists(config.MPV_SOCKET):
        print(f"Socket {config.MPV_SOCKET} non trovato (mpv non avviato?)")
        return
    
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(config.MPV_SOCKET)
            cmd = json.dumps({"command": list(args)}) + "\n"
            s.sendall(cmd.encode())
    except ConnectionRefusedError:
        print("Connessione al socket mpv rifiutata")
    except Exception as e:
        print(f"Errore comunicazione con mpv: {e}")


# ── UTILITY ─────────────────────────────────────────────────────────────────

def verifica_url(url: str) -> bool:
    """Verifica se l'URL è valido."""
    return url.startswith("http://") or url.startswith("https://")


def mostra_notifica(titolo: str, messaggio: str) -> None:
    """Mostra una notifica di sistema."""
    try:
        subprocess.Popen(["notify-send", titolo, messaggio, "-t", "1500"])
    except Exception:
        pass


# ── CONVERTER ───────────────────────────────────────────────────────────────

def scarica_audio() -> None:
    """Scarica un singolo file audio da YouTube."""
    url = entry_url.get().strip()
    if not url:
        messagebox.showerror("Errore", "Inserisci un link!")
        return

    if not verifica_url(url):
        messagebox.showerror("Errore", "URL non valido!")
        return

    bitrate = config.QUALITA[var_qualita.get()]
    
    # Mostra messaggio di inizio download
    label_status.config(text="⬇️ Download in corso...")
    root.update()

    try:
        result = subprocess.run([
            "yt-dlp",
            "-x",
            "--audio-format", "mp3",
            "--audio-quality", bitrate,
            "--write-thumbnail",
            "--convert-thumbnails", "jpg",
            "--cookies", config.COOKIES_PATH,
            "-o", os.path.join(config.CARTELLA_MUSICA, "%(title)s.%(ext)s"),
            url
        ], timeout=config.DOWNLOAD_TIMEOUT, capture_output=True, text=True)
        
        if result.returncode == 0:
            messagebox.showinfo("Fatto", "Download completato!")
            mostra_notifica("Download", "Completato!")
        else:
            error_msg = result.stderr or "Errore sconosciuto"
            messagebox.showerror("Errore", error_msg)
            print(f"Errore yt-dlp: {error_msg}")
            
    except subprocess.TimeoutExpired:
        messagebox.showerror("Errore", "Download scaduto timeout (1 ora)")
    except FileNotFoundError:
        messagebox.showerror("Errore", "yt-dlp non trovato.\nInstallalo con: pip install yt-dlp")
    except Exception as e:
        messagebox.showerror("Errore", str(e))
    finally:
        label_status.config(text="")
        carica_canzoni()


def scarica_da_csv() -> None:
    """Legge un file CSV esportato da Spotify e scarica tutte le tracce."""
    file_csv = filedialog.askopenfilename(
        title="Scegli il file CSV della playlist",
        initialdir=os.path.expanduser("~/playlist_spotify"),
        filetypes=[("File CSV", "*.csv"), ("Tutti i file", "*.*")]
    )
    
    if not file_csv:
        return  
    
    import csv
    canzoni = []
    try:
        with open(file_csv, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                titolo = row.get("Track Name", "").strip()
                artista = row.get("Artist Name(s)", "").strip()
                if titolo and artista:
                    canzoni.append((titolo, artista))
    except Exception as e:
        messagebox.showerror("Errore", f"Impossibile leggere il CSV: {e}")
        return

    if not canzoni:
        messagebox.showinfo("Info", "Nessuna canzone trovata nel file CSV.")
        return

    # Controlla quali canzoni sono già presenti
    canzoni_esistenti = set()
    try:
        for file in os.listdir(config.CARTELLA_MUSICA):
            if file.lower().endswith(config.FORMATI_AUDIO):
                nome = os.path.splitext(file)[0].lower()
                canzoni_esistenti.add(nome)
    except FileNotFoundError:
        messagebox.showerror("Errore", f"Cartella non trovata: {config.CARTELLA_MUSICA}")
        return

    # Filtra le canzoni da scaricare
    da_scaricare = []
    gia_presenti = 0
    
    for titolo, artista in canzoni:
        titolo_norm = titolo.lower()
        artista_norm = artista.lower()
        query_combinata = f"{artista_norm} {titolo_norm}"
        
        trovata = False
        for esistente in canzoni_esistenti:
            if query_combinata in esistente:
                trovata = True
                break
            elif esistente.startswith(artista_norm) and artista_norm:
                if titolo_norm in esistente:
                    trovata = True
                    break
        
        if trovata:
            gia_presenti += 1
        else:
            da_scaricare.append((titolo, artista))

    if not da_scaricare:
        messagebox.showinfo("Fatto", f"Tutte le {len(canzoni)} canzoni sono già presenti!")
        return

    if not messagebox.askyesno(
        "Scarica Playlist",
        f"Trovate: {len(canzoni)} canzoni\n"
        f"Già presenti: {gia_presenti}\n"
        f"Da scaricare: {len(da_scaricare)}\n\n"
        f"Procedere?"
    ):
        return

    bitrate = config.QUALITA[var_qualita.get()]
    scaricati = 0
    errori = 0

    for i, (titolo, artista) in enumerate(da_scaricare, 1):
        query = f"{artista} - {titolo} audio"
        label_status.config(text=f"⬇️ {i}/{len(da_scaricare)}: {artista} - {titolo}")
        root.update()
        
        print(f"🔍 Cercando: {query}")
        try:
            result = subprocess.run(
                ["yt-dlp", f"ytsearch1:{query}", "--get-url", "--flat-playlist", "--print", "webpage_url"],
                capture_output=True, text=True, timeout=config.SEARCH_TIMEOUT
            )
            url = result.stdout.strip()

            if url and url.startswith("http"):
                subprocess.run([
                    "yt-dlp",
                    "-x",
                    "--audio-format", "mp3",
                    "--audio-quality", bitrate,
                    "--write-thumbnail",
                    "--convert-thumbnails", "jpg",
                    "--cookies", config.COOKIES_PATH,
                    "-o", os.path.join(config.CARTELLA_MUSICA, "%(title)s.%(ext)s"),
                    url
                ], timeout=config.DOWNLOAD_TIMEOUT)
                scaricati += 1
                print(f"   ✅ Scaricato: {artista} - {titolo}")
            else:
                errori += 1
                print(f"   ❌ Nessun risultato per: {query}")
        except subprocess.TimeoutExpired:
            errori += 1
            print(f"   ❌ Timeout per: {query}")
        except Exception as e:
            print(f"   ❌ Errore: {e}")
            errori += 1

    label_status.config(text="")
    messagebox.showinfo("Fatto", f"Scaricati: {scaricati}\nErrori: {errori}\nGià presenti: {gia_presenti}")
    carica_canzoni()


def scarica_playlist_yt() -> None:
    """Scarica tutti i video di una playlist YouTube."""
    playlist_url = entry_url.get().strip()
    if not playlist_url:
        messagebox.showerror("Errore", "Inserisci l'URL della playlist!")
        return

    bitrate = config.QUALITA[var_qualita.get()]
    
    if not messagebox.askyesno("Scarica Playlist", "Scaricare TUTTE le canzoni della playlist?"):
        return

    try:
        canzoni_esistenti = set()
        for file in os.listdir(config.CARTELLA_MUSICA):
            if file.lower().endswith(config.FORMATI_AUDIO):
                nome = os.path.splitext(file)[0].lower()
                canzoni_esistenti.add(nome)

        result = subprocess.run(
            ["yt-dlp", "--flat-playlist", "--print", "%(title)s", "--yes-playlist", playlist_url],
            capture_output=True, text=True, timeout=60
        )
        titoli_playlist = result.stdout.strip().split("\n")
        
        da_scaricare = []
        gia_presenti = 0
        for titolo in titoli_playlist:
            if not titolo.strip():
                continue
            titolo_lower = titolo.lower()
            
            trovato = False
            for esistente in canzoni_esistenti:
                if len(titolo_lower) >= 4 and titolo_lower in esistente:
                    trovato = True
                    break
                elif len(esistente) >= 4 and esistente in titolo_lower:
                    trovato = True
                    break
            
            if trovato:
                gia_presenti += 1
            else:
                da_scaricare.append(titolo)

        if not da_scaricare:
            messagebox.showinfo("Fatto", f"Tutte le {len(titoli_playlist)} canzoni sono già presenti!")
            return

        if not messagebox.askyesno(
            "Scarica Playlist",
            f"Trovate: {len(titoli_playlist)} canzoni\n"
            f"Già presenti: {gia_presenti}\n"
            f"Da scaricare: {len(da_scaricare)}\n\n"
            f"Procedere?"
        ):
            return

        for i, titolo in enumerate(da_scaricare, 1):
            label_status.config(text=f"⬇️ {i}/{len(da_scaricare)}: {titolo}")
            root.update()
            
            print(f"⬇️  Scaricando: {titolo}")
            subprocess.run([
                "yt-dlp",
                "-x",
                "--audio-format", "mp3",
                "--audio-quality", bitrate,
                "--write-thumbnail",
                "--convert-thumbnails", "jpg",
                "--cookies", config.COOKIES_PATH,
                "-o", os.path.join(config.CARTELLA_MUSICA, "%(title)s.%(ext)s"),
                f"ytsearch1:{titolo} audio"
            ], timeout=config.DOWNLOAD_TIMEOUT)
        
        label_status.config(text="")
        messagebox.showinfo("Fatto", f"Scaricati: {len(da_scaricare)}\nGià presenti: {gia_presenti}")
        carica_canzoni()
    except Exception as e:
        messagebox.showerror("Errore", str(e))


# ── PLAYER ──────────────────────────────────────────────────────────────────

def carica_canzoni() -> None:
    """Carica la lista delle canzoni nella listbox."""
    lista.delete(0, tk.END)
    filtro = search_var.get().lower()
    
    try:
        files = sorted(os.listdir(config.CARTELLA_MUSICA))
    except FileNotFoundError:
        messagebox.showerror("Errore", f"Cartella non trovata: {config.CARTELLA_MUSICA}")
        return
    
    for file in files:
        if file.lower().endswith(config.FORMATI_AUDIO) and filtro in file.lower():
            lista.insert(tk.END, file)


def mostra_cover(file_audio: str) -> None:
    """Mostra la copertina della canzone."""
    nome_base = os.path.splitext(file_audio)[0]
    path_thumb = os.path.join(config.CARTELLA_MUSICA, nome_base + ".jpg")
    try:
        img = Image.open(path_thumb)
        img = img.resize((300, 300))
        img_tk = ImageTk.PhotoImage(img)
        label_cover.config(image=img_tk, text="", bg=config.WIDGET_BG)
        label_cover.image = img_tk
    except Exception:
        # Placeholder estetico se non c'è copertina
        label_cover.config(image='', text="No Cover", bg="#1a1000", fg="#555")


def update_play_button() -> None:
    """Aggiorna l'icona del pulsante play/pause."""
    if not player_state.play_button:
        return
    if player_state.process is None or player_state.in_pausa:
        player_state.play_button.config(text="▶")
    else:
        player_state.play_button.config(text="⏸")


def ferma_player() -> None:
    """Ferma il player mpv."""
    if player_state.process and player_state.process.poll() is None:
        player_state.process.terminate()
        try:
            player_state.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            player_state.process.kill()
    player_state.process = None
    player_state.in_pausa = False


def avvia_canzone(indice: int) -> None:
    """Avvia la riproduzione della canzone all'indice specificato."""
    player_state.indice_attuale = indice
    file = lista.get(indice)
    percorso = os.path.join(config.CARTELLA_MUSICA, file)

    mostra_cover(file)
    ferma_player()

    if os.path.exists(config.MPV_SOCKET):
        os.remove(config.MPV_SOCKET)

    player_state.in_pausa = False

    player_state.process = subprocess.Popen([
        "mpv",
        "--no-video",
        "--really-quiet",
        f"--input-ipc-server={config.MPV_SOCKET}",
        percorso
    ])

    update_play_button()

    nome_canzone = os.path.splitext(file)[0]
    current_song_label.config(text=f"In riproduzione: {nome_canzone}")


def toggle_play() -> None:
    """Alterna tra play e pause."""
    if player_state.process and player_state.process.poll() is None:
        if player_state.in_pausa:
            mpv_command("set_property", "pause", False)
            player_state.in_pausa = False
            current_text = current_song_label.cget("text")
            if current_text.startswith("In pausa:"):
                current_song_label.config(text=current_text.replace("In pausa: ", "In riproduzione: "))
        else:
            mpv_command("set_property", "pause", True)
            player_state.in_pausa = True
            current_text = current_song_label.cget("text")
            if current_text.startswith("In riproduzione:"):
                current_song_label.config(text=current_text.replace("In riproduzione: ", "In pausa: "))
        update_play_button()
        return

    selezione = lista.curselection()
    if selezione:
        avvia_canzone(selezione[0])


def stop() -> None:
    """Ferma la riproduzione."""
    ferma_player()
    update_play_button()
    current_song_label.config(text="Nessuna canzone in riproduzione")


def next_song() -> None:
    """Passa alla canzone successiva."""
    if player_state.indice_attuale is None:
        return
    nuovo = player_state.indice_attuale + 1
    if nuovo < lista.size():
        lista.selection_clear(0, tk.END)
        lista.select_set(nuovo)
        avvia_canzone(nuovo)


def prev_song() -> None:
    """Passa alla canzone precedente."""
    if player_state.indice_attuale is None:
        return
    nuovo = player_state.indice_attuale - 1
    if nuovo >= 0:
        lista.selection_clear(0, tk.END)
        lista.select_set(nuovo)
        avvia_canzone(nuovo)


def auto_play() -> None:
    """Gestisce la riproduzione automatica alla fine di ogni canzone."""
    if player_state.process and player_state.process.poll() is not None and not player_state.in_pausa:
        player_state.process = None
        update_play_button()
        
        if player_state.loop_attivo and player_state.indice_attuale is not None:
            lista.selection_clear(0, tk.END)
            lista.select_set(player_state.indice_attuale)
            avvia_canzone(player_state.indice_attuale)
        elif player_state.shuffle_attivo:
            idx = random.randint(0, lista.size() - 1)
            lista.selection_clear(0, tk.END)
            lista.select_set(idx)
            avvia_canzone(idx)
        else:
            next_song()

    root.after(1000, auto_play)


def auto_refresh() -> None:
    """Aggiorna automaticamente la lista delle canzoni."""
    carica_canzoni()
    root.after(5000, auto_refresh)


# ── LOOP / SHUFFLE ──────────────────────────────────────────────────────────

def loop_song() -> None:
    """Attiva/disattiva la riproduzione in loop."""
    player_state.loop_attivo = not player_state.loop_attivo
    stato = "ON" if player_state.loop_attivo else "OFF"
    mostra_notifica("Loop", stato)


def shuffle_song() -> None:
    """Attiva/disattiva la riproduzione casuale."""
    player_state.shuffle_attivo = not player_state.shuffle_attivo
    stato = "ON" if player_state.shuffle_attivo else "OFF"
    mostra_notifica("Shuffle", stato)


# ── GUI ─────────────────────────────────────────────────────────────────────

root = tk.Tk(className="mp3-player")
root.title("YT → MP3 Converter + Player")
root.geometry("1000x600")
root.minsize(800, 500)
root.configure(bg=config.WIDGET_BG)

# Layout principale
frame_sx = tk.Frame(root, bg=config.WIDGET_BG, padx=20, pady=20)
frame_sx.grid(row=0, column=0, sticky="ns")

# Separatore verticale
separator = tk.Frame(root, width=2, bg=config.BORDER)
separator.grid(row=0, column=1, sticky="ns")

frame_dx = tk.Frame(root, bg=config.WIDGET_BG, padx=20, pady=20)
frame_dx.grid(row=0, column=2, sticky="nsew")

root.columnconfigure(2, weight=1)
root.rowconfigure(0, weight=1)

# ── Converter (sinistra) ────────────────────────────────────────────────────
tk.Label(frame_sx, text="Smolla il link", bg=config.WIDGET_BG, fg=config.ACCENT,
         font=config.FONT_TITLE).pack(pady=(0, 10), anchor="w")

entry_url = tk.Entry(frame_sx, width=28, bg="#1a1000", fg=config.WIDGET_FG,
                     insertbackground=config.WIDGET_FG, relief="flat",
                     highlightbackground=config.BORDER, highlightcolor=config.ACCENT,
                     highlightthickness=1, font=config.FONT_MONO)
entry_url.pack(pady=(0, 15), anchor="w")
entry_url.bind("<Return>", lambda e: scarica_audio())

tk.Label(frame_sx, text="Qualità", bg=config.WIDGET_BG, fg=config.WIDGET_FG,
         font=config.FONT_MONO).pack(anchor="w")

var_qualita = tk.StringVar(root, value="Media")
menu = tk.OptionMenu(frame_sx, var_qualita, *config.QUALITA.keys())
menu.config(bg="#1a1000", fg=config.WIDGET_FG, relief="flat",
            highlightbackground=config.BORDER, highlightthickness=1, bd=0,
            font=config.FONT_MONO, activebackground="#3d2800", 
            activeforeground=config.ACCENT, indicatoron=0, width=26)
menu["menu"].config(bg="#1a1000", fg=config.WIDGET_FG, font=config.FONT_MONO,
                    activebackground="#3d2800", activeforeground=config.ACCENT,
                    relief="flat", bd=0)
menu.pack(pady=(0, 20), anchor="w")

# Stile pulsanti
btn_style = {
    "bg": "#1a1000", "fg": config.ACCENT, "relief": "flat", "bd": 0,
    "highlightthickness": 0, "cursor": "hand2", "font": config.FONT_MONO,
    "activebackground": config.ACCENT, "activeforeground": "#000000"
}

tk.Button(frame_sx, text="Scarica canzone", command=scarica_audio,
          **btn_style).pack(fill=tk.X, pady=5)

tk.Button(frame_sx, text="Scarica da CSV", command=scarica_da_csv,
          **btn_style).pack(fill=tk.X, pady=5)

tk.Button(frame_sx, text="Scarica Playlist YT", command=scarica_playlist_yt,
          **btn_style).pack(fill=tk.X, pady=5)

label_status = tk.Label(frame_sx, text="", bg=config.WIDGET_BG, fg=config.WIDGET_FG,
                        font=config.FONT_MONO)
label_status.pack(pady=15, anchor="w")

# Separatore orizzontale per la copertina
sep_cover = tk.Frame(frame_sx, height=2, bg=config.BORDER)
sep_cover.pack(fill=tk.X, pady=20)

# Copertina
label_cover = tk.Label(frame_sx, bg="#1a1000", fg="#555", text="No Cover",
                       font=("JetBrains Mono", 8),
                       highlightbackground=config.BORDER, highlightthickness=1)
label_cover.pack(pady=(10, 0), anchor="w")

# ── Player (destra) ─────────────────────────────────────────────────────────
tk.Label(frame_dx, text="Player", bg=config.WIDGET_BG, fg=config.ACCENT,
         font=config.FONT_TITLE).pack(pady=(0, 10), anchor="w")

search_var = tk.StringVar()
entry_search = tk.Entry(frame_dx, textvariable=search_var,
                        bg="#1a1000", fg=config.WIDGET_FG, font=config.FONT_MONO,
                        relief="flat", bd=0, highlightbackground=config.BORDER,
                        highlightthickness=1, insertbackground=config.WIDGET_FG)
entry_search.pack(fill=tk.X, pady=(0, 10))
search_var.trace_add("write", lambda *a: carica_canzoni())

# Frame per lista e scrollbar
frame_lista = tk.Frame(frame_dx, bg=config.WIDGET_BG)
frame_lista.pack(fill=tk.BOTH, expand=True)

scrollbar = tk.Scrollbar(frame_lista, bg=config.WIDGET_BG, troughcolor="#1a1000", 
                         highlightthickness=0, width=8)
scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

lista = tk.Listbox(frame_lista, bg="#0f0a00", fg=config.WIDGET_FG,
                   font=config.FONT_MONO, width=30, height=18,
                   selectbackground="#3d2800", selectforeground=config.ACCENT,
                   highlightthickness=0, borderwidth=0, relief="flat",
                   yscrollcommand=scrollbar.set, padx=5)
lista.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
scrollbar.config(command=lista.yview)

lista.bind("<Double-Button-1>", lambda e: avvia_canzone(lista.curselection()[0])
           if lista.curselection() else None)

# Barra dei controlli (in basso a destra)
frame_controls_bg = tk.Frame(frame_dx, bg="#1a1000", pady=10)
frame_controls_bg.pack(fill=tk.X, side=tk.BOTTOM, pady=(10, 0))

frame_bottoni = tk.Frame(frame_controls_bg, bg="#1a1000")
frame_bottoni.pack()

# Stile controlli player
ctrl_style = {
    "bg": "#1a1000", "fg": config.WIDGET_FG, "relief": "flat", "bd": 0,
    "highlightthickness": 0, "cursor": "hand2", "font": ("JetBrains Mono", 14),
    "activebackground": config.ACCENT, "activeforeground": "#000000",
    "padx": 10, "pady": 5
}

for testo, comando in [
    ("↺", carica_canzoni),
    ("⏮", prev_song),
    ("▶", toggle_play),
    ("⏭", next_song),
    ("⏹", stop),
    ("↳↰", loop_song),
    ("⇄", shuffle_song),
]:
    btn = tk.Button(frame_bottoni, text=testo, command=comando, **ctrl_style)
    btn.pack(side=tk.LEFT, padx=4)
    if testo == "▶":
        player_state.play_button = btn

current_song_label = tk.Label(
    frame_dx,
    text="Nessuna canzone in riproduzione",
    bg=config.WIDGET_BG,
    fg=config.ACCENT,
    font=config.FONT_MONO,
    anchor="w"
)
current_song_label.pack(fill=tk.X, pady=(5, 0))

carica_canzoni()
auto_refresh()
auto_play()

root.mainloop()
