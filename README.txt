RUPESH - FULL COLOUR PHOTO MOSAIC
================================

WHAT THIS DOES
- Uses your supplied photo: my_photo.jpg
- Keeps the original full-colour appearance; it does not make a pencil sketch.
- Builds the photo from thousands of tiny 14 x 14 pixel colour tiles.
- Reveals the tiles in a random order so they gradually join into one complete photo.
- Creates an exactly 10-second MP4 video at 30 FPS.
- Saves the final full-colour photo as a PNG as well.

WINDOWS STEPS
1. Extract the ZIP file.
2. Open Command Prompt in the extracted folder.
3. Install the required libraries:
       py -m pip install -r requirements.txt
4. Run:
       py make_photo_mosaic.py
5. The preview opens automatically. Press Q or Esc to close it.

OUTPUT FILES
- rupesh_colour_mosaic.mp4       (10-second colour tile assembly animation)
- rupesh_final_colour_photo.png (complete full-colour photo)

To use another photo, replace my_photo.jpg with your own image and keep the same filename.
The final frame is the complete original photo. Video creation time depends on your computer.
