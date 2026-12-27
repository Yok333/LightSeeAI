LIGHTSEEAI
==========
SHOOT · SIGN · SHARE

Publish photos to Instagram.

What it does
------------
A window where you pick photos from your computer, write the text, and
post them to your Instagram account: to the profile or to a story.


How to install
--------------
Download the two programs from the Releases page of the project on GitHub.

1. Double-click "LightSeeAI-Setup.exe".
2. Keep "Create a shortcut on the Desktop" if you want one there.
3. Press "Install". The app goes in your own folder, with no administrator:
   C:\Users\YourName\AppData\Local\Programs\LightSeeAI
4. Open LightSeeAI from the Desktop or from the Start menu.

The release also has "LightSeeAI-Lightroom.zip": the Lightroom Classic plugin
with its steps in "INSTALL_LIGHTROOM.txt".

To remove it, open Windows Settings, then Apps, then LightSeeAI, then Uninstall.
Windows asks if you also want to delete the saved data.


Coming from SnaplyAI
--------------------
If you used SnaplyAI, open LightSeeAI once after installing it. It copies your
old "datos" and "copias" folders, your settings, your Instagram session, your
photo list, your saved texts and your old backups to the new folder. It looks
for SnaplyAI in the old "Programs" folder, in the user folder (for example
"C:\Users\YourName\SnaplyAI"), in AppData, in Program Files and in the
registry. It checks the copy before it removes the old files. If the copy
fails, LightSeeAI keeps using the old data and shows a clear message. Old
SnaplyAI backups in "copias" are in "Restore".

If LightSeeAI already has data and you still have an old SnaplyAI folder,
press "Restore" and then "Import from SnaplyAI…". The app searches the old
folder, asks you to confirm, and copies the history, hashtags, saved texts,
backups and missing files. It keeps your current session and settings, and it
does not change or delete the SnaplyAI folder.


How to open the app
-------------------
Double-click "LightSeeAI.exe" (or the shortcut that the installer makes).

You do not need to install Python. The first time, Windows can take a few
seconds, because the program unpacks itself.

If Windows shows "Windows protected your PC", press "More info" and then
"Run anyway". The program is not signed, so Windows shows that notice.


First time
----------
1. Type your Instagram username and password, and press "Connect".
   - If the account uses two-step verification, or Instagram sends a code to
     your email or phone, the app asks for the code in a small window.
   - If Instagram asks to verify the account, confirm it on your phone, wait
     2 minutes, and press "Connect" again. After this error the app blocks
     "Connect" for 2 minutes, so you cannot try many times in a row.
2. The session is saved in the "datos" folder, next to the .exe. Next time
the app opens, it connects by itself with that session: you do not type the
password again. If Instagram rejects the old session, the app does not try
the password by itself: it shows the username and password boxes and asks
you to press "Connect" once.

Instagram sees LightSeeAI as a Pixel 8 Pro phone. If Instagram sends you an
email about a new session on that phone, or asks for a code, it is the app,
not another person. LightSeeAI saves the phone profile in
"datos/dispositivo.json" and uses it again when you connect, so Instagram
does not see a new phone each time the session expires.

When the session is ready, the account block folds to one line:
"Connected as @user", with a "Change account" button. Press the button to
see the username and password boxes again.

"Remember username" keeps the name for the next time. "Remember password"
also keeps the password, and the app fills both boxes when it opens. The
app uses that password only when you press "Connect"; it does not try it by
itself when Instagram rejects the saved session. The password is saved
encrypted for your Windows user, in the file "datos/clave.bin". Another
Windows user or another computer cannot read it. Clear the box and the
password is deleted.


First-time setup guide
----------------------
The first time you open LightSeeAI, a guide with four steps opens:

1. Connect your account.
2. Choose your photo folder.
3. Set the border and the signature.
4. Plan auto post and notices.

Each step shows what is ready and what is missing. Press "Go to account",
"Choose folder…", "Edit signature" or "Open auto post" to go to that part of
the window. Press "Next" and "Back" to move between steps.

Press "Check everything" in any step to see the full list: account, photo
folder, signature, auto post time and notifications. Each line says "OK",
"TO DO" or "OPTIONAL" (signature and auto post are optional). "TO DO" lines
tell you what is missing and where to fix it. Press "Back to steps" to
return, or "Close" to finish.

To open the guide again later, press "Setup guide" at the top of the window,
next to the version.


Free extras (2.9)
-----------------
All of these extra tools are free and live inside the app:

- Accounts: in step 1, "Accounts" lists the saved accounts. Each account
  keeps its own session, posted photos, texts, draft, voice, calendar,
  auto post and queue. Switching accounts switches all of it.
- Post calendar: press "Calendar…" in step 5. It shows the month with the
  auto post sends and the state of each day with posts (✓ Posted or
  ✗ Failed). Click a day and press "Pin selected photos", or drag one or
  more marked photos from the list onto a day. Drag a pinned photo to
  another day to move it, or hold Ctrl to copy it. Drag a pin onto another
  pin of the same day to change the order. "Clear day" and "Clear month"
  remove pins. The auto post posts the pinned photos first that day.
- First comment: write "First comment" and, if you want, tick "Hashtags in
  the comment" so the hashtags go in the comment instead of the caption.
- Frames and fonts: choose Classic, Polaroid, Film, Magazine, Postcard or
  Gallery in "Look", and more fonts for the signature.
- Your voice: LightSeeAI saves your published texts (without hashtags) and
  the AI copies their length and emojis. Tick "Write like my past posts";
  press "My voice" to see or remove the examples.
- Post report: press "Post report…" to see published and failed posts, the
  last 7 days, a table with each post and "Retry failed".
- Collage and feed grid: "Collage…" joins two or more photos into one
  1080 px image and adds it to the list; "Feed grid" shows the profile in
  three columns.
- Reels and short video: add .mp4, .mov, .m4v or .webm videos. Videos use
  the Edit panel: rotation, flip, crop (zoom, centre and aspect ratio),
  light, colour, filters, effects and presets. The preview shows the frame
  at the cut start with that edit. The app posts them as Reels (or video
  stories) at 1080 x 1920 with the frame, the signature and the audio. You
  can cut the start and the end in seconds in "Video cut (seconds)"; the
  preview shows the new start frame and the length of the cut. Videos use
  ffmpeg, a free video tool. If it is missing, the window shows "Download
  ffmpeg" at the top: press it and the app downloads ffmpeg (about 120 MB),
  checks its SHA256 and keeps it in "datos/bin". You can also install
  ffmpeg yourself or put it on the PATH.
- Free music: the "Music" list in Publish has five original tracks made for
  LightSeeAI (Sunny Walk, Calm Sea, City Lights, Golden Hour and Tiny
  Steps). All five play at the same volume. Choose one for a video and it
  becomes the sound of the Reel; the original sound of the video stays at
  50 % (change it with the volume sliders in the Video editor) and the music
  fades in at the start and out at the end. The same list works for photos: choose "Reel: all photos in one
  video" in Publish and the app joins the photos with their border, frame,
  signature and edit in one vertical Reel (3 seconds each) with that music.
- Video editor: press "Video editor…" next to "Video cut (seconds)" in
  Publish. A window opens with a player on the left (Play/Pause with sound)
  and the frame strip on the right, with two cyan handles for the cut start
  and end. Drag the handles, or move the yellow playhead and press I (cut
  start) and O (cut end). Shortcuts: Space plays or pauses, Left/Right move
  0.1 s and Shift+Left/Right move 1 s. Below the strip: choose the music,
  "Play track" plays the free track alone, and the sliders set the music
  volume and the original sound volume (0 to 100 %; the original slider is
  off when the video has no sound). The player shows and sounds the real
  mix. "Export" saves a 1080 x 1920 Reel MP4 with the cut, frame, signature,
  edit, music and volumes; "Close" returns to LightSeeAI and applies the
  changes. The editor needs ffmpeg and ffplay (both come with "Download
  ffmpeg").


The steps of the window
-----------------------
The left side of the window shows one step at a time: 1 Account, 2 Photos,
4 Border and 5 Publish. Section 3 (POST TEXT) is in the step 2, below the
photo list, so you see the text of the photo you click. Press a tab, or use
"Back" and "Next", to move between steps. "Step 2 of 4" tells you where you
are.

- When there are no photos, a "START HERE" box shows a big "Add photos"
  button.
- When "AI text for each photo" is on, click a photo in the list and the box
  of POST TEXT, below the list, shows the text that the AI wrote for that
  photo. The box has a scrollbar for long texts.
- Each block has a "?" at the right of its title. Press it to see a short
  phrase that explains the block.
- The line under the top bar shows the state of the post, for example
  "3 photo(s) ready · text ready · @user connected", and the next step, for
  example "Next: write the post text." or "Ready to publish.".
- "Publish" is enabled only when there is an account, at least one photo and
  the text. "Export JPG…" is a secondary button, and "Stop" is red.
- The photo list shows "3 of 9 ready · 4 of 9 texts" and marks each photo
  with "✓ text" if it has its own text, "✗ text" if the AI could not write
  it, or "✓ posted" if it was posted before.
- The preview stays fixed at the top right, and it is bigger. The mouse wheel
  moves the left and right columns.
- The grey text is lighter, to read it better on the dark background.


Add photos
----------
You have three ways:

1. Press "Add photos" and choose one or more files (JPG, PNG, WEBP, BMP).
2. Drag photos from a folder in Windows and drop them on the photo list or
   on the preview. You can also drop a whole folder.
   Each photo in the list shows a small thumbnail next to its name. The
   photo you mark still shows big in the preview on the right.
3. Press "Choose folder" and pick a folder. The app adds all the photos in
   it and starts watching it.
4. Press "Add folder" and pick a folder. The app adds all the photos in it
   to the list, and that folder becomes the watched folder. It does not
   change how you post.

"Watch folder for new photos" turns on by itself when you choose a folder.
The app follows the folder of the photos you add: when you add photos from
another folder, the watched folder changes to that one.

With the box checked, the app looks at the folder every 2 seconds and adds
the new photos by itself. The label next to the button shows the folder.

The app opens JPG, PNG, WEBP and BMP. It also opens HEIC and HEIF photos,
the format of many iPhones: the app turns them into JPG when you add them,
with the full size and the colours of the phone. Your HEIC file stays where
it is.

"Include subfolders" makes the folder choices go into the subfolders too. It
works for "Choose folder", for a folder you drop, and for the watch. Leave it
off to use only the photos in the first level.

You can remove one photo or several: click a photo, then click more with
Ctrl (or press Shift for a group), and press "Remove photos". A photo you
remove with "Remove photos" or "Remove all" does not come back while the
folder is watched. To add it again, drop it on the list or add it with
"Add photos".

When you click a photo, the preview shows it, so you see the photo before you
remove it. The line under the preview says which photo it is, for example
"Photo 3 of 8 · playa.jpg · 1080 × 1350 px". When you mark more than one, the
preview shows the last one you clicked and the line says how many are marked,
for example "... · 2 marked".


Duplicated photos
-----------------
The app also remembers the content of every posted photo. If you add the same
photo again, also as a copy in another folder or with another name, "Activity"
tells you that it was posted before. This stops a double post by mistake.


Posted photos
-------------
When a post is ready, the app takes the photos out of the list and writes
the post code in the file "datos/publicadas.txt". The code also appears in
"Activity".

With this, the folder watch does not add a posted photo a second time, even
if you close the app and open it again. This stops a double post by mistake.

If you want to post a photo again on purpose, drop it on the list or add it
with "Add photos". The app adds it, and "Activity" tells you that the photo
was posted before.

To forget the list of posted photos, close the app and delete
"datos/publicadas.txt".


Post
----
1. Write the text. The maximum is 2200 characters. You can also paste a text:
   right-click in the box and choose "Paste".
2. Choose how to post:
   - "Carousel: all photos in one post": up to 10 photos go together in
     one profile post. With one photo, it is a normal post. With more than
     10 photos, the app posts the first 10 as a carousel, then the next 10
     as a new carousel, and so on. It waits the "Pause" time between
     carousels. The text is the same for every carousel.
   - "One photo per post": each photo goes alone, with a pause between
     them.
   - "Story: only the first photo". With "day(s)" in the pause and several
     photos in the list, the app posts one story each day instead.
   - "Reel: all photos in one video": the photos go out as one vertical
     Reel with the music you chose. Each photo stays 3 seconds; the Reel
     takes up to 30 photos (90 seconds).

Next to "Pause" there is a list: "minute(s)" or "day(s)".

- "minute(s)": a photo goes, and the app waits that number of minutes
  before the next one.
- "day(s)": the app posts one thing each day, and the rest waits for the
  next day. With "One photo per post" it posts one photo each day; with
  "Carousel" it posts a carousel of up to 10 photos each day; with "Story"
  it posts one story each day, also with several photos in the list. Below
  the pause it says "One post each day at" and the hour, from 0 to 23.

With "day(s)", the next post goes the next day at that hour, and so on.
The batch needs the app open: you can keep it in the tray. If you close
LightSeeAI completely, the batch stops and the photos that are left stay in
the list. "Activity" says when the next one goes, the top of the window
shows the time that is left, and "Stop" cancels the wait.

3. Press "Publish". The app shows the review window first (see below).
4. Look at the review and press "Post".

When the work finishes, the app puts its window in front and shows a message
with the result, for example "The work is finished. 10 of 10 photos posted."
For one post, the message also has the link of the post. This way you know it
is done while you work in another program. The result stays in "Activity".

The app also plays the sound of Windows and shows a Windows notification (a
"toast", at the bottom right of the screen) with the same text. The notification
shows the name and the icon of the app, so it is easy to know where it comes
from. If Windows does
not show the notification, "Activity" tells you, and the sound and the message
come anyway.

If a post fails (no internet, or Instagram closed the session), the app does
not take the photo out of the list. It puts "(failed)" in front of the name,
in red, shows a red bar at the top of the window, and shows a Windows
notification with the reason, for example "2 photo(s) failed to post. No
internet connection. Check the internet, then retry."

The bar has two buttons. "Retry failed" posts the failed photos again, and
"Dismiss" hides the bar and the marks. If the session expired, press
"Connect" first. The marks also go away when a new post starts.

If the auto post fails, the photo stays in the watched folder. The bar says
"Auto post failed: foto.jpg." and "Retry failed" tries it again. The app
remembers the failed auto post when you close and open it again.

While a batch runs, the window says which photo goes and the time that is
left, for example "Photo 4 of 10: playa.jpg · about 35 min left". In a pause it
says the same for the whole batch: "Paused. 4 minute(s) left · batch: about
12 min left". The time counts the pauses that are left and the time the app
took for each photo. During a pause, that time goes down with the countdown,
minute by minute.

Before a long batch (more than one photo with a pause, or more than 10 photos),
the app asks Instagram if the session still works. If the session is closed,
nothing is posted: the photos and the text stay in the window, and a message
tells you to press "Connect" with your user and password and then "Publish"
again. If the internet fails, the app tells you in the same way. "Activity"
keeps a line of what happened.

In a carousel, the first photo of the list is the cover. To change the order,
choose a photo in the list and press "Up" or "Down". The list and the preview
follow the new order.


Posts a day and the daily limit
-------------------------------
The top of the window shows the posts of today, for example "Today: 4 / 20
posts".

"Max posts a day" sets the limit, 20 by default. When the limit is reached,
the app does not post more that day: it says so in "Activity", waits until
the next day, and then goes on by itself with the photos that are still in
the list. Leave the app open for that.

Press "Stop" to cancel the wait. The photos stay in the list.

Instagram blocks accounts that post a lot. 20 posts a day is already a lot:
for a normal account, use 3 to 5.


The tray, next to the clock
----------------------------
When you press the X, LightSeeAI asks what to do:

- "Keep running in the background": the window hides and the app goes on in
  the tray, next to the clock. The auto post and the folder watch go on.
- "Close completely": the app closes, as before.
- "Cancel": the window stays open.

The icon of the app stays next to the clock, at the right of the taskbar. If
Windows hides it, press the small arrow to see it.

- Click the icon (or double-click it) to open the window again.
- Right-click the icon and choose "Exit" to close LightSeeAI for good.

If Instagram closes the session while the app is in the tray, Windows shows a
notification. When you open the window, LightSeeAI goes to the account block
and asks you to press "Connect" again (and to type the code if Instagram
sends one).

Under the Backup and Restore buttons there is the box "Minimize to the tray".
When it is ticked, the minimize button of the window also sends the app to
the tray.

Next to it there is the box "Start with Windows (minimized to tray)". When it
is ticked, LightSeeAI opens alone when you start Windows, with the window in
the tray. The auto post and the weekly backup work even if you do not open
the window. To open LightSeeAI again, click the icon next to the clock.

Auto post: one photo at the times and days you pick
---------------------------------------------------
In the PUBLISH block, tick "Auto post". In "Times" write one or more hours,
separated by commas: for example 9, 14:30, 20. Write 9 for a time from 9:00
to 9:59 (the minute is always the same for that day and that time), or 14:30
for an exact time. Tick the days of the week and choose "Auto post to":
"Feed post" or "Story". For example, Mon, Wed and Fri, to post three times a
day on those days.

At each time of each ticked day, the app takes the first photo of the
watched folder ("Choose folder", in the PHOTOS block) that was not posted
before. It uses the text, the border, the signature and the hashtags of the
panel, the same as "Publish". The photo goes out alone: the review window
does not open.

It posts one photo at each time. If a time passed while the computer was off
or asleep, or the app was closed, the photo goes out when you open the app
or wake the computer, as long as it is still the same day. If several times
passed, it posts only the last one and skips the earlier ones. If the
watched folder has no new photo at that time, the app waits and posts when a
new photo appears that day; "Activity" says when the folder is empty.

The installed app also adds a task in Windows Task Scheduler with your auto
post days and times (one task for the active account, named "LightSeeAI
AutoPost"). Windows opens LightSeeAI in the tray at those times even if the
app was closed. If the computer was off, the task runs when Windows starts
and the app posts that day if the hour still counts. Turning auto post off or
uninstalling LightSeeAI removes the task.

If the auto post fails (for example, no internet), that time is not marked
as done. The app shows the failure once, in the red bar and with a Windows
notification, and tries again every few minutes during that day until the
photo goes out. If the internet is down when the app opens, the app tries
the saved session again by itself. "Retry failed" tries at once, and
"Dismiss" hides the bar. If the session expired, press "Connect" once; the
app does not try the password by itself.

The line under the days says when the next auto post is, for example "Next
auto post: Wed 16 Dec, 10:23". When the time of today arrived and the photo
is still waiting, it says "Auto post: waiting to post today".

Under the days, "Auto post queue" shows the next four sends, with the day,
the time, the destination and the state: "next", "scheduled", "waiting" or
"failed". Select a send and press "Skip selected send" to skip it without
posting it; if you skip the send of now, the earlier times of today are
skipped too. The next send goes on as usual.


Delete the last post
--------------------
"Delete last post" deletes from Instagram the last post that the app made,
with the text you sent. The photos go back to the list, so you can correct
the text and post them again.

The button asks first. It works with the session you have, so press
"Connect" before you use it.


Review before posting
---------------------
"Publish" does not send the post. It opens a window with what will go out:

- The first photo, with the white border and the signature, as Instagram
  will show it. The name of the photo is under it.
- The final text, with the hashtags, and the count of characters.
- What will happen: one post, a carousel, the number of carousels, the story,
  or the pause between posts.

Press "Post" to send it. Press "Back" to change something: the app closes the
window and nothing goes out. The same happens if you close the window with X.

When you press "Publish" again, the app shows the review again, with the new
text and the new photos.


Photo hashtags (block 3)
------------------------
"Add photo hashtags" puts a list of 28 hashtags for photography at the end
of your text. They help your photo and your name as a photographer reach
more people. The list is in the app: you do not need an account or internet.

- With a text in the box, check the box and the app adds the hashtags right
  away. You see them and you can change them or take one out.
- With an empty box, the app adds them when you press "Publish".
- Uncheck the box and the app takes out the hashtags that it put in.
- After you publish, the hashtags stay in the text box.
- The hashtags are in English. These photography tags reach people in every
  country. "Text in" is only for the text and for the AI request.
- The app does not repeat a hashtag that your text already has, and the text
  never goes over 30 hashtags or 2200 characters. If the text has no room
  for all of them, the app adds the ones that fit.
- "Activity" says how many hashtags the app added.

To change the list, press "Edit hashtags":

- "Your photographer tag": type your name, for example "ana garcia", and
  press "Add to the list". The app makes the tag "#anagarcia" and puts it at
  the end of the list. It remembers the tag for the next time.
- The big box has the hashtags. You can write one per line, or several
  separated by spaces. Add, change or delete them.
- "Save" keeps the list. "Restore defaults" puts the list of the app back.
  "Cancel" closes the window and keeps the old list.
- "Hashtags in each post": how many of the list go in one post. Each post
  uses the next ones, so two posts do not have the same hashtags. At the end
  of the list it starts again at the top.
- The app uses 30 hashtags at most. If the list is longer, it uses the first
  30.


Camera info (block 3)
---------------------
"Add camera + EXIF" writes the camera, the settings and the date of the
photo at the end of the text, for example:

    Sony ILCE-7M4 · FE 35mm F1.8 · 35mm · f/1.8 · 1/250s · ISO 400 · 12 Dec 2026

- Check the box and the app adds the line of the photo you chose.
- Choose another photo and the line changes to that photo.
- Uncheck the box and the app takes the line out.
- "Add GPS" adds the coordinates of the photo at the end of the line, for
  example "4.7110, -74.0721". It is off by default, because the post shows
  the place to everyone. It only works with "Add camera + EXIF" on.
- With "One photo per post", each post gets the data of its own photo.
- The photo must keep its data (EXIF). A copy without it has no camera
  info, and the app says so in "Activity". Photos from an iPhone keep
  their data, because the app copies it to the JPG it makes.
- The line goes before the hashtags. If the text is full, the app says
  that there is no room.


AI captions inside the app (block 3)
------------------------------------
"AI caption options", at the top right of block 3, writes the text with the
engine of CaptionAI, now inside LightSeeAI.

The options of the AI are in block 3, in the same row as the hashtags:
the engine, the language of the text, the tone, how many captions and how
many hashtags. The app remembers them.

1. Choose the photo in the list.
2. Press "AI caption options".
3. Press "Write captions". The local AI takes a few seconds for each photo.
4. Choose a caption in the list and press "Use caption + hashtags" or
   "Use caption only". The text goes to the box of block 3, ready to publish.

To write the text of many photos at once, use the option in block 3:

1. Tick "AI text for each photo". A box with the option appears below the
   hashtags, inside the post text block.
2. Press "Write all with AI". The app writes one text for each photo in the
   list, one photo behind another, and shows the progress.
   To write only the text of the photo you choose, press "Write with AI".
   A photo without text stays in the list marked with "✗ text".
3. Press "Stop AI text" to stop after the photo in progress.
4. Use "One photo per post" in the publish block. Each post takes the text
   of its photo. "Text for each photo", at the top right, shows these texts
   and lets you change them.

With the option on, the box of block 3 shows the text of the photo you
choose in the list. What you write there is the text of that photo.

With the option on, the app also writes the text and the hashtags of each
new photo by itself, in the background, when you add it. It takes a few
seconds for each photo. A photo that already has a text keeps it.

The local AI writes one photo in a few seconds. The option uses the
engine, the language and the tone of the controls in block 3.

"AI caption options" also has the API key, the address and the model, and the
button that downloads the local model. The captions go in the same window.

English is the language of the app. Spanish and Swedish are there too. The
local model writes in English and in Spanish; for Swedish it uses the Demo
engine or the API.

The engines:
- "Auto": the API if you set a key, then the local AI if it is installed,
  then "Demo".
- "Local AI": a small model on this PC. No key and no network after the
  download. The button downloads it once: 332 MB.
- "Demo": reads the light, the colour, the framing and the data of the photo.
- "API": any OpenAI-compatible address. Set the key, the address and the
  model, and press "Test the API".

The key stays in "datos/ia/config.json" and the history of the captions in
"datos/ia/history.db": both go in the "Backup". The local model goes in your
Windows profile. LightSeeAI uses the model of CaptionAI if it is already in this
PC, so you download it only once.

The "Publish" and "Stop" buttons stay fixed at the bottom of the right column,
always in view, even when the PUBLISH block is below the edit controls.


Export the finished photos
--------------------------
Press "Export JPG…", at the bottom of the right column, next to
"Publish". A small window asks the JPG quality (from 50 to 100; 92 at
first, and the app remembers it) and lets you tick "Only the marked
photos" to save just the photos you select in the list. Then choose a
folder. LightSeeAI saves each photo as a JPG in that folder, with the
border, the signature and the edit of the photo, the same as the post:
border colour, frame, Polaroid style, background, signature and the
edit of each photo. The app shows the progress in the status line. A
photo that fails does not stop the others. At the end, a window says how
many photos went out. If a photo with the same name is already in the
folder, the app adds "_1", "_2" and so on.


Turn the photo in the preview
-----------------------------
Under the preview there are four buttons. They work on the photo you see,
the one you chose in the list:

- "Left" and "Right" turn the photo a quarter turn.
- "Flip" puts the photo the other way round, like a mirror.
- "Reset" puts the photo back as it was.

The app posts the photo turned, and the border and the signature follow it.
The line under the preview says the turn and the mirror of the photo. The
app keeps them with the draft, so they are there the next time.

Under the rotate buttons there is the "Filter" list. It gives the photo a
creative look: "B&W", "Sepia", "Warm", "Cool", "Vivid", "Fade", "Drama" or
"Noir". "None" leaves the photo as it was. The post goes out with the
filter of the photo, and the white border and the signature stay as
always. "Reset" also clears the filter. Each photo keeps its own filter
with the draft.

Press and hold "Before / After", next to the "Filter" list, to see the
photo without the filter, the bars, the effects, the preset, the
colour mixer, the colour grading, the black and white mix, Point
Colour, the straighten, the retouch and the text for as long as you
hold the button. When you let go, the edited photo comes back. It is only for looking: the post goes
out with the edit.

"Reset" puts the photo back as it was: turn, mirror, straighten, filter,
zoom, bars, effects, preset, colour mixer, colour grading, black and
white mix, Point Colour, text and retouch.


Frame the photo in the preview
------------------------------
- Zoom: move the bar under the Filter list, from 1x to 3x.
- Move: drag the photo in the preview with the mouse to choose the part
  you want.
- Fit: press "Fit", or double-click the photo, to center it again and
  take the zoom out.


The preview photo stays fixed
-----------------------------
The photo of the preview stays at the top of the right column. The
controls below it, in the "EDIT PHOTO" block, scroll with their own
bar or with the mouse wheel over them. So you can move the bars of "Adjust & effects" and see the
photo at the same time. If the window is low, the photo gets
smaller and leaves room for the controls.

LightSeeAI follows the Windows display scale (125 %, 150 %): the text and
the controls stay sharp, and the window and "Big preview" fit the screen.


Adjust & effects (panel)
------------------------
Press "Adjust & effects" under "Save style" to open the panel. Press it
again to close it. "Big preview", next to it, opens the same panel in a
separate window: the photo shows big on the left (up to 900 px wide)
and the bars on the right. Move the bars there and the photo changes at
once; the small preview of the main window stays the same. The window
follows the photo you choose in the list, and "Before / After", Undo,
Redo, colours, "Apply to all" and the styles work the same. At the
top of the panel there are "Undo", "Redo", "Before / After",
"Reset" and "Apply to all" buttons, so you do not need to go back
to the main window while you edit. Close it with the X: the photo
keeps its changes.

Under the Style and "Default for new photos" boxes, the main window has
"Copy adjustments" and "Paste adjustments". "Big preview" has the same
two buttons at the top, next to "Apply to all".


Zoom at 100 % in "Big preview"
--------------------------------
Double-click the photo in "Big preview", or press "100%" under it, to
see the real pixels at 100 %. The photo shows at its real size and you
can drag it with the mouse to move around it. The line under the photo
says "100% · drag to move". Press "Fit", or double-click the photo
again, to see the whole photo again. When you choose another photo, the
100 % view starts again from the centre.


Scroll the controls in "Big preview"
-------------------------------------
Put the mouse over the controls on the right of "Big preview" and turn
the wheel to go up or down. You can also drag the thin bar at the right
of the controls. All the effects and the local retouch are in the panel.

Histogram: under the preset controls there is a small graph of the light
and the colours of the edited photo, without the border or the signature.
The line under it warns when lights or shadows are clipped, for example
"Lights clipped: 2.0%", so you can move the bars to bring them back. It
changes with the photo and with your edits.

- Straighten: from -15 to +15 degrees. The app turns the photo a little
  and trims the corners.
- Perspective: from -100 to 100. Corrects tilted lines: a positive
  value makes the top wider; a negative value makes the bottom wider.
- Aspect ratio: Original, 1:1, 4:5, 5:4, 16:9 or 9:16. With a border,
  the frame takes that shape and the background fills the empty space;
  without a border, the photo is cropped to that shape. Each photo
  keeps its own ratio.
- Auto light: one press looks at the histogram and moves Brightness
  and Contrast to stretch the lights and the shadows and centre the
  light.
- Exposure, Brightness, Contrast, Highlights, Whites, Shadows, Blacks,
  Saturation, Vibrance, Temperature, Tint, Hue, Texture, Sharpness,
  Focus mask, Clarity, Dehaze, Colour noise, Noise reduction: from
  -100 to 100. 0 leaves the photo as it was. Exposure works in steps of
  light: +50 doubles the light of the photo and -50 takes half of it.
  Highlights lowers or raises the very light zones; Whites moves the
  very lightest zones clearly and leaves the dark zones almost equal;
  Blacks lifts the blacks (matte look) or deepens them; Highlights,
  Whites, Shadows and Blacks work on a smooth base of the photo, so they
  do not make halos at the edges; Vibrance raises
  the muted colours and takes care of the skin tones (it works in
  OkLCh, a colour space where colour changes look even in the whole
  photo); Tint moves the colour between green and magenta; Hue turns all the colours round the
  colour wheel; Texture gives force to the fine detail; Focus mask
  sharpens only the edges and the detail and leaves the flat zones out;
  Clarity gives force to textures; Dehaze takes away the grey veil of
  foggy or low-light photos (a negative value adds haze); Colour noise
  (0 to 100) softens the colour specks and keeps the light; Noise
  reduction (0 to 100) softens the grain of noisy photos and keeps the
  edges; in both, the change grows with the bar and looks the same in the
  preview and in the post. Focus mask, Colour noise and Noise reduction
  go from 0 to 100 and ignore negative values.
- White balance: press "Pick grey on the photo" under the list, then
  click a grey or neutral part of the photo in the preview or in "Big
  preview". The app moves Temperature and Tint to make that part
  neutral. Press the button again to turn the eyedropper off.
- Vignette, Grain, Glow, Light leak, Split tone, Tilt-shift,
  Chromatic, Soft focus, Duotone, Dust & scratches, Color pop, Prism,
  VHS: from 0 to 100. Light leak puts a
  light in the top right corner; Split tone tints the shadows and the
  lights with the colours of the "Shadows" and "Lights" buttons under
  its bar (blue and orange at first); Tilt-shift blurs the top and
  the bottom and keeps the centre sharp; Chromatic separates the red
  and blue channels at the edges; Soft focus mixes a blurred bright
  copy; Duotone turns the photo into the two colours of the "Dark"
  and "Light" buttons under its bar (blue and cream at first);
  Dust & scratches
  adds soft dust specks, short fibres and fine scratched lines of an old
  photo; the amount grows with the bar and looks the same in the preview
  and in the post; Color pop keeps only the
  colour of the "Keep" button (red at first) and turns the rest to
  black and white; Prism covers the whole photo with diagonal bands of
  rainbow light; VHS adds sweep lines, colour fringes and noise, like
  an old video.
  Under the bar of Light leak, Split tone, Duotone and Color pop there
  are colour buttons (Shadows, Lights, Dark, Light, Keep and Colour).
  Press a button to choose your own colour with the Windows colour
  window. Each photo keeps its colours, and they go with "Apply to all"
  and the styles.
- Local retouch: "Bokeh" (from 0 to 100) blurs the background around
  the centre and keeps the centre sharp, like a portrait lens.
  "Smooth skin" softens skin tones and keeps the edges. Both work on
  your PC, without internet: they use photo filters, not a neural
  network. "Bokeh" works best when the subject is in the centre of
  the photo.

Double-click any bar in the panel to send it back to 0. Double-click
"Intensity", in PRESETS, to go back to 100 %.


Presets (ready looks)
---------------------
At the top of "Adjust & effects" there is a PRESETS block with 24 ready
looks: Warm Glow, Teal & Orange, Faded Matte, Soft Skin, Bright & Airy,
High Contrast B&W and more. They are in six groups: Colour, Film, B&W,
Landscape, Portrait and Style.

- "Preset": choose a look. "None" leaves the photo as it was.
- "Group": show all the looks ("All groups"), only your favourites
  ("Favourites"), or the looks of one group.
- "★ Favourite": tick the box to put the look you chose in
  "Favourites". The app remembers your favourites in "datos/ajustes.json".
- "Intensity": from 0 to 200 %, 100 % at first. 0 % turns the look off;
  200 % makes it twice as strong. Double-click the bar to go back to
  100 %.

A preset does not change your bars. It adds its own light, colour and
effects on top of them, and some B&W looks also set the filter ("B&W" or
"Noir") and the black and white mix. Each photo keeps its own preset.
"Reset" turns the preset off, and "Before / After" (or holding B) shows
the photo without it.


Colour mixer, grading and Point Colour
--------------------------------------
Under the effects there are four blocks:

- COLOUR MIXER: choose one of the 8 colours (Red, Orange, Yellow, Green,
  Aqua, Blue, Purple, Magenta) and move "Hue", "Saturation" and
  "Luminance" (-100 to 100) to change only that colour in the photo.
- COLOUR GRADING: "Shadows", "Midtones" and "Highlights". Press the
  colour square of a zone to choose its colour (blue in the shadows,
  grey in the midtones and orange in the lights at first) and move its
  bar (0 to 100) to set how strong the tint is. Each photo keeps its
  colours.
- BLACK & WHITE MIX: "Red channel" and "Blue channel" (-100 to 100)
  make reds and blues come out lighter or darker in black and white.
  It only works with the "B&W" or "Noir" filter.
- POINT COLOUR: press "Pick on the photo" and click the colour you want
  to change in the photo, in the preview or in "Big preview". Or press
  the "Colour" button ("None" at first) and choose the colour with the
  Windows colour window. Then move "Hue", "Saturation", "Luminance"
  (-100 to 100) and "Range" (0 to 100, 40 at first): Range says how
  many close colours change too. Point Colour works in OkLCh, a colour
  space where the change of colour and light looks even: Hue turns the
  colour, Saturation raises or lowers how strong it is and Luminance
  changes its light.

Press the eyedropper button again to turn it off. Double-click any of
these bars to send it back to 0. Each photo keeps its own mixer,
grading, black and white mix and Point Colour.


Copy the adjustments of a photo
-------------------------------
"Copy adjustments" and "Paste adjustments" are in the main window, under
the style buttons ("Default for new photos"), and at the top of "Big
preview", next to "Apply to all".

1. Choose the photo with the adjustments you like and press "Copy
   adjustments".
2. Choose another photo and press "Paste adjustments".

The paste copies the filter, the zoom, the aspect ratio, the light and
colour bars, the effects, the preset and its intensity, the colour
mixer, the colour grading, the black and white mix and Point Colour.
The turn, mirror, straighten, perspective, bokeh and smooth skin of
each photo stay as they are. "Undo" brings the photo back.


Undo, Redo, Apply to all and styles
-----------------------------------
- "Undo" and "Redo", under the Zoom bar, go back and forward in the
  whole look: the edit of each photo, the border and the frame, the
  signature, the styles and "Apply to all". One "Undo" after "Apply to
  all" or after a style brings every photo, the frame and the signature
  back.
- "Apply to all" copies the look of the photo you see (filter, zoom,
  bars, effects and aspect ratio) to every photo in the list in one
  step. Each photo keeps its own turn, mirror, straighten, perspective
  and retouch.
- "Save style" saves the look of the photo with a name, in
  "datos/estilos.json". It keeps the edit (filter, zoom, bars, effects,
  colours, preset, colour mixer, colour grading, black and white mix,
  Point Colour and aspect ratio), the frame (white border, thickness and
  Polaroid style), the border colour, the background and the signature
  (text or image, position, size, font and opacity). Choose it in the
  "Style" list to give the same look to another photo: it changes the
  edit of the photo and the border and signature controls, which are
  shared by all the photos in the list.
- "Rename" changes the name of the style chosen in the "Style" list.
  "Delete" removes it.
- "Default for new photos": choose a style in the "Style" list and tick
  the box. Every photo you add after that, also from the watched folder,
  gets that style. Uncheck the box to add new photos with no style.
- A style saved by an older version only has the edit: it changes the
  edit and leaves the frame and the signature as they are.


Keyboard shortcuts
------------------
In the main window and in "Big preview":
- Ctrl+Z: Undo.
- Ctrl+Y: Redo.
- Left arrow: show the previous photo of the list.
- Right arrow: show the next photo of the list.
- B, held down: show the original photo, like "Before / After". When you
  let go of B, the edited photo comes back.

When the cursor is in a text box (the post text, the signature, the
password), Ctrl+Z, Ctrl+Y and the letters are for the text, and the
arrows on a slider move the slider.


Several photos, one by one
--------------------------
Choose "One photo per post" and set the pause, from 1 to 60 minutes. The
app posts each photo as a separate profile post:

1. It uploads the first photo.
2. It waits the pause you chose. The status line shows the time left.
3. It uploads the next one, and so on.

At the end, the app tells you how many photos were posted.

- If one photo fails, the app goes on with the next one and writes it in
  "Activity".
- The "Stop" button stops the batch. The photo already posted stays, and
  the rest are not posted.
- With a short pause, Instagram can block the account. For long batches,
  use 5 minutes or more.
- The post text is the same for all the photos in the batch.
- With one photo there is no pause: it goes to the profile.


White border and signature (block 4)
-------------------------------------
- White border: with the box checked, the app makes the photo square (1:1)
  and fills the empty sides with white. The box is checked by default. If
  you uncheck it, the app crops the center of the photo to the profile size
  (between 4:5 and 1.91:1).
- Signature: check "Signature on every photo" and type the text. Choose the
  corner in "Position": bottom or top, right or left. The signature is white
  with a black edge, so you can read it on the photo.
- Signature size: the app always starts with Small. You can choose Normal
  or Large.
- Signature font: Segoe UI, Arial, Georgia, Times New Roman, Impact,
  Consolas or Cursive.
- Opacity: move the bar from 20% to 100%. With less opacity, the signature
  looks softer.
- Border colour: choose White, Black, Cream or Grey, or "Custom…" to
  pick any colour. The app remembers it for the next time.
- Frame: move the bar from 0% to 100% to make the border thicker.
- Polaroid style: tick it to add more space below the photo, as a
  Polaroid.
- Background: "Border colour" for a plain frame, "Blurred photo" to fill
  the frame with a blurred copy of the photo, or "Photo colour" to fill
  it with the colour of the photo.
- Use my own image as signature: tick the box under the signature text
  and press "Upload image…" to choose a picture (PNG, JPG, WebP or
  BMP). The app puts your image in the corner you chose instead of the
  text. Position, Size and Opacity work the same for the image.
- The preview shows the border and the signature before you publish.
- The app remembers these options, the font, the opacity and the signature
  text for the next time. The size starts at Small every time.
- It also remembers the target, the pause, and the size and position of the
  window. If the saved window is off the screen, the app centers it again.


If the network fails or Instagram asks to wait
----------------------------------------------
The box "Retry if the network fails or Instagram asks to wait" is checked
by default. With it, the app does this by itself:

- If the connection fails: it waits 20 seconds and tries again. Then it
  waits 1 minute, then 2 minutes. That is 3 retries after the first try.
- If Instagram asks to wait: it waits 5 minutes and tries again. Then it
  waits 15 minutes. That is 2 retries after the first try.

In "Activity" you see each try and the time left. The text and the photos
are not lost: if everything fails, press "Publish" again.

The "Stop" button also stops the retry wait.


Lightroom Classic (one click)
-----------------------------
The file "LightSeeAI-Lightroom.zip" in the release has an export plugin and
its steps in "INSTALL_LIGHTROOM.txt". When Lightroom finishes exporting, the
plugin opens the app with those photos loaded. You can also use the folder
"integracion_lightroom" of the project.

Install it once:

1. Copy the folder "PublicarEnInstagram.lrplugin" to a fixed place, for
   example C:\Users\YourName\Documents. Do not move it later.
2. In Lightroom Classic: File > Plug-in Manager > Add. Choose the file
   "Info.lua" in that folder and press Open. Then press Done.
3. The first time you export, if the plugin does not find the app, it asks
   you to choose "LightSeeAI.exe". It saves the path for next time.

Use it:

1. Select the photos and open File > Export.
2. Format JPEG. Quality 85 or more.
3. At the bottom, in "After Export", choose
   "Publish to Instagram: open the app".
4. Press Export. The app opens with the photos.

If you move the .exe, delete the old path in "ruta_app.txt" (inside the
plugin folder) and the plugin asks for the app again.

The full steps and the fixes are in "INSTALL_LIGHTROOM.txt".


Open the app with photos already chosen
---------------------------------------
From a terminal:

    "LightSeeAI.exe" "C:\photos\one.jpg" "C:\photos\two.jpg"


Update LightSeeAI
---------------
When there is a newer version on GitHub, the version at the top of the
window changes (for example "v2.4 → 2.5") and a button "Update to 2.5"
appears next to it. Press the button and confirm: the app downloads the
installer, checks its SHA256 against the hash published in the release,
saves a backup of "datos" in the folder "copias", closes, installs the new
version in the same folder and opens again. If
the hash does not match, the app deletes the file and does not install it.
If the release does not publish the hash, the app does not download the
installer: it opens the release page so you can download it yourself. If
the installer is an older one, it opens its window: press "Install". Your
photos, texts and settings stay in the "datos" folder.

Without a window (for scripts), these commands work the same:

    "LightSeeAI Setup.exe" --quiet
    "LightSeeAI Setup.exe" --update --dest "C:\Users\you\AppData\Local\Programs\LightSeeAI"
    "Uninstall LightSeeAI.exe" --uninstall --quiet

Add "--no-desktop" to skip the Desktop shortcut, and "--dest <folder>" to
install in another folder. Add "--remove-data" to the quiet uninstall to
delete the saved data too; without it, the "datos" folder stays.


One copy at a time
------------------
You can open only one copy of the app. If you open a second one, the open
window comes to the front, and the second copy closes. This works also when
the open window is minimized or in the tray. Two copies would watch the same
folder and could post the same photo twice.

In the tray, LightSeeAI first adds its icon. If the icon cannot be added, the
window stays open.

If you use the Lightroom plugin while the app is open, the second copy gives
its photos to the open window. The app adds them to the list and says so in
"Activity".

The rule holds while the app runs. If the app closes or crashes, you can open
it again with no problem.


Notes
-----
- With "Carousel", several photos are posted together as an album. With
  "One photo per post", they are posted apart. Stories get only the first
  photo.
- Photos are fitted to the Instagram size by themselves. With the white
  border checked, the photo is never cut.
- The app uses instagrapi, a library that is not official from Instagram.
  If you post many photos very fast, Instagram can block the account for a
  few minutes. The app tells you when that happens.
- Never share the "datos" folder: it keeps your session and, if you ask for
  it, your saved password.
- You can copy the .exe to another folder or to a USB stick. The "datos"
  folder is created where the .exe is.


My texts
--------
"My texts", at the top right of block 3, keeps the texts that you use many
times:

- "Save text", at the top right of block 3, keeps the text of the box with a
  name you choose, without opening the window. "Save this text", in the
  window, does the same.
- Choose a text in the list and press "Insert": it goes to the box.
- "Delete" removes the text of the list.

If a photo has no text of its own, the app uses the text of the box.


A text for each photo
---------------------
"Text for each photo", at the top right of block 3, opens a window with a
box for every photo in the list. It works with "One photo per post": each
photo goes out with its own text. A photo with an empty box uses the text of
the main box.

The app keeps these texts when you close it, with the photos of the list.


Continue later
--------------
When you close the app, it keeps your work for the next time:

- The text of the box and the photos of the list.
- The text of each photo, if you wrote them.

Open the app again and the text and the photos are there. "Activity" says
"Draft from last time". A photo that is no longer in its folder is not added.

If you close the app while a batch is publishing or waiting for a pause, the
app asks first: "The app is still working... Close the app?" If you say no,
nothing happens. If you say yes, the work stops, the photos that are left stay
in the draft, and the post that was going may stay half done.

To start with an empty window next time, remove the photos, clear the text
and close the app.


Shortcuts
---------
- Ctrl+P: publish.
- Ctrl+O: add photos.
- Delete: remove the photos you chose, when the photo list has the focus.


Small screens
-------------
The left column has a bar on the right. Drag it to see the blocks that do not
fit when the window is short, for example on a laptop.


Backup and Restore
------------------
"Backup" saves the folder "datos" in a .zip file that you choose. The file
has your account, the session, the hashtag list, the texts and the history of
posted photos. It also has the password file: keep the file private.

LightSeeAI also makes automatic backups of "datos" in the folder "copias",
next to "datos". It makes one before each update and one every week. It
keeps the last 3 and deletes the older ones. The files have the same format
as "Backup", so "Restore" can put them back. Automatic backups do not include
the local AI model, the logs or the password file, so they are small. After
making a copy, the app opens the .zip to check that it works. The backup runs
in the background, so the window does not freeze while it works. "Activity"
says "Automatic backup saved: ..." when a backup is made. If the backup
before an update fails, the update does not run.

"Restore" shows the automatic backups with their date and size. You can also
choose another .zip file. Before it restores, LightSeeAI saves a backup of the
current "datos" folder in "copias", so the restore can be undone. It replaces
what you have now, and it asks first. Close the app and open it again after a
restore. Backups contain your session: keep them private.

In the same window you can choose an extra folder for the automatic backups,
for example a folder that your cloud app copies to another computer, with
"Choose folder...". After each automatic backup, LightSeeAI copies the .zip to
that folder too and keeps the last 3 copies there. "Activity" says
"Automatic backup copied to: ..." when it works. If the copy to the extra
folder fails, the backup in "copias" is still saved and "Activity" shows a
warning. "No extra folder" turns it off. The extra folder must be outside
"datos" and "copias".


Activity in a file
------------------
Everything in "Activity" also goes to "datos/actividad.txt", with the date
and the time. When the file is larger than 1 MB, the app moves it to
"actividad.old.txt" and starts a new one. This helps when a post fails and
you want to know why.

If something fails inside the app, LightSeeAI also saves the date, the version,
the Python version and the details of the failure in "datos/error.log", and
shows a short message. When the file is larger than 200 KB, the app moves it
to "error.old.log" and starts a new one. If the app cannot open at all, it
shows a message with the path of the file and closes.


On the phone (Android)
----------------------
An Android version with the same idea exists separately from this app: pick
photos, white border, signature, text, and a share to Instagram for each photo.
Instagram does not let another app publish by itself on Android, so the Android
app opens the share window with the photo and the text, and you press
"Publish" in Instagram.


Files
-----
LightSeeAI Setup.exe    The installer. It copies the program to your user
                        folder, makes the shortcuts and removes it.
LightSeeAI.exe          The program, to use it without installing.
README.txt              These instructions.
LICENSE                 The MIT license of the project.
logo.png                The logo of the app, with the name LightSeeAI.
icono.ico               The icon of the app, in Windows.
datos/                  Saved user, session, posted photos, hashtags, texts
                        and the activity log. Created when you use it.
integracion_lightroom/  The Lightroom Classic plugin and its steps.
publicar_instagram.py   The source code (not needed to use the app).
motor_edicion.py        The photo editing engine (not needed to use the app).
iniciar.bat             Opens the source code. Needs Python.
requirements.txt        Libraries for the source code, with fixed versions.
requirements-build.txt  The same libraries and PyInstaller, to build the .exe.
humo_release.ps1        Smoke test of an installer before publishing it.
PRUEBA_RELEASE.md       Steps to check an installer before publishing it.


License
-------
LightSeeAI is free and open software, under the MIT license. You can read it in
"LICENSE". You can use it, copy it, change it and sell it, also in your own
projects. Keep the copyright notice and the license text.
