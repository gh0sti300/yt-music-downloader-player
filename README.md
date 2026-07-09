YT → MP3 Downloader + Player

A complete desktop application to download music from YouTube and manage your local audio library, all in one Tkinter interface.


Features


Download:
  
  - Single download: Download and convert a single YouTube video to MP3
  - YouTube Playlists: Download entire playlists, automatically skipping already downloaded tracks
  - Spotify Playlists: Import playlists from CSV (exported with Exportify) and download missing tracks
  - Selectable quality: Low (128 kbps), Medium (192 kbps), or High (320 kbps)
  - Cover art: Automatically downloads video thumbnails as cover art


Player:

  - Local playback: Play your MP3/WAV/FLAC/M4A/OGG library
  - Full controls: Play/Pause, Previous, Next, Stop
  - Playback modes: Loop (repeat current track) and Shuffle (random track)
  - Search bar: Instantly filter your library
  - Cover art display: Shows the cover of the currently playing track
  - Auto-refresh: Detects new files added to the music folder



Technologies

  - Python 3 with Tkinter GUI
  - yt-dlp for downloading and audio conversion
  - mpv as audio backend with IPC socket control
  - Pillow for image handling (cover art)



Requirements:

  # Install Python dependencies
  pip install pillow
  
  # Install external tools
  # On Arch Linux:
  sudo pacman -S yt-dlp mpv
  
  # On Ubuntu/Debian:
  sudo apt install yt-dlp mpv python3-tk
  
  # On macOS:
  brew install yt-dlp mpv



Configuration

  Edit the constants at the beginning of the file:

  CARTELLA_MUSICA = "/path/to/your/music"  # Your music library folder
  MPV_SOCKET = "/tmp/mpv_socket"           # IPC socket for mpv
  
  Note: For YouTube cookies (required for age-restricted content), save your cookies as www.youtube.com_cookies.txt in the specified path.



🎯 Usage

Download

- Paste a YouTube URL (single video or playlist)
- Choose audio quality
- Click "Scarica canzone" or "Scarica Playlist YT"
- To import from Spotify: export playlist to CSV using Exportify, then use "Scarica da CSV"

Player

- Search tracks using the search bar
- Double-click a track to play it
- Use buttons to control playback
- Enable Loop or Shuffle for advanced modes



🏗️ Architecture

text
├── CONFIG          # Constants (paths, colors, fonts)
├── IPC helpers     # Communication with mpv via socket
├── CONVERTER       # Download/conversion functions
│   ├── scarica_audio()          # Single video
│   ├── scarica_playlist_yt()    # YouTube playlist
│   └── scarica_da_csv()         # Spotify playlist
├── PLAYER          # Playback management
│   ├── carica_canzoni()         # Load library
│   ├── avvia_canzone()          # Start playback
│   └── toggle_play()            # Play/Pause
├── LOOP/SHUFFLE    # Playback modes
└── GUI             # Tkinter interface



📄 License

MIT License
