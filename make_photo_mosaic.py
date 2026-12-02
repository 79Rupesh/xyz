"""Build Rupesh's full-colour photo from thousands of tiny image tiles.

Windows:
    py -m pip install -r requirements.txt
    py make_photo_mosaic.py

The MP4 is exactly 10 seconds (30 FPS x 300 frames). The final frame is
pixel-for-pixel identical to the input photo after loading it with OpenCV.
"""

from __future__ import annotations

from pathlib import Path
import ctypes
import math
import os
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np


FOLDER = Path(__file__).resolve().parent
PHOTO_FILE = FOLDER / "my_photo.jpg"
FINAL_PHOTO_FILE = FOLDER / "rupesh_final_colour_photo.png"
VIDEO_FILE = FOLDER / "rupesh_colour_mosaic.mp4"

FPS = 30
DURATION_SECONDS = 10
TOTAL_FRAMES = FPS * DURATION_SECONDS
TILE_SIZE = 14  # Small square pieces; lower = more pieces and finer detail.
RANDOM_SEED = 27
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")


def choose_photo() -> Path | None:
    """Use the supplied photo, or open a file picker if it is missing."""
    if PHOTO_FILE.is_file():
        return PHOTO_FILE

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        chosen = filedialog.askopenfilename(
            title="Choose the photo to build from tiny colour pieces",
            filetypes=[("Photos", "*.jpg *.jpeg *.png *.bmp *.webp")],
        )
        root.destroy()
        return Path(chosen) if chosen else None
    except Exception as exc:
        print("Could not open the photo picker:", exc)
        return None


def load_photo(path: Path) -> np.ndarray:
    """Read the original full-colour photo without applying a sketch filter."""
    photo = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if photo is None:
        raise ValueError(f"Could not read photo: {path}")
    return photo


def make_mosaic_video(photo: np.ndarray, output_path: Path) -> int:
    """Reveal the real photo tile-by-tile in a random order over exactly 10s."""
    height, width = photo.shape[:2]
    rows = math.ceil(height / TILE_SIZE)
    columns = math.ceil(width / TILE_SIZE)

    # Every tile points to its exact original location in the photograph.
    tile_locations: list[tuple[int, int, int, int]] = []
    for row in range(rows):
        y0 = row * TILE_SIZE
        y1 = min(y0 + TILE_SIZE, height)
        for column in range(columns):
            x0 = column * TILE_SIZE
            x1 = min(x0 + TILE_SIZE, width)
            tile_locations.append((x0, y0, x1, y1))

    total_tiles = len(tile_locations)
    reveal_order = np.random.default_rng(RANDOM_SEED).permutation(total_tiles)

    # Dark neutral background makes each little full-colour piece easy to see.
    # MP4 codecs commonly require even frame dimensions.
    frame_width = width + (width % 2)
    frame_height = height + (height % 2)
    canvas = np.full((frame_height, frame_width, 3), (27, 29, 33), dtype=np.uint8)

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        FPS,
        (frame_width, frame_height),
    )
    if not writer.isOpened():
        raise RuntimeError("Could not create MP4. Reinstall opencv-python and try again.")

    previous_count = 0
    try:
        for frame_number in range(TOTAL_FRAMES):
            # Reveal a little more of the photo on every frame.
            revealed_count = round((frame_number + 1) * total_tiles / TOTAL_FRAMES)
            revealed_count = max(previous_count, min(revealed_count, total_tiles))

            # Place each newly revealed colour tile in its correct photo position.
            for tile_number in reveal_order[previous_count:revealed_count]:
                x0, y0, x1, y1 = tile_locations[int(tile_number)]
                canvas[y0:y1, x0:x1] = photo[y0:y1, x0:x1]

            # Guarantee that the final video frame is the complete original photo.
            if frame_number == TOTAL_FRAMES - 1:
                canvas[:height, :width] = photo

            writer.write(canvas)
            previous_count = revealed_count

            if (frame_number + 1) % 30 == 0 or frame_number == TOTAL_FRAMES - 1:
                print(
                    f"Building colour photo: {(frame_number + 1) * 100 // TOTAL_FRAMES:3d}%",
                    end="\r",
                    flush=True,
                )
    finally:
        writer.release()

    print(f"\nCreated {total_tiles:,} tiny colour pieces.")
    return total_tiles


def find_song_file() -> Path | None:
    """Find a song file in the project folder (preferring song.*)."""
    for ext in AUDIO_EXTENSIONS:
        candidate = FOLDER / f"song{ext}"
        if candidate.is_file():
            return candidate
    for item in sorted(FOLDER.iterdir()):
        if item.is_file() and item.suffix.lower() in AUDIO_EXTENSIONS:
            return item
    return None


def merge_audio_into_video(video_path: Path, audio_path: Path) -> bool:
    """Attach the song audio track to the MP4 file using ffmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return False

    temp_output = video_path.with_name(f"{video_path.stem}_with_audio{video_path.suffix}")
    command = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-t",
        str(DURATION_SECONDS),
        str(temp_output),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode == 0 and temp_output.is_file():
        temp_output.replace(video_path)
        return True
    if temp_output.exists():
        temp_output.unlink()
    return False


class _WindowsAudioPlayer:
    """Play a background song on Windows using the built-in MCI API."""

    def __init__(self, audio_path: Path | None) -> None:
        self.audio_path = audio_path
        self.alias = "mosaic_song"
        self.opened = False

    def start(self) -> None:
        if os.name != "nt" or self.audio_path is None:
            return
        winmm = ctypes.windll.winmm
        open_cmd = f'open "{self.audio_path}" alias {self.alias}'
        if winmm.mciSendStringW(open_cmd, None, 0, None) == 0:
            self.opened = True
            winmm.mciSendStringW(f"play {self.alias}", None, 0, None)

    def stop(self) -> None:
        if os.name != "nt" or not self.opened:
            return
        winmm = ctypes.windll.winmm
        winmm.mciSendStringW(f"stop {self.alias}", None, 0, None)
        winmm.mciSendStringW(f"close {self.alias}", None, 0, None)
        self.opened = False


def _preview_window_size(width: int, height: int, max_width: int = 960, max_height: int = 720) -> tuple[int, int]:
    """Scale the preview window to fit on screen while keeping aspect ratio."""
    if width <= 0 or height <= 0:
        return 800, 600
    scale = min(max_width / width, max_height / height, 1.0)
    return max(1, round(width * scale)), max(1, round(height * scale))


def play_video(
    path: Path,
    final_photo: np.ndarray | None = None,
    song_path: Path | None = None,
) -> None:
    """Play the finished animation and keep the completed photo on screen."""
    # Avoid opening an OpenCV GUI on headless Linux systems (such as servers).
    if os.name != "nt":
        print("No desktop display detected. Open the saved MP4 to watch the animation:")
        print(path)
        return

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        print("Preview could not open automatically. Open this file manually:")
        print(path)
        return

    frame_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if (frame_width <= 0 or frame_height <= 0) and final_photo is not None:
        frame_height, frame_width = final_photo.shape[:2]
    win_width, win_height = _preview_window_size(frame_width, frame_height)

    audio_player = _WindowsAudioPlayer(song_path)
    window = "Rupesh - Full Colour Photo Mosaic (10 seconds)"
    try:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window, win_width, win_height)
        audio_player.start()
        last_frame: np.ndarray | None = None
        closed_early = False

        while True:
            started = time.perf_counter()
            ok, frame = capture.read()
            if not ok:
                break
            last_frame = frame
            cv2.imshow(window, frame)
            delay = max(1, int(1000 / FPS - (time.perf_counter() - started) * 1000))
            key = cv2.waitKey(delay) & 0xFF
            if key in (27, ord("q")) or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                closed_early = True
                break

        display_photo = final_photo if final_photo is not None else last_frame
        if not closed_early and display_photo is not None:
            print("Photo complete! It will stay on screen until you press Q, Esc, or close the window.")
            cv2.imshow(window, display_photo)
            while True:
                key = cv2.waitKey(100) & 0xFF
                if key in (27, ord("q")) or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                    break
    except cv2.error as exc:
        print("Automatic preview is unavailable:", exc)
        print("Open the saved MP4 manually:", path)
    finally:
        audio_player.stop()
        capture.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def main() -> int:
    print("RUPESH - FULL COLOUR PHOTO MOSAIC")
    print("Small real-colour tiles joining into your complete photo")
    print("=" * 52)

    selected_photo = choose_photo()
    if selected_photo is None:
        print("No photo selected. Keep my_photo.jpg beside this Python file.")
        return 1

    try:
        photo = load_photo(selected_photo)
        height, width = photo.shape[:2]
        print(f"Photo loaded: {width} x {height} pixels")
        print("Keeping the original colours; no pencil or black-and-white filter.")

        if not cv2.imwrite(str(FINAL_PHOTO_FILE), photo):
            raise RuntimeError("Could not save the final colour photo.")
        print("Final full-colour photo saved:", FINAL_PHOTO_FILE.name)

        tile_count = make_mosaic_video(photo, VIDEO_FILE)
        song_path = find_song_file()
        if song_path is not None:
            print("Song found:", song_path.name)
            if merge_audio_into_video(VIDEO_FILE, song_path):
                print(f"Animation with song saved: {VIDEO_FILE.name}")
            else:
                print(f"Animation saved: {VIDEO_FILE.name} (song will play during preview)")
        else:
            print(f"Animation saved: {VIDEO_FILE.name}")
            print("No song file found. Put song.mp3 (or .wav/.m4a) in this folder to add music.")
        print(f"Duration: {DURATION_SECONDS} seconds | FPS: {FPS} | Tiles: {tile_count:,}")
        print("Playing preview. Press Q or Esc to close it.")
        play_video(VIDEO_FILE, final_photo=photo, song_path=song_path)
        print("\nFinished. All output files are in:", FOLDER)
        return 0
    except Exception as exc:
        print("\nERROR:", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
