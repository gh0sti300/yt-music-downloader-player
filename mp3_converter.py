#!/usr/bin/env python3
import tkinter as tk
from tkinter import messagebox
import subprocess
import os
import json
import socket
import threading
import random
import time
from PIL import Image, ImageTk

# CONFIG
CARTELLA_MUSICA = "/home/viktor/arch-backup/music"
FONT_MONO = ("JetBrains Mono", 10)
WIDGET_BG = "#0a0700"
WIDGET_FG = "#ffb300"
WIDGET_BD = 1
ACCENT = "#ff6a00"
BORDER = "#ff6a00"
MPV_SOCKET = "/tmp/mpv_socket"

QUALITA = {"Bassa": "128", "Media": "192", "Alta": "320"}
FORMATI_AUDIO = (".mp3", ".wav", ".flac", ".m4a", ".ogg")

player_process = None
in_pausa = False
indice_attuale = None
play_button = None
loop_attivo = False
shuffle_attivo = False


# ── IPC helpers ─────────────────────────────────────────────────────────────

def mpv_command(*args):
    """Invia un comando JSON al socket IPC di mpv."""
    # Verifica che il socket esista prima di tentare la connessione
    if not os.path.exists(MPV_SOCKET):
        print(f"Socket {MPV_SOCKET} non trovato (mpv non avviato?)")
        return
    
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(MPV_SOCKET)
            cmd = json.dumps({"command": list(args)}) + "\n"
            s.sendall(cmd.encode())
    except ConnectionRefusedError:
        print("Connessione al socket mpv rifiutata")
    except Exception as e:
        print(f"Errore comunicazione con mpv: {e}")


# ── CONVERTER ───────────────────────────────────────────────────────────────

def scarica_audio():
    url = entry_url.get().strip()
    if not url:
        messagebox.showerror("Errore", "Inserisci un link!")
        return

    bitrate = QUALITA[var_qualita.get()]
    try:
        subprocess.run([
            "yt-dlp",
            "-x",
            "--audio-format", "mp3",
            "--audio-quality", bitrate,
            "--write-thumbnail",
            "--convert-thumbnails", "jpg",
            "--cookies", "/home/viktor/www.youtube.com_cookies.txt",
            "-o", os.path.join(CARTELLA_MUSICA, "%(title)s.%(ext)s"),
            url
        ], timeout=3600)  # Timeout di 1 ora per evitare blocchi infiniti
        messagebox.showinfo("Fatto", "Download completato!")
        carica_canzoni()
    except subprocess.TimeoutExpired:
        messagebox.showerror("Errore", "Download scaduto timeout (1 ora)")
        print("Errore: download scaduto")
    except FileNotFoundError:
        messagebox.showerror("Errore", "yt-dlp non trovato. Installalo con: pip install yt-dlp")
        print("Errore: yt-dlp non installato")
    except Exception as e:
        messagebox.showerror("Errore", str(e))
        print(f"Errore durante il download: {e}")

def scarica_da_csv():
    """Legge un file CSV esportato da Spotify e scarica tutte le tracce."""
    from tkinter import filedialog
    
    # Finestra per scegliere il file CSV
    file_csv = filedialog.askopenfilename(
        title="Scegli il file CSV della playlist",
        initialdir=os.path.expanduser("~/playlist_spotify"),
        filetypes=[("File CSV", "*.csv"), ("Tutti i file", "*.*")]
    )
    
    if not file_csv:
        return  
    
    import csv
    canzoni = []
    with open(file_csv, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            titolo = row.get("Track Name", "").strip()
            artista = row.get("Artist Name(s)", "").strip()
            if titolo and artista:
                canzoni.append((titolo, artista))

    if not canzoni:
        messagebox.showinfo("Fatto", "Nessuna canzone trovata nel file CSV.")
        return

    # Controlla quali canzoni sono già presenti nella libreria
    canzoni_esistenti = set()
    for file in os.listdir(CARTELLA_MUSICA):
        if file.lower().endswith(FORMATI_AUDIO):
            nome = os.path.splitext(file)[0].lower()
            canzoni_esistenti.add(nome)

    # Filtra solo le canzoni non ancora scaricate (matching più preciso)
    da_scaricare = []
    gia_presenti = 0
    for titolo, artista in canzoni:
        # Normalizza titolo e artista per un matching più preciso
        titolo_norm = titolo.lower()
        artista_norm = artista.lower()
        
        # Combina titolo e artista per una ricerca più accurata
        query_combinata = f"{artista_norm} {titolo_norm}"
        
        trovata = False
        for esistente in canzoni_esistenti:
            # Verifica se la combinazione artista-titolo è contenuta nel nome del file
            # oppure se il titolo completo match esattamente (o parte significativa)
            if query_combinata in esistente:
                # Match molto preciso (artista + titolo nel nome del file)
                trovata = True
                break
            elif esistente.startswith(artista_norm) and artista_norm:
                # L'artista è all'inizio del nome del file
                if titolo_norm in esistente:
                    trovata = True
                    break
        
        if trovata:
            gia_presenti += 1
        else:
            da_scaricare.append((titolo, artista))

    if not da_scaricare:
        messagebox.showinfo("Fatto", f"Tutte le {len(canzoni)} canzoni sono già presenti nella libreria!")
        return

    if not messagebox.askyesno(
        "Scarica Playlist",
        f"Trovate {len(canzoni)} canzoni nel CSV.\n"
        f"Già presenti: {gia_presenti}\n"
        f"Da scaricare: {len(da_scaricare)}\n\n"
        f"Procedere con il download?"
    ):
        return

    bitrate = QUALITA[var_qualita.get()]
    scaricati = 0
    errori = 0

    for titolo, artista in da_scaricare:
        query = f"{artista} - {titolo} audio"
        print(f"🔍 Cercando: {query}")
        try:
            # Cerca l'URL su YouTube con timeout
            result = subprocess.run(
                ["yt-dlp", f"ytsearch1:{query}", "--get-url", "--flat-playlist", "--print", "webpage_url"],
                capture_output=True, text=True, timeout=30
            )
            url = result.stdout.strip()

            if url and url.startswith("http"):
                # Scarica usando yt-dlp con timeout
                subprocess.run([
                    "yt-dlp",
                    "-x",
                    "--audio-format", "mp3",
                    "--audio-quality", bitrate,
                    "--write-thumbnail",
                    "--convert-thumbnails", "jpg",
                    "--cookies", "/home/viktor/www.youtube.com_cookies.txt",
                    "-o", os.path.join(CARTELLA_MUSICA, "%(title)s.%(ext)s"),
                    url
                ], timeout=3600)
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

    messagebox.showinfo("Fatto", f"Scaricati: {scaricati}\nErrori: {errori}\nGià presenti: {gia_presenti}")
    carica_canzoni()


def scarica_playlist_yt():
    """Scarica tutti i video di una playlist YouTube, saltando le canzoni già presenti."""
    playlist_url = entry_url.get().strip()
    if not playlist_url:
        messagebox.showerror("Errore", "Inserisci l'URL della playlist YouTube!")
        return

    bitrate = QUALITA[var_qualita.get()]
    
    if not messagebox.askyesno("Scarica Playlist", "Scaricare TUTTE le canzoni della playlist?\n\nPotrebbe volerci molto tempo e spazio."):
        return

    try:
        # Prima ottieni la lista dei titoli già presenti nella libreria
        canzoni_esistenti = set()
        for file in os.listdir(CARTELLA_MUSICA):
            if file.lower().endswith(FORMATI_AUDIO):
                nome = os.path.splitext(file)[0].lower()
                canzoni_esistenti.add(nome)

        # Ottieni i titoli della playlist SENZA scaricare
        result = subprocess.run(
            ["yt-dlp", "--flat-playlist", "--print", "%(title)s", "--yes-playlist", playlist_url],
            capture_output=True, text=True, timeout=60
        )
        titoli_playlist = result.stdout.strip().split("\n")
        
        # Filtra quelli già presenti (matching migliorato)
        da_scaricare = []
        gia_presenti = 0
        for titolo in titoli_playlist:
            if not titolo.strip():
                continue
            # Controlla se il titolo (o parte significativa) è già nella libreria
            trovato = False
            titolo_lower = titolo.lower()
            
            for esistente in canzoni_esistenti:
                # Match più preciso: richiede almeno 4 caratteri consecutivi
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
            messagebox.showinfo("Fatto", f"Tutte le {len(titoli_playlist)} canzoni sono già presenti nella libreria!")
            return

        if not messagebox.askyesno(
            "Scarica Playlist",
            f"Trovate {len(titoli_playlist)} canzoni nella playlist.\n"
            f"Già presenti: {gia_presenti}\n"
            f"Da scaricare: {len(da_scaricare)}\n\n"
            f"Procedere con il download?"
        ):
            return

        # Scarica solo quelle mancanti
        for titolo in da_scaricare:
            print(f"⬇️  Scaricando: {titolo}")
            subprocess.run([
                "yt-dlp",
                "-x",
                "--audio-format", "mp3",
                "--audio-quality", bitrate,
                "--write-thumbnail",
                "--convert-thumbnails", "jpg",
                "--cookies", "/home/viktor/www.youtube.com_cookies.txt",
                "-o", os.path.join(CARTELLA_MUSICA, "%(title)s.%(ext)s"),
                f"ytsearch1:{titolo} audio"  # Cerca il titolo e scarica il primo risultato
            ], timeout=3600)
        
        messagebox.showinfo("Fatto", f"Scaricati: {len(da_scaricare)}\nGià presenti: {gia_presenti}")
        carica_canzoni()
    except Exception as e:
        messagebox.showerror("Errore", str(e))

# ── PLAYER ──────────────────────────────────────────────────────────────────

def carica_canzoni():
    lista.delete(0, tk.END)
    filtro = search_var.get().lower()
    for file in sorted(os.listdir(CARTELLA_MUSICA)):
        if file.lower().endswith(FORMATI_AUDIO) and filtro in file.lower():
            lista.insert(tk.END, file)


def mostra_cover(file_audio):
    nome_base = os.path.splitext(file_audio)[0]
    path_thumb = os.path.join(CARTELLA_MUSICA, nome_base + ".jpg")
    try:
        img = Image.open(path_thumb)
        img = img.resize((150, 90))
        img_tk = ImageTk.PhotoImage(img)
        label_cover.config(image=img_tk)
        label_cover.image = img_tk
    except Exception:
        label_cover.config(image='')


def update_play_button():
    if not play_button:
        return
    if player_process is None or in_pausa:
        play_button.config(text="▶")
    else:
        play_button.config(text="⏸")


def avvia_canzone(indice):
    global player_process, in_pausa, indice_attuale

    indice_attuale = indice
    file = lista.get(indice)
    percorso = os.path.join(CARTELLA_MUSICA, file)

    mostra_cover(file)

    if player_process and player_process.poll() is None:
        player_process.terminate()
        try:
            player_process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            player_process.kill()

    if os.path.exists(MPV_SOCKET):
        os.remove(MPV_SOCKET)

    in_pausa = False

    player_process = subprocess.Popen([
        "mpv",
        "--no-video",
        "--really-quiet",
        f"--input-ipc-server={MPV_SOCKET}",
        percorso
    ])

    update_play_button()

    nome_canzone = os.path.splitext(file)[0]
    current_song_label.config(text=f"In riproduzione: {nome_canzone}")


def toggle_play():
    global in_pausa, player_process

    if player_process and player_process.poll() is None:
        if in_pausa:
            mpv_command("set_property", "pause", False)
            in_pausa = False
            # Aggiorna label togliendo "(Pausa)"
            current_text = current_song_label.cget("text")
            if current_text.startswith("In pausa:"):
                current_song_label.config(text=current_text.replace("In pausa: ", "In riproduzione: "))
        else:
            mpv_command("set_property", "pause", True)
            in_pausa = True
            # Aggiorna label aggiungendo "(Pausa)"
            current_text = current_song_label.cget("text")
            if current_text.startswith("In riproduzione:"):
                current_song_label.config(text=current_text.replace("In riproduzione: ", "In pausa: "))
        update_play_button()
        return

    selezione = lista.curselection()
    if selezione:
        avvia_canzone(selezione[0])


def stop():
    global player_process, in_pausa
    if player_process and player_process.poll() is None:
        player_process.terminate()
        try:
            player_process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            player_process.kill()
    player_process = None
    in_pausa = False

    update_play_button()
    
    current_song_label.config(text="Nessuna canzone in riproduzione")


def next_song():
    global indice_attuale
    if indice_attuale is None:
        return
    nuovo = indice_attuale + 1
    if nuovo < lista.size():
        lista.selection_clear(0, tk.END)
        lista.select_set(nuovo)
        avvia_canzone(nuovo)


def prev_song():
    global indice_attuale
    if indice_attuale is None:
        return
    nuovo = indice_attuale - 1
    if nuovo >= 0:
        lista.selection_clear(0, tk.END)
        lista.select_set(nuovo)
        avvia_canzone(nuovo)


def auto_play():
    global player_process, in_pausa

    if player_process and player_process.poll() is not None and not in_pausa:
        player_process = None  # Pulizia anticipata
        update_play_button()
        
        if loop_attivo and indice_attuale is not None:
            lista.selection_clear(0, tk.END)
            lista.select_set(indice_attuale)
            avvia_canzone(indice_attuale)
        elif shuffle_attivo:
            idx = random.randint(0, lista.size() - 1)
            lista.selection_clear(0, tk.END)
            lista.select_set(idx)
            avvia_canzone(idx)
        else:
            next_song()

    root.after(1000, auto_play)


def auto_refresh():
    carica_canzoni()
    root.after(5000, auto_refresh)


# ── LOOP / SHUFFLE ──────────────────────────────────────────────────────────

def loop_song():
    global loop_attivo
    loop_attivo = not loop_attivo
    stato = "ON" if loop_attivo else "OFF"
    try:
        subprocess.Popen(["notify-send", "Loop", stato, "-t", "1500"])
    except Exception:
        pass


def shuffle_song():
    global shuffle_attivo
    shuffle_attivo = not shuffle_attivo
    stato = "ON" if shuffle_attivo else "OFF"
    try:
        subprocess.Popen(["notify-send", "Shuffle", stato, "-t", "1500"])
    except Exception:
        pass


# ── GUI ─────────────────────────────────────────────────────────────────────

root = tk.Tk(className="mp3-player")
root.title("YT → MP3 Converter + Player")
root.configure(bg=WIDGET_BG)

frame_sx = tk.Frame(root, bg=WIDGET_BG, padx=10, pady=10)
frame_sx.grid(row=0, column=0, sticky="ns")

frame_dx = tk.Frame(root, bg=WIDGET_BG, padx=10, pady=10)
frame_dx.grid(row=0, column=1, sticky="nsew")

root.columnconfigure(1, weight=1)
root.rowconfigure(0, weight=1)

# ── Converter (sinistra) ────────────────────────────────────────────────────
tk.Label(frame_sx, text="Smolla il link", bg=WIDGET_BG, fg=ACCENT,
         font=FONT_MONO).pack(pady=(10, 0))

entry_url = tk.Entry(frame_sx, width=25, bg="#1a1000", fg=WIDGET_FG,
                     insertbackground=WIDGET_FG, bd=WIDGET_BD,
                     highlightbackground=BORDER, highlightcolor=ACCENT,
                     highlightthickness=1, font=FONT_MONO)
entry_url.pack(pady=(0, 10))
# Binding corretto: solo il campo URL attiva il download con Enter
entry_url.bind("<Return>", lambda e: scarica_audio())

tk.Label(frame_sx, text="Qualità", bg=WIDGET_BG, fg=WIDGET_FG,
         font=FONT_MONO).pack()

var_qualita = tk.StringVar(root, value="Media")
menu = tk.OptionMenu(frame_sx, var_qualita, *QUALITA.keys())
menu.config(bg="#1a1000", fg=WIDGET_FG, highlightbackground=BORDER,
            highlightthickness=1, bd=WIDGET_BD, font=FONT_MONO,
            activebackground="#3d2800", activeforeground=ACCENT)
menu["menu"].config(bg="#1a1000", fg=WIDGET_FG, font=FONT_MONO,
                    activebackground="#3d2800", activeforeground=ACCENT)
menu.pack(pady=(0, 10))

tk.Button(frame_sx, text="Scarica canzone", command=scarica_audio,
          bg="#1a1000", fg=ACCENT, bd=WIDGET_BD,
          highlightbackground=BORDER, highlightthickness=1,
          font=FONT_MONO, activebackground="#3d2800",
          activeforeground=WIDGET_FG).pack(pady=10)

tk.Button(frame_sx, text="Scarica da CSV", command=scarica_da_csv,
          bg="#1a1000", fg=ACCENT, bd=WIDGET_BD,
          highlightbackground=BORDER, highlightthickness=1,
          font=FONT_MONO, activebackground="#3d2800",
          activeforeground=WIDGET_FG).pack(pady=5)

tk.Button(frame_sx, text="Scarica Playlist YT", command=scarica_playlist_yt,
          bg="#1a1000", fg=ACCENT, bd=WIDGET_BD,
          highlightbackground=BORDER, highlightthickness=1,
          font=FONT_MONO, activebackground="#3d2800",
          activeforeground=WIDGET_FG).pack(pady=5)

label_cover = tk.Label(frame_sx, bg=WIDGET_BG,
                       highlightbackground=BORDER, highlightthickness=1)
label_cover.pack(pady=(10, 0))

# ── Player (destra) ─────────────────────────────────────────────────────────
tk.Label(frame_dx, text="Player", bg=WIDGET_BG, fg=ACCENT,
         font=FONT_MONO).pack(pady=(0, 5))

search_var = tk.StringVar()
entry_search = tk.Entry(frame_dx, textvariable=search_var,
                        bg="#1a1000", fg=WIDGET_FG, font=FONT_MONO,
                        bd=WIDGET_BD, highlightbackground=BORDER,
                        highlightthickness=1, insertbackground=WIDGET_FG,
                        width=50)
entry_search.pack(pady=(0, 5))
search_var.trace_add("write", lambda *a: carica_canzoni())

lista = tk.Listbox(frame_dx, bg="#0f0a00", fg=WIDGET_FG,
                   font=FONT_MONO, width=30, height=18,
                   selectbackground="#3d2800", selectforeground=ACCENT,
                   highlightbackground=BORDER, highlightthickness=1)
lista.pack(fill=tk.BOTH, expand=False, pady=(5, 5))
lista.bind("<Double-Button-1>", lambda e: avvia_canzone(lista.curselection()[0])
           if lista.curselection() else None)

frame_bottoni = tk.Frame(frame_dx, bg=WIDGET_BG, bd=10)
frame_bottoni.pack()

for testo, comando in [
    ("↺", carica_canzoni),
    ("⏮", prev_song),
    ("▶", toggle_play),
    ("⏭", next_song),
    ("⏹", stop),
    ("↳↰", loop_song),
    ("⇄", shuffle_song),
]:
    btn = tk.Button(
        frame_bottoni,
        text=testo,
        command=comando,
        bg="#1a1000", fg=WIDGET_FG,
        bd=WIDGET_BD,
        highlightbackground=BORDER,
        highlightthickness=1,
        font=FONT_MONO,
        activebackground="#3d2800",
        activeforeground=ACCENT,
    )
    btn.pack(side=tk.LEFT, padx=2, pady=5)
    if testo == "▶":
        play_button = btn

current_song_label = tk.Label(
    frame_dx,
    text="Nessuna canzone in riproduzione",
    bg=WIDGET_BG,
    fg=ACCENT,
    font=FONT_MONO,
    anchor="w"
)
current_song_label.pack(fill=tk.X, pady=(5, 0))

carica_canzoni()
auto_refresh()
auto_play()

root.mainloop()
