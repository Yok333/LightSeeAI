# LightSeeAI

**SHOOT · SIGN · SHARE**

Publish photos to Instagram from Windows, with a white border and your signature.

<p align="center"><img src="logo.png" alt="LightSeeAI — SHOOT · SIGN · SHARE" width="320"></p>

<p align="center"><img src="screenshot.png" alt="The LightSeeAI window, with three photos, the white border and the signature" width="820"></p>

<p align="center"><i>The LightSeeAI window: your photos, the preview with the white border
and the signature, the text of the post, and the publish options.</i></p>

Current version: **2.9**. See [CHANGELOG.md](CHANGELOG.md). The app shows its
version at the top of the window, and tells you when a newer one is on GitHub.

## Download and install

Short page: <https://yok333.github.io/LightSeeAI/>.

1. Open the [latest release](../../releases/latest).
2. Download **`LightSeeAI-Setup.exe`**.
3. Run it and press **Install**. The app goes in your own folder, with no
   administrator: `C:\Users\YourName\AppData\Local\Programs\LightSeeAI`.
4. Open **LightSeeAI** from the Start menu or from the Desktop.

**`LightSeeAI.exe`**, in the same release, runs the app without installing it.
**`LightSeeAI-Lightroom.zip`**, in the same release, is the Lightroom Classic
plugin with its steps in `INSTALL_LIGHTROOM.txt`.

### Coming from SnaplyAI

If you used SnaplyAI, LightSeeAI moves your saved settings, Instagram session,
photo list, texts and backups to the new folder automatically when you open it
for the first time. It looks for SnaplyAI in the old "Programs" folder, in the
user folder (for example `C:\Users\YourName\SnaplyAI`), in AppData, in Program
Files and in the registry. It checks every copied file before it removes the
old ones. If the copy fails, LightSeeAI keeps working with the old data and
shows a clear message. Old SnaplyAI backups in `copias` appear in "Restore".
If LightSeeAI already has data, press **Restore** and then **Import from
SnaplyAI…**: it copies the history, hashtags, texts, backups and missing files,
keeps your current session and settings, and leaves the SnaplyAI folder as it
is.

### Windows says "Windows protected your PC"

The program has no digital signature, so Windows SmartScreen shows a warning the
first time. Press **More info**, then **Run anyway**. SmartScreen shows this for
new programs that few people have downloaded yet.

### What you need

- Windows 10 or Windows 11.
- Your own Instagram account. LightSeeAI logs in as you, like other desktop tools,
  so Instagram can ask you to confirm the login the first time.

## What it does

- First-time setup guide: when LightSeeAI opens for the first time, a guide
  with four steps (account, photo folder, signature, auto post and notices)
  opens. Press "Check everything" to see what is ready, what is missing and
  what is optional. Open the guide again later with "Setup guide" at the
  top of the window.
- One step at a time: the left side shows one block at a time (Account,
  Photos with the post text below the list, Border, Publish), with tabs,
  "Back" and "Next". When "AI text for each photo" is on, click a photo and
  the box below the list shows the AI text for that photo. The list shows
  "N of M ready · X of M texts" and marks each photo with "✓ text", "✗ text"
  if the AI could not write it, or "✓ posted". A "START HERE" box with a big
  "Add photos" button shows when there are no photos, and each block has a
  "?" with a short help phrase.
- A status line under the top bar shows the photos, the text, the account and
  the next step, for example "Next: write the post text." or "Ready to
  publish.". "Publish" is enabled only when the account, a photo and the text
  are ready, and the photo list marks the photos with their own text or
  already posted.
- Pick one or many photos from your computer, also the HEIC and HEIF photos
  of an iPhone: LightSeeAI turns them into JPG when you add them.
- Make each photo square with a white border, as the Instagram feed shows it.
- Write your name in a corner of every photo, as a signature.
- Write the text of the post, with hashtags. LightSeeAI counts the 2200 characters.
- Write the caption with AI: LightSeeAI reads the photo and gives you captions
  and hashtags, with a small offline model, with the measured demo engine or
  with any OpenAI-compatible API. Press the caption and it goes to the text box.
- Publish to your profile or to your stories, one photo after another, with a
  pause between them.
- Auto post: tick the days of the week and write one or more times (for
  example `9, 14:30, 20`), choose Feed or Story, and LightSeeAI posts one
  photo from the watched folder at each time, by itself. If the computer
  was off or asleep at a time, it posts when the app opens or the computer
  wakes, as long as it is still the same day; if several times passed, it
  posts only the last one. If the post fails, it tries again later that
  day. The queue of next sends is visible under the days, with a button to
  skip one send without posting it. The installed app adds a Windows task
  that opens LightSeeAI in the tray at the auto post times, even when the
  app was closed.
- One photo, one carousel or one story each day: choose "day(s)" next to
  Pause and the hour. LightSeeAI posts one thing a day from the list.
- Free extras: several accounts (each one with its own session, posted photos,
  texts, voice, calendar and auto post), a month calendar to pin photos to a
  day so auto post uses them first, a first comment (with optional hashtags),
  six frame styles (Classic, Polaroid, Film, Magazine, Postcard, Gallery),
  more signature fonts, captions that learn your voice from your past posts,
  a post report with "Retry failed", collage and feed grid preview, short
  videos posted as Reels (videos use the Edit panel's rotation, crop,
  light, colour, filters and presets, and the preview shows the frame at
  the cut start; "Video cut (seconds)" cuts the start and the end;
  "Video editor…" opens a window with a frame strip and handles, a player
  with sound, music and volume sliders, shortcuts and "Export" (1080 × 1920
  MP4); "Download ffmpeg" in the window gets the free video tool when it is
  missing), five free original music tracks for videos ("Music" in
  Publish, all at the same volume, mixed with the video sound (50 % by
  default, change it in the Video editor) and with a fade out) and "Reel: all
  photos in one video", which joins the photos in one vertical Reel with
  that music. The calendar shows pins and the state of each day; drag a
  pin to move it, or hold Ctrl to copy it.
- Add folder: put every photo of a folder in the list with one click.
- Photo list with thumbnails: each photo shows a small picture next to its
  name. Drag photos from Windows and drop them on the list or on the
  preview to add them, or drop a whole folder.
- The account folds to one line, "Connected as @user", with a "Change
  account" button, when the session is ready. When the app opens, it uses
  the saved session. If Instagram rejects it, press "Connect" once: the app
  does not try the password by itself.
- The "Publish" button stays at the bottom of the right column, always in
  view, without scrolling.
- Export the finished photos: press "Export JPG…" at the bottom of
  the right column, next to "Publish". First choose the JPG quality
  (50 to 100, 92 at first) and, if you marked photos in the list, tick
  "Only the marked photos" to save just those. Then choose a folder.
  LightSeeAI saves each photo as a JPG with the border, the signature
  and the edit, the same as the post. If a photo with the same name is
  already in the folder, it adds `_1`, `_2` and so on. The app
  remembers the quality for the next time.
- Update from the app: when a newer version is on GitHub, a button "Update to
  X" next to the version downloads and installs it, and opens the new
  version. Before it runs the installer, LightSeeAI checks its SHA256 against
  the hash published in the release.
- If a post fails (no internet or session expired), LightSeeAI shows a Windows
  notification and a red bar in the window, with "Retry failed" and
  "Dismiss".
- The tray, next to the clock: when you close the window, LightSeeAI asks if
  it closes completely or keeps running in the background, with the auto
  post and the folder watch on.
- Creative filters in the preview: a "Filter" list gives the photo a new
  look (B&W, Sepia, Warm, Cool, Vivid, Fade, Drama or Noir). The post
  goes out with the filter, and the border and the signature stay the
  same.
- Ready look presets in **Adjust & effects**: 24 looks in six groups
  (Colour, Film, B&W, Landscape, Portrait, Style), with a **★ Favourite**
  box, a group list and an **Intensity** bar from 0 to 200 %. A preset
  adds its look on top of your bars and does not change them.
- More light and colour: **Exposure** and **Whites** bars, a colour mixer
  of 8 colours (hue, saturation and light for each colour), colour
  grading for shadows, midtones and lights, a black and white mix with
  red and blue channels, **Point Colour** to change one colour of the
  photo, and a white balance eyedropper (**Pick grey on the photo**).
- **Copy adjustments** and **Paste adjustments**: copy the edit of one
  photo and paste it on another photo.
- Edit the photo in the preview: zoom and drag to frame it, light and
  colour bars, effects, straighten, border colour and frame,
  background, your own image as signature and a local retouch (bokeh,
  smooth skin). Undo
  and Redo for the edit, the border, the frame, the signature, the
  styles and "Apply to all".
- Save the list and the text, so you can continue later.
- Automatic backups of the `datos` folder in the folder `copias`:
  one before each update and one every week. It runs in the background,
  skips the local model, the logs and the password file, checks the .zip,
  and the last 3 stay. In "Restore a backup" you can choose a second
  folder: each automatic backup is copied there too, and that folder keeps
  the last 3 copies. "Restore" lists them with date and size, saves a
  copy of the current data first, and is safe to undo.
- Error log: if something fails, the app saves the details (date, version,
  Python version and trace) in `datos/error.log` and shows a short message.
- Sharp on scaled screens: LightSeeAI follows the Windows display scale
  (125 %, 150 %), so the text and the controls stay sharp and the main
  window and "Big preview" fit the screen.
- "Start with Windows (minimized to tray)", so the auto post and the
  weekly backup work even when the window is closed.
- Lightroom Classic plugin, to send the selected photo to LightSeeAI. It comes
  in the release as `LightSeeAI-Lightroom.zip`.

Your user and your password go only to Instagram. LightSeeAI saves the session and,
if you tick the box, the password in your computer, in the `datos` folder, with
the Windows encryption. Nothing goes to another server.

## AI captions

Press **AI caption options**, at the top right of the post text, and choose the
photo in the list. The window writes captions and hashtags for that photo:

- **Local AI** runs a small vision model on your PC. No key, and no photo
  leaves the computer. The model is 332 MB and you download it once.
- **Demo** reads the light, the colour and the data of the photo.
- **API** uses any OpenAI-compatible address with your key.

**Many photos at once.** Tick **AI text for each photo**, in the post text
block, and press **Write all with AI**. LightSeeAI writes a text for each photo
in the list, with the progress in the activity line, and **Stop AI text**
stops it. To write only the text of the photo you choose, press **Write with
AI**. A photo without text stays in the list marked with "✗ text". Use **One
photo per post** to publish each photo with its own text. **Text for each
photo** shows the texts and lets you change them.

Turn a photo with **Left**, **Right**, **Flip** or **Reset**, under the
preview. The app posts the photo turned, and the border and the signature
follow it.

Under the rotate buttons, **Filter** gives the photo a creative look:
**B&W**, **Sepia**, **Warm**, **Cool**, **Vivid**, **Fade**, **Drama** or
**Noir**. The post goes out with the filter, and the white border and the
signature stay as always. **Reset** puts the photo and the filter back,
and each photo keeps its own filter in the draft.

Press and hold **Before / After**, next to Filter, to see the original
photo, with no filter, bars, effects, preset, colour mixer, colour
grading, black and white mix, Point Colour, straighten or retouch,
while you hold the button. When you let go, the edited photo comes back. It
only changes the preview: the post goes out with the edit.

**Frame it.** Move the **Zoom** bar from 1× to 3× and drag the photo in
the preview to choose the part you want. Double-click the photo, or press
**Fit**, to center it again and take the zoom out.

**The photo stays in view.** The photo of the preview stays fixed at the
top of the right column. The controls, below it in the **EDIT PHOTO**
block, scroll with their own bar or with the mouse wheel over them: you
can move the bars of **Adjust & effects** and see the photo at the same
time. If the window is low, the
photo gets smaller to leave room for the controls.

**Adjust & effects.** Press **Adjust & effects ▸**, under **Save style**,
to open the panel. **Big preview**, next to it, opens the same panel in
a separate window: the photo shows big on the left (up to 900 px wide)
and the bars on the right. Move the bars there and the photo changes at
once; the small preview of the main window stays the same. The window
follows the photo you choose in the list, and **Before / After**, Undo,
Redo, colours, **Apply to all** and the styles work the same. At the
top of the panel there are **Undo**, **Redo**, **Before / After**,
**Reset** and **Apply to all** buttons, so you do not need to go back
to the main window while you edit. Double-click the photo, or press
**100%** under it, to see the real pixels at 100 %; drag the photo to
move around it. Press **Fit**, or double-click the photo again, to see
the whole photo again. Move the mouse wheel over the panel on the right
to see the last effects and the local retouch. Close it with the X: the
photo keeps its changes. The panel has:

- **Presets**: at the top of the panel, 24 ready looks in six groups
  (Colour, Film, B&W, Landscape, Portrait, Style), such as **Warm Glow**,
  **Teal & Orange**, **Faded Matte**, **Soft Skin**, **Bright & Airy**
  and **High Contrast B&W**. **Preset** chooses the look (**None**
  leaves the photo as it was); **Group** shows all the looks, your
  favourites or one group; **★ Favourite** keeps the look in
  **Favourites**; **Intensity** goes from 0 to 200 % (100 % at first,
  double-click to go back). A preset does not change your bars: it adds
  its light, colour and effects on top of them, and some B&W looks also
  set the filter (**B&W** or **Noir**) and the black and white mix. Each
  photo keeps its own preset; **Reset** turns it off and **Before /
  After** (or holding **B**) shows the photo without it.
- **Histogram**: a graph under **Intensity** shows the light and the
  colours of the edited photo, without the border or the signature. The
  line under it warns when lights or shadows are clipped (for example,
  "Lights clipped: 2.0%" or "Shadows clipped: 1.0%"), so you can bring
  them back with the bars. It follows the photo while you edit.
- **Straighten**: from -15° to +15°.
- **Perspective**: from -100 to 100. Corrects tilted lines: a
  positive value makes the top wider; a negative value makes the
  bottom wider.
- **Aspect ratio**: Original, 1:1, 4:5, 5:4, 16:9 or 9:16. With a
  border, the frame takes that shape and the background fills the
  empty space; without a border, the photo is cropped to that shape.
  Each photo keeps its own ratio.
- **Auto light**: one press looks at the histogram and moves
  **Brightness** and **Contrast** to stretch the lights and the
  shadows and centre the light.
- **Exposure, Brightness, Contrast, Highlights, Whites, Shadows, Blacks,
  Saturation, Vibrance, Temperature, Tint, Hue, Texture, Sharpness,
  Focus mask, Clarity, Dehaze, Colour noise, Noise reduction**: from
  -100 to 100. 0 leaves the photo as it was. **Exposure** works in steps
  of light: +50 doubles the light and -50 takes half of it;
  **Highlights** lowers or raises the very light zones; **Whites**
  moves the very lightest zones clearly and leaves the dark zones almost
  equal; **Blacks** lifts the blacks (matte look) or deepens them;
  Highlights, Whites, Shadows and Blacks work on a smooth base of the
  photo, so they do not make halos at the edges;
  **Vibrance** raises the muted colours and takes care of the skin (it
  works in OkLCh, a colour space where colour changes look even in the
  whole photo); **Tint** moves the colour between green and magenta; **Hue** turns all
  the colours round the colour wheel; **Texture** gives force to the
  fine detail; **Focus mask** sharpens only the edges and the detail
  and leaves the flat zones out; **Clarity** gives force to textures
  (local contrast); **Dehaze** takes away the grey veil of foggy or
  low-light photos (a negative value adds haze); **Colour noise** (0 to
  100) softens the colour specks and keeps the light; **Noise reduction**
  (0 to 100) softens the grain of noisy photos and keeps the edges; in
  both, the change grows with the bar and looks the same in the preview
  and in the post. Focus mask, Colour noise and Noise reduction go from
  0 to 100 and ignore negative values.
- **Vignette, Grain, Glow, Light leak, Split tone, Tilt-shift,
  Chromatic, Soft focus, Duotone, Dust & scratches, Color pop, Prism,
  VHS**: from 0 to 100. **Light leak**
  puts a light in the top right corner; **Split tone** tints the
  shadows and the lights with the colours of the **Shadows** and
  **Lights** buttons under its bar (blue and orange at first);
  **Tilt-shift** blurs the top and the bottom and keeps the centre
  sharp; **Chromatic** separates the red and blue channels at the
  edges; **Soft focus** mixes a blurred bright copy (Orton effect);
  **Duotone** turns the photo into the two colours of the **Dark** and
  **Light** buttons under its bar (blue and cream at first);
  **Dust & scratches**
  adds soft dust specks, short fibres and fine scratched lines of an old
  photo; the amount grows with the bar and looks the same in the preview
  and in the post; **Color pop** keeps only the
  colour of the **Keep** button (red at first) and turns the rest to
  black and white; **Prism** covers the whole photo with diagonal
  bands of rainbow light; **VHS** adds sweep lines, colour fringes
  and noise, like an old video.
- **Effect colours**: Light leak, Split tone, Duotone and Color pop show
  their colour buttons under their own bar — **Shadows** and **Lights**
  for Split tone, **Dark** and **Light** for Duotone, **Keep** for Color
  pop, **Colour** for Light leak. Press a button and choose your own
  colour with the Windows colour window. Each photo keeps its colours,
  and they go with **Apply to all** and the styles.
- **White balance**: press **Pick grey on the photo** and click a grey
  or neutral area of the photo in the preview or in **Big preview**.
  LightSeeAI moves **Temperature** and **Tint** to make that area
  neutral. Press the button again to turn the eyedropper off.
- **Colour mixer**: choose one of the 8 colours (**Red, Orange, Yellow,
  Green, Aqua, Blue, Purple, Magenta**) and move **Hue**,
  **Saturation** and **Luminance** (-100 to 100) to change only that
  colour.
- **Colour grading**: **Shadows**, **Midtones** and **Highlights**.
  Press the colour square of a zone to choose its colour and move its
  bar (0 to 100) to set how strong the tint is. Each photo keeps its
  colours.
- **Black & White mix**: **Red channel** and **Blue channel** (-100 to
  100) make reds and blues come out lighter or darker in black and
  white. It only works with the **B&W** or **Noir** filter.
- **Point Colour**: press **Pick on the photo** and click the colour
  you want to change in the photo, or press the **Colour** button and
  choose it in the Windows colour window. Then move **Hue**,
  **Saturation** and **Luminance** (-100 to 100) and **Range** (0 to
  100, 40 at first: how many close colours change too). Point Colour
  works in OkLCh, a colour space where the change of colour and light
  looks even: Hue turns the colour, Saturation raises or lowers how
  strong it is and Luminance changes its light.
- **Local retouch**: **Bokeh** (from 0 to 100) blurs the background
  around the centre and keeps the centre sharp, like a portrait lens.
  **Smooth skin** softens skin tones and keeps the edges. Both work on
  your PC, without internet: they use photo filters, not a neural
  network. Bokeh works best when the subject is in the centre of the
  photo.

Double-click any bar in the panel to send it back to 0. Double-click
**Intensity**, in PRESETS, to go back to 100 %.

**Copy the adjustments of a photo.** **Copy adjustments** and **Paste
adjustments** are in the main window, under the style buttons, and at
the top of **Big preview**, next to **Apply to all**. Choose a photo
and press **Copy adjustments**, choose another photo and press **Paste
adjustments**: the photo gets the filter, the zoom, the aspect ratio,
the bars, the effects, the preset and its intensity, the colour mixer,
the colour grading, the black and white mix and Point Colour. The turn,
mirror, straighten, perspective, bokeh and smooth skin of each photo
stay as they are. **Undo** brings the photo back.

**Reset** puts the photo back as it was: turn, mirror, straighten,
perspective, filter, zoom, bars, effects, preset, colour mixer, colour
grading, black and white mix, Point Colour, aspect ratio and retouch.

**Undo, Redo, Apply to all and styles.** **Undo** and **Redo**, under the
Zoom bar, go back and forward in the whole look: the edit of each photo,
the border and the frame, the signature, the styles and **Apply to all**.
**Apply to all** copies the look of the photo you see (filter, zoom, bars,
effects and aspect ratio) to every photo in the list in one step; each
photo keeps its own turn, mirror, straighten, perspective and retouch.
One **Undo** after **Apply to all** or after a style brings every photo,
the frame and the signature back.
**Save style** saves the look with a name in `datos/estilos.json`: the
edit (filter, zoom, bars, effects, colours, preset, colour mixer, colour
grading, black and white mix, Point Colour and aspect ratio), the frame
(the white border, its thickness and the Polaroid style), the border
colour, the background and the signature (text or image, position,
size, font and opacity). The **Style** list gives it to another photo:
it changes the edit of the photo and the border and signature
controls, so the frame and the signature are shared by all the photos
in the list. Choose a style in the list and press **Rename** to change
its name, or **Delete** to remove it. Tick **Default for new photos**
to give the style you chose in the list to every photo you add later,
also from the watched folder. Uncheck it to add new photos with no
style. Styles saved by older versions only change the edit; the frame
and the signature stay as they are.

**Keyboard shortcuts.** In the main window and in **Big preview**:
**Ctrl+Z** is Undo, **Ctrl+Y** is Redo, the **Left** and **Right**
arrows show the previous and the next photo of the list, and holding
**B** shows the original photo, like **Before / After**; let go of B to
return. When the cursor is in a text box (the post text, the signature),
the keys type or undo the text as usual, and the arrows on a slider move
the slider.

**Border and signature.** In the BORDER AND SIGNATURE block: **Border
100%, **Polaroid style** (more space below the photo), **Background**
(Border colour, Blurred photo or Photo colour). To use your own image
as signature, tick **Use my own image as signature**, under the
signature text, and press **Upload image…** (PNG, JPG, WebP or BMP).
The image goes in the corner you chose instead of the text, with the
same Position, Size and Opacity.

The captions and the key stay in the `datos` folder, in `datos/ia`. The old
app, CaptionAI, wrote these captions: LightSeeAI has it inside.

## Account safety

Instagram sees LightSeeAI as an Android phone (a Pixel 8 Pro). If Instagram
sends you an email about a new session on that phone, or asks for a code, it is
the app, not another person. LightSeeAI saves the phone profile in
`datos/dispositivo.json` and uses it again when you connect, so Instagram does
not see a new phone each time the session expires. LightSeeAI uses the saved
session when the app opens and never signs in again with your password by
itself: if Instagram rejects the saved session, press **Connect** once. If
the session expires while the app is in the tray, Windows shows a
notification and, when you open the window, LightSeeAI goes to the account
block and guides you to press **Connect** again. After a verification error
(or a message from Instagram that asks you to wait), LightSeeAI blocks
**Connect** for 2 minutes with a countdown, so you cannot try many times in a
row.

## Build it yourself

The app is Python and tkinter. It needs Python 3 and:

```
pip install -r requirements.txt
python publicar_instagram.py
```

`requirements.txt` fixes the exact version of each library. To make the
`.exe` too, install `pip install -r requirements-build.txt`, which adds the
fixed version of PyInstaller. The release programs are built with Python
3.12; the steps are in [.github/workflows/build.yml](.github/workflows/build.yml).

Run the fixed tests with `python pruebas.py`. They run on Python 3.12 and
3.14, without internet and without touching real data. To run the tests, build
`LightSeeAI.exe` and the installer, update `SUMAS.txt` and copy the programs to
the installed app in one step, run `python compilar.py`. It does not restart
explorer.

Before publishing an installer, run the release smoke test in a clean
Windows account or a virtual machine: `humo_release.ps1` (see
[PRUEBA_RELEASE.md](PRUEBA_RELEASE.md)). On a tag, GitHub Actions runs the
same test with the installer it just built, before it publishes the release.

## License

MIT. See [LICENSE](LICENSE). You can use it, change it and sell it, if you keep
the copyright notice.

The full instructions are in [README.txt](README.txt). The Lightroom plugin
and its steps are in `LightSeeAI-Lightroom.zip` in each release.
