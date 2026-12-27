# Changelog

What changed in each version of LightSeeAI. The app shows its version at the top
of the window.

## 2.9 — 2026-12-26

- Ocho extras gratis, dentro de la app, sin pagos ni licencias:
- Multi-cuenta: el paso 1 tiene "Accounts" con la lista de cuentas. Cada
  cuenta guarda su sesión, sus fotos publicadas, sus textos, su borrador, su
  voz, su calendario, su auto post y su cola. Cambiar de cuenta cambia todo
  y pide la clave solo si esa cuenta no tiene sesión guardada.
- Calendario de envíos: botón "Calendar…" en el paso 5. Muestra el mes con
  los envíos del auto post y el estado de cada día (✓ Posted o ✗ Failed).
  Fija fotos a un día con "Pin selected photos" o arrastrando una o varias
  fotos marcadas desde la lista. Arrastra una foto fijada a otro día para
  moverla (o con Ctrl para copiarla) y suéltala sobre otra del mismo día
  para cambiar el orden. Botones "Clear day" y "Clear month". El auto post
  usa primero esas fotos ese día.
- Primer comentario y etiquetas: caja "First comment" y casilla "Hashtags in
  the comment". El comentario se añade después de publicar; si falla, el
  post ya quedó publicado y se avisa en "Activity".
- Seis marcos: Classic, Polaroid, Film, Magazine, Postcard y Gallery en la
  lista "Look". Veinte fuentes nuevas para la firma (Verdana, Cambria, Ink
  Free, Segoe Script, Courier New y más).
- Textos con tu voz: la app guarda tus textos publicados (sin etiquetas) y
  la IA imita su largo y sus emojis. Casilla "Write like my past posts",
  botón "My voice" para ver, quitar o borrar los ejemplos.
- Informe simple: botón "Post report…" con el total de posts publicados y
  fallidos, los últimos 7 días, la última publicación y una tabla con fecha,
  foto, destino, resultado y detalle. "Retry failed" reintenta los fallidos.
- Collage y rejilla del feed: "Collage…" une dos o más fotos en una imagen
  de 1080 px y la añade a la lista; "Feed grid" muestra cómo queda el perfil
  en tres columnas.
- Reels y video corto: la app abre videos .mp4, .mov, .m4v y .webm. Los
  videos usan el panel de edición: giro, espejo, recorte (zoom, centro y
  relación), luz, color, filtros, efectos y presets. La vista previa muestra
  el cuadro del inicio del corte con esa edición y cambia al mover "Video
  cut (seconds)", que corta el inicio y el fin en segundos y muestra cuánto
  dura el corte. Los publica como Reel (o historia con video) en 1080 × 1920
  con marco, firma y audio. Usa ffmpeg; si falta, el botón "Download ffmpeg"
  en la cabecera lo descarga (con progreso), comprueba su SHA256 y lo guarda
  en "datos/bin".
- Música libre: "Music" en Publish tiene cinco pistas originales hechas
  para LightSeeAI (Sunny Walk, Calm Sea, City Lights, Golden Hour y Tiny
  Steps). Las cinco suenan al mismo volumen (-14 LUFS, sin picos que
  recorten). En un video, la pista es el sonido del Reel: se mezcla con el
  sonido original (al 50 %, sin bajar la música) y baja al final. La misma música sirve para fotos con
  "Reel: all photos in one video" en Publish: une las fotos con su marco,
  firma y edición en un Reel vertical (3 s cada foto, hasta 30 fotos) con
  esa música. Las pistas están en "assets/musica" y se pueden usar gratis.
- Editor de video: botón "Video editor…" destacado junto a "Video cut
  (seconds)" en Publish. Ventana con reproductor (Play/Pause, con el sonido y la mezcla
  reales), tira de 12 fotogramas con tiradores cian para el inicio y el fin
  del corte, cabezal amarillo y regla de tiempos. Atajos: Espacio
  reproduce/pausa, ←/→ mueven 0,1 s, Mayús+←/→ mueven 1 s, I fija el inicio
  y O el fin. Deslizadores de volumen de la música y del sonido original
  (0–100 %, guardados en ajustes; el original se desactiva si el video no
  tiene sonido), botón "Play track" para oír la pista libre sola y botón
  "Export" que guarda un Reel MP4 de 1080 × 1920 con corte, marco, firma,
  edición, música y volúmenes. "Close" aplica los cambios a la app. El
  reproductor usa un borrador pequeño (234 × 416) hecho con ffmpeg y el
  sonido con ffplay; "Download ffmpeg" ahora instala los dos. Los cuadros
  del borrador se muestran a su tiempo, en orden, mientras se reproduce.
- Sesión guardada al abrir: si hay una sesión guardada, la app la usa al
  abrir ("Checking the saved session...") y no inicia sesión otra vez con la
  contraseña, aunque «Remember password» esté activo. Si Instagram rechaza la
  sesión guardada, la app no prueba la contraseña sola: muestra el usuario y
  la contraseña, y pide pulsar «Connect» una vez. Tampoco abre otra conexión
  mientras una conexión está en curso.
- Espera tras un error de verificación: si Instagram pide verificar la
  cuenta (o pide esperar), el botón «Connect» queda bloqueado 2 minutos con
  la cuenta atrás en la línea de estado, y una pulsación durante la espera
  no inicia sesión. Así no se hacen intentos seguidos que pongan en riesgo
  la cuenta.
- Auto post en segundo plano: la app instalada crea una tarea de Windows
  ("LightSeeAI AutoPost") con los días y horas del auto post de la cuenta
  activa. Windows abre la app en la bandeja a esa hora aunque estuviera
  cerrada, y la abre al encender si la PC estaba apagada. Apagar el auto
  post o desinstalar la app quita la tarea.

## 2.8 — 2026-12-26

- Interfaz por pasos: la columna izquierda muestra un paso a la vez (1 Account,
  2 Photos, 4 Border, 5 Publish) con botones "Back" y "Next", y la sección
  3 (POST TEXT) va debajo de la sección 2 para ver el texto de cada foto.
- Línea de estado con el siguiente paso, ayuda "?" en cada sección, contador
  "N of M ready" y marcas "✓ text", "✗ text" y "✓ posted" en la lista.
  "Publish" solo se activa con cuenta, fotos y texto válido.
- Inicio de sesión: los retos de Instagram piden el código en una ventana de
  la app, no en la consola (que no existe en el .exe y fallaba con "lost
  sys.stdin").
- Datos de SnaplyAI: la búsqueda ahora mira también la carpeta del usuario,
  AppData y Program Files. En "Restore" hay un botón "Import from SnaplyAI…"
  que copia lo que falta sin borrar nada y conserva la sesión nueva.
- Identidad de dispositivo estable: LightSeeAI guarda el perfil del teléfono
  (un Pixel 8 Pro) en "datos/dispositivo.json" y lo reutiliza al iniciar
  sesión otra vez, para que Instagram no pida un código por un dispositivo
  nuevo cuando caduca la sesión.
- Aviso en la cuenta: la app explica que Instagram la ve como un Pixel 8 Pro y
  que el mail de "nueva sesión" o el código son de la app.
- "Write with AI": escribe el texto con IA solo de la foto elegida. También al
  escribir todas, las fotos sin texto quedan marcadas con "✗ text", y la
  lista muestra "X of Y texts".
- Sesión caducada en la bandeja: la app manda una notificación de Windows y,
  al abrir la ventana, te lleva a la cuenta y te guía para pulsar "Connect"
  otra vez.
- Script local `compilar.py`: corre las pruebas, compila el .exe y el
  instalador, genera el ZIP de Lightroom y `SUMAS.txt`, y copia los programas
  a la app instalada sin reiniciar explorer.

## 2.7 — 2026-12-26

- La aplicación ahora se llama LightSeeAI. Tus ajustes y sesión se conservan automáticamente.
- Color palette: deep navy, cyan and silver, taken from the new logo. The
  app, the installer and the screenshot use the new colours.
- Rename: the app, its window, messages, notifications, tray icon, installer,
  shortcuts and executable are now LightSeeAI, with the new logo and the motto
  "SHOOT · SIGN · SHARE". The programs are now `LightSeeAI.exe` and
  `LightSeeAI-Setup.exe`.
- Migration from SnaplyAI: on the first start, LightSeeAI copies the old `datos`
  and `copias` folders, the saved settings, the Instagram session, the photo
  list, the saved texts and the old backups to the new folder. It checks every
  copied file before removing the old ones. If the copy fails, the app keeps
  using the old data and shows a clear message. Old SnaplyAI backups can be
  restored from "Restore".
- Installer: LightSeeAI Setup detects an installed SnaplyAI and replaces it
  without leaving two apps, two sets of shortcuts or the old startup entry. The
  "Start with Windows" option keeps working under the new name. The internal
  updater keeps its SHA256 check.
- Code: the photo editing engine (adjustments, effects, presets, histogram
  and edit defaults) now lives in `motor_edicion.py`. `publicar_instagram.py`
  imports it and keeps the same functions for the interface and the tests.
- Release smoke test in GitHub Actions: the workflow runs
  `humo_release.ps1` with the installer it just built, before it publishes
  the release. If the install, the update or the removal fails, the release
  is not published.
- Sharp window on scaled screens: LightSeeAI asks Windows for the real display
  scale (125 %, 150 %), so the text and the controls stay sharp. The main
  window, the preview box, the right column and "Big preview" grow with the
  scale and still fit the screen. The installer and uninstaller windows do
  the same.
- Histogram: "Adjust & effects" (main window and "Big preview") shows a
  histogram of the edited photo, without the border or the signature. Under
  it, a line warns when lights or shadows are clipped (for example,
  "Lights clipped: 2.0%"), so you can bring them back with the bars.
- Dust & scratches: the effect now draws more soft dust specks (some in
  small groups), short curved fibres and fine scratched lines with a
  slight curve and changing strength, like a scanned film, instead of
  round dots and straight lines. The amount grows with the bar and looks
  the same in the preview and in the post.
- Vintage Slide: the preset no longer uses dust. It now has warm slide
  colour, lifted blacks, a light glow, fine grain and a soft vignette.
- Auto post: write several times a day (for example "9, 14:30, 20"), choose
  its own destination ("Feed post" or "Story"), and see the queue of the
  next four sends under the options. Select a send and press "Skip selected
  send" to skip it. If several times passed while the computer was off, it
  posts only the last one.
- First-time setup guide: the first time the app opens, a guide with four
  steps (account, photo folder, border and signature, auto post and
  notices) shows what is ready and what is missing. "Check everything"
  shows the list (account, folder, signature, auto post time and
  notifications) with OK, TO DO or OPTIONAL. Open the guide again with
  "Setup guide" at the top of the window.
- Effect colours: the colour buttons for Light leak, Split tone, Duotone
  and Color pop now sit under their own bar, not in a separate block
  after Point Colour.
- Colour noise and Noise reduction: both bars now change the photo
  clearly. The smoothing grows with the bar and with the photo size, so
  the preview and the published photo show the same result.
- Whites: the bar now changes the light zones clearly, in both
  directions, and leaves the dark zones almost equal.
- Reviewed the adjustment and effect bars: Sharpness, Texture, Focus
  mask, Clarity to the left, Blacks, Split tone, Tilt-shift and Chromatic
  now change the photo more clearly, and the change grows with the bar.

## 2.6 — 2026-12-26

- Versions: the libraries in requirements.txt, and PyInstaller in the new
  requirements-build.txt, are fixed to exact versions. The fixed tests run
  on Python 3.12 and 3.14. The `copias` folder, with automatic backups made
  from the source code, is not sent to git.
- Error log: if something fails, LightSeeAI saves the date, the version, the
  Python version and the trace in `datos/error.log` (the old file goes to
  `error.old.log` when it passes 200 KB) and shows a short message. A
  failure at startup shows a message and closes; a failure in the window
  keeps the app open and shows the message once.
- Extra backup folder: in "Restore a backup" you can choose a second
  folder. Each automatic backup is copied there too, and that folder keeps
  the last 3 copies. If the copy to that folder fails, the local backup is
  still saved and "Activity" shows a warning. The folder must be outside
  `datos` and `copias`.
- Installer: `LightSeeAI Setup.exe --quiet` installs without a window
  (`--no-desktop` and `--dest <folder>` are optional), and
  `Uninstall LightSeeAI.exe --uninstall --quiet` removes LightSeeAI without a
  window. With `--remove-data` it deletes the saved data too; without it,
  `datos` stays, as the checkbox in the uninstaller says. The uninstaller
  no longer deletes `datos` when the checkbox is not ticked.
- Fixed tests: new tests for the error log, the extra backup folder, the
  "Close LightSeeAI" window and its three buttons, closing completely or to
  the tray, the tray menu, the main window shortcuts, and the installer
  without a window (it keeps `datos` when you do not ask to delete them).
- Release smoke test: new `humo_release.ps1` script and
  `PRUEBA_RELEASE.md` checklist: silent install, files, shortcuts, Apps
  entry, update over the install keeping `datos`, open the app, and quiet
  uninstall.

## 2.5 — 2026-12-25

- Presets: a new PRESETS block at the top of "Adjust & effects" has 24
  ready looks in six groups (Colour, Film, B&W, Landscape, Portrait and
  Style): Warm Glow, Teal & Orange, Faded Matte, Soft Skin, Bright &
  Airy, High Contrast B&W and more. Choose the look in "Preset", look
  only at one group or at your favourites in "Group", keep a look with
  the "★ Favourite" box (the app saves your favourites in
  "datos/ajustes.json"), and set its "Intensity" from 0 to 200 %.
  A preset is a layer: it adds its light, colour and effects on top of
  your bars and does not replace them. Some B&W presets also set the
  filter ("B&W" or "Noir") and the black and white mix. Double-click
  "Intensity" to go back to 100 %.
- Light and colour bars: new "Exposure" (in steps of light: +50 doubles
  the light and -50 takes half of it) and "Whites" (moves the very
  lightest part of the photo). Highlights, Whites, Shadows and Blacks
  now work on a smooth base of the photo (guided filter), so they do
  not make halos at the edges.
- New detail bars: "Texture" (force of the fine detail), "Focus mask"
  (sharpens only the edges and the detail, not the flat zones) and
  "Colour noise" (softens the colour specks and keeps the light). Focus
  mask and Colour noise go from 0 to 100 and ignore negative values, as
  Noise reduction.
- Vibrance now works in OkLCh, a colour space where colour and light
  changes look even in the whole photo, and takes care of the skin
  tones: on skin, the change is softer than in the rest of the photo.
- White balance eyedropper: under the bars, press "Pick grey on the
  photo" and click a grey or neutral area of the photo (in the preview
  or in "Big preview"). The app moves Temperature and Tint to make that
  area neutral. Press the button again to turn the eyedropper off.
- Colour mixer: a new COLOUR MIXER block changes Hue, Saturation and
  Luminance (-100 to 100) of 8 colours one by one: Red, Orange, Yellow,
  Green, Aqua, Blue, Purple and Magenta.
- Colour grading: a new COLOUR GRADING block gives a colour to the
  Shadows, Midtones and Highlights. Press the colour button of a zone to
  choose the colour, and move its bar (0 to 100) to set how strong it
  is. Each zone has its own colour, and each photo keeps its colours.
- Black & White mix: a new BLACK & WHITE MIX block has "Red channel" and
  "Blue channel" (-100 to 100). It changes how light or dark reds and
  blues come out in black and white, and only works with the "B&W" or
  "Noir" filter.
- Point Colour: a new POINT COLOUR block changes one colour of the
  photo. Press "Pick on the photo" and click the colour you want in the
  photo, or press the colour button and choose it in the Windows colour
  window. Then move Hue, Saturation and Luminance (-100 to 100), and
  "Range" (0 to 100, 40 at first) to set how many close colours change
  too. Point Colour works in OkLCh: Hue turns the colour, Saturation
  raises or lowers how strong it is and Luminance changes only its
  light.
- "Copy adjustments" and "Paste adjustments": new buttons in the main
  window (under the style buttons) and at the top of "Big preview".
  "Copy adjustments" copies the filter, zoom, aspect ratio, the light
  and colour bars, the effects, the preset with its intensity, the
  colour mixer, the colour grading, the black and white mix and Point
  Colour. Choose another photo and press "Paste adjustments". The turn,
  mirror, straighten, perspective, bokeh and smooth skin of each photo
  stay as they are. Undo brings the photo back.
- "Before / After", and holding B, now also hides the preset, the
  colour mixer, the colour grading, the black and white mix and Point
  Colour. "Reset" puts all of them back to zero, with no preset.
  "Apply to all" and the styles keep the new adjustments, and old styles
  and drafts still load.
- The adjustments stay in the draft and in the styles, one set for each
  photo, and the app applies them when it shows the photo, posts it or
  exports it: they are not destructive.

## 2.4 — 2026-12-21

- Automatic backups: LightSeeAI saves a copy of the "datos" folder in the
  folder "copias", next to "datos". It makes one before each update and
  one every week, and keeps the last 3. The files are .zip files in the
  same format as "Backup", so "Restore" opens them. Automatic backups do
  not include the local AI model, the logs or the password file, and the
  app opens each .zip after making it to check that it works. The backup
  runs in a background thread, so the window does not freeze while it
  works. If the backup before an update fails, the update does not run.
- "Restore" shows the automatic backups with their date and size, and
  still lets you choose another .zip file. Before restoring, it saves a
  backup of the current "datos" folder, so a restore can be undone. The
  manual "Backup" warns that the file contains the session and the
  password.
- New box "Start with Windows (minimized to tray)": LightSeeAI opens with
  Windows in the tray, so the auto post and the weekly backup work even
  when the window is closed.
- Update from the app now checks the SHA256 of the downloaded installer
  against the hash published in the release notes (or in the SUMAS.txt
  file, when the release has it). If the hashes do not match, the app
  deletes the file and does not install it. If the release does not
  publish the hash, the app does not download the installer and opens the
  release page instead.
- Auto post no longer loses a day when the computer is off or asleep, or
  when the internet fails. If the hour passed while the app was closed or
  the computer was asleep, the photo goes out when the app opens or the
  computer wakes, as long as it is still the same day. A failed auto post
  no longer marks the day as done: the app tries again every few minutes
  during that day, the red bar and the Windows notification show the
  failure once, and "Retry failed" tries at once. If the internet is down
  when the app opens, it tries the saved session again by itself. The line
  under the days says "Auto post: waiting to post today" while today's
  photo is still pending.
- Faster preview: the main window now processes the photo at the size of
  the preview box (about 432 px) instead of 1080 px, so moving the
  sliders with several effects is much quicker. "Big preview", the
  100 % zoom, the published photo and "Export JPG…" keep the full size.
- Motion blur, Mirror and Poster were removed from the effects list.
- Undo and Redo now cover the border, the frame, the signature, the
  styles and "Apply to all". One Undo after "Apply to all" or after a
  style brings every photo, the frame and the signature back.
- Prism now covers the whole photo with diagonal bands of rainbow
  light. Before, it only added a narrow diagonal band in the middle
  and the rest of the photo stayed without the effect.
- Double-click any bar in "Adjust & effects" (main window or "Big
  preview") to send it back to 0: effects, Light and colour bars,
  Straighten, Perspective, Bokeh and Smooth skin. Undo brings the old
  value back.
- "Big preview": the controls panel now shows all the effects. The
  scroll area used the height of the photo box, so the last effects and
  the local retouch were cut off and the scroll bar did not move. Now
  the scroll area has the full height of the panel, and the mouse wheel
  moves the panel up and down.
- Zoom at 100 % in "Big preview": double-click the photo, or press
  "100%" under it, to see the real pixels (1 photo pixel = 1 screen
  pixel). Drag the photo with the mouse to move around it. Press "Fit"
  or double-click again to see the whole photo. When you choose another
  photo, the 100 % view starts again from the centre.
- Keyboard shortcuts in the main window and in "Big preview": Ctrl+Z
  (Undo), Ctrl+Y (Redo), Left and Right arrows (previous and next photo
  of the list) and B held down (Before / After: shows the original
  photo and returns when you let go). In a text box the keys keep
  working for the text, and the arrows on a slider move the slider.
- "Export JPG…", at the bottom of the right column next to "Publish":
  it saves each photo of the list as a JPG in the folder you choose, with
  the border, the signature and the edit of the photo, the same as the
  post. Before the folder, a window asks the JPG quality (50 to 100, 92
  at first; the app remembers it) and has "Only the marked photos" to
  save just the photos selected in the list. It shows the progress in
  the status line and, at the end, how many photos went out. If a photo
  with the same name is already in the folder, it adds "_1", "_2" and so
  on.
- Creative filters in the PREVIEW block: a "Filter" list under the rotate
  buttons (B&W, Sepia, Warm, Cool, Vivid, Fade, Drama, Noir) changes the
  look of the photo of the preview. The post carries the filter, and the
  white border and the signature stay as always. "Reset" puts the photo
  and the filter back. Each photo keeps its own filter in the draft, also
  for auto post and one photo per post.
- Before / After: press and hold the "Before / After" button next to
  Filter to see the original photo, without the filter, while you hold
  it. When you let go, the photo with the filter comes back. It only
  changes the preview.
- Framing: a "Zoom" bar (1× to 3×) and drag the photo in the preview to
  move it. Double-click the photo, or press "Fit", to center it again.
- "Adjust & effects ▸" opens the panel under "Save style":
  Straighten (-15° to +15°), Perspective (-100 to 100), Aspect
  ratio (Original, 1:1, 4:5, 5:4, 16:9, 9:16), "Auto light" (sets Brightness
  and Contrast from the histogram), fourteen bars for light and
  colour (Brightness, Contrast, Highlights, Shadows, Blacks,
  Saturation, Vibrance, Temperature, Tint, Hue, Sharpness, Clarity,
  Dehaze, Noise reduction), thirteen effects (Vignette, Grain, Glow,
  Light leak, Split tone, Tilt-shift, Chromatic, Soft focus, Duotone,
  Dust & scratches, Color pop, Prism, VHS) and "Local retouch": Bokeh
  and Smooth skin. All of them work
  on your PC, without internet.
- "Undo" and "Redo", under the Zoom bar: one step back or forward in the
  edit of the photos, the border, the frame, the signature, the styles
  and "Apply to all".
- "Apply to all" copies the look (filter, zoom, bars, effects and
  aspect ratio) to every photo in the list, in one step of Undo. Each
  photo keeps its own turn, mirror, straighten, perspective and retouch.
- "Style" list and "Save style": save the look of a photo with a name, in
  "datos/estilos.json", and give it to other photos. A style now keeps
  also the frame (white border, thickness, Polaroid style), the border
  colour, the background and the signature (text or image, position,
  size, font and opacity). New "Rename" and "Delete" buttons to change
  the name of a style or remove it, and "Default for new photos": tick
  it to give the chosen style to every photo you add later, also from
  the watched folder. Styles saved by older versions only change the
  edit.
- Border and signature: border colour (list or "Custom…"), frame from 0%
  to 100%, Polaroid style (more space below), background of the square
  frame (border colour, blurred photo or the colour of the photo) and a
  signature with your own image: tick "Use my own image as signature"
  and press "Upload image…" (PNG, JPG, WebP or BMP).
- The preview photo stays fixed at the top of the PREVIEW block. The
  edit controls, in the "EDIT PHOTO" block, and the "Adjust & effects"
  panel scroll below it with their own bar, so you see the photo while
  you move the bars. In a low window the photo gets smaller to leave
  room for the controls.
- "Local retouch" works on your PC, without internet: Bokeh (from 0 to
  100) blurs the background around the centre and keeps the centre
  sharp, like a portrait lens; Smooth skin softens skin tones and keeps
  the edges. Both use photo filters, not a neural network. Bokeh works
  best when the subject is in the centre of the photo.

- Photo list with thumbnails: each photo in the list shows a small
  picture of it next to the name, so you know which photo it is without
  clicking. The photo you mark still shows big in the preview on the
  right. Drag photos from Windows Explorer and drop them on the list or
  on the preview to add them (also a whole folder).
- Your account folds to one line when there is a session: "Connected as
  @user" with a "Change account" button. The button shows the username
  and password form again (also when Instagram closes the session).
- The "Publish" and "Stop" buttons stay fixed at the bottom of the right
  column, always in view, without scrolling down to the PUBLISH block.

- The preview works on a reduced copy of the photo (1080 px on the long
  side) and keeps it while you move the bars: the preview answers fast
  also with big photos. Auto light looks at the photo without the frame.
  Brightness at +100 doubles the light, so Auto light also centres dark
  photos.
- Effect colours: the colour buttons under the effect bars — Shadows
  and Lights for Split tone, Dark and Light for Duotone, Keep for
  Color pop, Colour for Light leak — open the Windows colour window to
  pick your own colours instead of the fixed ones. Each photo keeps
  its colours in the draft and in Undo, and they go with "Apply to
  all" and the styles.
- New bars and effects: Hue, Dehaze and Noise reduction next to the
  other bars; Color pop, Prism and VHS
  under Dust & scratches. All of them work on your PC, without
  internet, with Undo, styles and "Apply to all".
- "Big preview", next to "Adjust & effects", opens the panel in a
  separate window with the photo big on the left (up to 900 px wide)
  and the bars on the right. Both previews change at the same time and
  the big window follows the photo you choose in the list. Undo,
  Redo, Before / After, Reset and Apply to all sit at the top of the
  panel, so you can edit without going back to the main window.
- Aspect ratio: new 5:4 and 16:9 shapes in the list (Original, 1:1, 4:5,
  5:4, 16:9, 9:16). They work with and without a border, and each photo
  keeps its own ratio.

## 2.3 — 2026-12-21

- New "Auto post" in the PUBLISH block: tick the days of the week and an
  hour. On each of those days the app posts one photo from the watched
  folder, with the text, the border, the signature and the hashtags of the
  panel. It posts at most one photo per day and never twice on the same
  day.
- Open window comes back: opening LightSeeAI again brings the open window to
  the front, also when it is minimized or in the tray. No more "already
  open" message.
- The tray does not hide the window if its icon cannot be added.
- The window size and position are saved only when they are real; a hidden
  or minimized window no longer saves 1x1.
- Failure notice: when a post of a batch or the auto post does not go out (no
  internet, session expired), LightSeeAI shows a Windows notification and a red
  bar in the window, with the reason, "Retry failed" and "Dismiss". The
  failed auto post stays marked when you open the app again.
- Update from the app: when GitHub has a newer version, an "Update to X"
  button next to the version downloads the installer, shows the progress,
  installs the new version and opens it again. The installer accepts
  "--update" to do this without a window.
- Pause in "day(s)": one photo per post each day, one carousel each day, or
  one story each day, at the hour you choose. The rest waits for the next
  day. Works with the photos of the list.
- New "Add folder" button, next to "Add photos": it puts every photo of a
  folder in the list.
- The tray, next to the clock: when you press the X, the app asks if it
  closes completely or keeps running in the background, with the auto post
  and the folder watch. Click the tray icon to open the window again, or
  right-click it to exit. The box "Minimize to the tray", under the top
  buttons, sends the app to the tray when you minimize the window.

## 2.2 — 2026-12-12

- The local AI works again in the version from GitHub: `llama-server.exe` was
  missing from the package, so the window said "the server is not in this
  copy". It is in the package now.
- The download and the new-version notice point to this repository.
- New screenshot of the window, with the GPS box and the signature in Small.

## 2.1 — 2026-12-12

- New icon: the camera and the paper plane on a rounded square. The shortcut
  on the desktop and the taskbar show it.
- The signature size starts at Small every time. You can choose Normal or
  Large after that.
- New option "Add camera + EXIF", in the post text block: it writes the
  camera, the lens, the settings and the date of the photo at the end of the
  text, and it follows the photo you choose. Each post gets the data of its
  own photo. Photos in HEIC keep their data in the JPG that the app makes.
- New box "Add GPS", next to it and off by default: it adds the coordinates
  of the photo to the camera line.
- With "AI text for each photo" on, the post text box shows the text of the
  photo you choose in the list, and what you write goes to that photo.
- With that option on, the app writes the text and the hashtags of each new
  photo by itself, in the background, when you add it.

## 2.0 — 2026-12-12

- The button "AI caption" is now "AI caption options".
- The app starts with 1 caption. You choose if you want more, up to 5.
- The local AI is much faster: one answer with all the captions, and a
  smaller copy of the photo. One photo takes a few seconds, not half a
  minute.
- English is the language of the app. Spanish and Swedish are extras. The
  local model writes in English and Spanish, so Swedish uses the API or
  Demo.
- The options of the AI are inside LightSeeAI, in the post text block: the
  engine, the language, the tone, the captions and the hashtags. The old
  button "AI text ideas" and the ChatGPT, Claude, Gemini, Grok and Copilot
  list are out of the app.
- Under the preview, four buttons turn the photo: "Left", "Right", the
  mirror with "Flip", and "Reset". The post and the preview follow them, and
  the draft keeps them.
- "Copy photo" is out of the app, with its Ctrl+C shortcut.
- CaptionAI is now inside LightSeeAI. One program does the photos and the text.

- New option inside the post text block: "AI text for each photo", with
  "Write all with AI". It writes one text for each photo in the list, one
  after another, shows the progress and stops when you press "Stop AI text".
- New button "AI caption", at the top right of the post text. It writes the
  captions and the hashtags of the photo you choose, and one press puts them in
  the text box.
- Three engines: a small vision model on your PC with no key and no network,
  the measured demo engine, and any OpenAI-compatible API. "Test the API"
  checks the key, the address and the model.
- The language (English, Spanish, Swedish), the tone, the number of captions
  and the number of hashtags are yours to choose. The window remembers them.
- The captions and the key stay in "datos/ia", so the "Backup" takes them. The
  local model stays in your Windows profile and LightSeeAI reuses the one that
  CaptionAI downloaded before.
- The app is called LightSeeAI, with the new logo of a camera and a paper
  plane, and the icon in the taskbar follows the same art.
- The small windows show the icon of the app in the title bar.
- When Instagram does not answer, the app says "No connection to Instagram"
  instead of the technical error of the library.
- If the engine stops in the middle of a photo, the app uses the local AI or
  Demo and says why.

## 1.2 — 2026-12-11

- The colours of the iPhone photos arrive right. The app kept the Display P3
numbers and lost the colour profile on the way to Instagram: the photo came
out dull. Now it turns the colours into sRGB, so they look the same in every
program and on Instagram, and the preview shows what you will post.
- The folder of the converted photos no longer grows. The app deletes the JPG
it made for a HEIC when you remove the photo from the list or when you post
it. Your HEIC file stays where it is.

## 1.1 — 2026-12-11

- Photos in HEIC and HEIF, as an iPhone saves them. The app used to reject
them. Now it turns them into JPG when you add them, the right way up, with
the full size and no visible loss.

## 1.0 — 2026-12-11

First public version.

- Pick one or many photos, and see the list with their names.
- White border: the photo goes in the middle of a white square, as the feed
  shows it. Turn the border off and the photo goes as it is.
- Signature in a corner of every photo, with the size, the font and the
  opacity you choose.
- Text of the post, with a counter of 2200 characters, hashtags and text for
  each photo.
- Publish to the profile (one photo per post, or all in a carousel) or to the
  stories.
- Pause between posts, retry when the network fails, and a limit of posts a
  day.
- The list, the text and the settings are saved. The posted photos are marked
  so you do not post them twice.
- Lightroom Classic plugin, to send the selected photo to LightSeeAI.
- Installer for Windows, with a shortcut and an uninstaller.
- The window is in English. The source code is free, under the MIT license.
