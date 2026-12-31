Navigator Bridge for FH6 v1.0.0
===============================
Release date: 2026-12-25

Navigator Bridge for FH6 v1.0.0 shares the version number with Livery
Organizer for FH6 and Livery Viewer for FH6 (the three tools have shared one
version number since v0.5.0; the release before v0.5.0 was v0.0.28). Use it
with Livery Viewer for FH6 of the same version.

Since v1.0.0, Bridge can send key input without bringing FH6 to the front (the
default), so the cursor moves even when FH6 is behind other windows. No key is
sent while FH6 is minimized. You can still choose to bring FH6 to the front under
"How to send keys" in the Bridge window. Since v0.9.0, "Move from the current position" (optional, off by default) moves from
the current position read on the screen without reopening My Designs (see
below). Since v0.8.2, "Check all My Designs" goes through My
Designs in FH6 from #1 to the end. Since v0.8.0, Bridge watches
the FH6 screen, waits after RET until the selection frame appears, and checks
and fixes the position after a move.

Bridge shares the language and theme (Follow system / Light / Dark) settings
with Livery Organizer for FH6 and Livery Viewer for FH6, and lets you switch the
UI language (Japanese / English) and theme (since v0.5.0). A language change
takes effect immediately (during a move, when the move finishes; since v0.8.0).
For new installs, the default Wait after RET is
1000 ms (since v0.5.0; it was 800 ms). FH6 window targeting (the exact
"Forza Horizon 6" title, the forzahorizon6.exe owning process, and revalidation
immediately before every normal movement key) is unchanged from v0.0.28.

This document describes the current behavior and usage of the optional Bridge.


■ What Navigator Bridge for FH6 does

Navigator Bridge for FH6 is an optional companion tool for Livery Organizer for
FH6. It moves the cursor in FH6's My Designs screen to a paint position selected
in Organizer.

Organizer may display a position such as:

  #603 / #302U

#603 is the current real-slot sequence number.
#302U is column 302, upper row (U), in FH6 My Designs.

When you select the position and press F or choose Move to Selected Design in
FH6, Organizer passes the target position, current final real-slot number, and
navigation timing settings to Navigator Bridge.

Bridge calculates how many cursor inputs are required from #001U. It compares
the normal route to the right with the route that wraps from the first column to
the final column by pressing Left, and uses the route with fewer horizontal key
inputs. If the target is D (lower row), one Down input is sent after horizontal
movement.

For example, if the final real slot is #827 (final column #414U) and Organizer
selects #603 / #302U, moving right from #001U would require 301 Right inputs,
while using the left wrap requires 113 Left inputs. Bridge chooses the shorter
113-Left plan.

Bridge then finds a unique window whose title exactly matches "Forza Horizon 6"
and whose owning process is forzahorizon6.exe, and sends the planned cursor keys
to that window at the configured intervals. Before each normal movement key, the
same HWND is revalidated.

There are two ways to send keys. Choose one under "How to send keys" in the
Bridge window (saved in the shared settings).
  - Send without bringing FH6 to the front (default)
      Bridge sends key input to the FH6 window with PostMessage. FH6 keeps
      working even behind other windows. No key is sent while FH6 is
      minimized.
  - Bring FH6 to the front and send (fallback)
      Bridge brings FH6 to the foreground and sends keys with the standard
      Windows input API (SendInput). Use this if the default does not work.

In short:

  Select #603 / #302U in Organizer
       ↓
  Organizer passes target / final real slot / timing settings
       ↓
  Bridge calculates the cursor route from #001U
       ↓
  Bridge finds the one window that passes the title + process checks
       ↓
  Without bringing to the front: Bridge checks that FH6 is not minimized
  Bringing to the front: Bridge brings FH6 to the foreground, waits (After
  switching to FH6), then verifies the title and process of the foreground
  FH6 window
       ↓
  Bridge sends fixed Left / Right / Down cursor inputs
  (rechecking immediately before each key)
       ↓
  The cursor moves toward the requested paint position

Navigator Bridge is optional. Organizer's listing, search, organization, CSV,
and Excel features work without it.


■ Finding a downloaded paint and using Load Design

Bridge is useful not only when deleting/organizing unwanted paints, but also when
you want to find a previously downloaded paint and apply it to the car you are
currently driving.

FH6 My Designs normally shows only limited information for each paint, such as
thumbnail, title, creator, and upload date. As the number of downloaded paints
grows, finding one item only through the FH6 screen can become time-consuming.

Organizer can search/filter/sort by vehicle, manufacturer, year, creator, title,
and other information. Find the target in Organizer first, choose its
#real-slot / #columnU-or-D position, and send the target to Bridge. After Bridge
moves the FH6 cursor to that position, use FH6's Load Design action yourself.

Bridge does not perform Load Design, selection, or confirmation.


■ Organizing My Designs with Deleted in FH6 (temporary)

When you actually delete a paint in FH6, later My Designs slots shift forward.
Organizer does not read the deletion result back from the game automatically.

After deleting a paint in FH6, mark the corresponding Organizer card as Deleted
in FH6 (temporary). Organizer temporarily excludes the card and recalculates the
remaining #real-slot / #columnU-or-D positions. The recalculated positions are
then used by later Bridge moves.

Typical workflow:

  1. Find an item to review in Organizer.
  2. Select #603 / #302U (example) and run the Bridge move.
  3. Bridge moves the FH6 My Designs cursor to the target.
  4. Review the paint in FH6 and delete it yourself if desired.
  5. Mark the same item Deleted in FH6 (temporary) in Organizer.
  6. Organizer recalculates the remaining positions.
  7. Select the next item and repeat.

Bridge never deletes the paint. Final review, deletion, and confirmation happen
in FH6 and remain user actions.


■ Important: the screen check, and no reading of game internals

Navigator Bridge does not read the game's internal (in-memory) paint position or
cursor position.

It calculates a fixed input sequence from the Organizer target and sends that
sequence at configured intervals (with the optional "Move from the current
position" on, it calculates from the current position read on the screen; see
"Move from the current position" below).

To make moves accurate, while the two "Screen check" options in the Bridge
window are on (both are on by default), Bridge captures only the leftmost column
of My Designs in the FH6 window (around the yellow selection frame).

  - Screen check: after RET, wait for the selection frame
    After "Return to #001U" reopens My Designs, Bridge waits until the selection
    frame appears and settles on #001U instead of waiting a fixed time. If it
    does not appear within 5 seconds, Bridge stops without sending movement keys.

  - Screen check: confirm and fix the position after moving (up to 2 times)
    After moving, Bridge reads the title, creator, and date in the selection
    frame and compares them with the target design. If they differ, it resends
    Left / Right / Down for the difference. If the position still does not match
    after two attempts, Bridge stops and notifies you with a window and a sound.
    With "Move from the current position" off, it cannot go from the lower row
    back to the upper row (the Up key is not sent), so it also stops in that
    case. With it on, Bridge sends Up only when the frame is read on the lower
    row, and may also use the wraps between column #001 and the last column.

Text is read with the recognition built into Windows, called through Windows
PowerShell. The languages it can read are the ones installed in Windows
(language packs under "Language & region"). Captured images are placed in
Bridge's data folder temporarily and deleted after reading. They are not sent
anywhere. The titles, creators, and dates to compare against are read from the
save data folder set in Organizer (read only). If that folder is not known, for
example because no report has been created in Organizer yet, the position is
not checked.

If the screen cannot be captured (for example exclusive full screen), the
selection frame is not found, or the text cannot be read, Bridge falls back to
only sending keys at the configured intervals (the wait after RET becomes the
longer of the configured value and 1.5 seconds).

For FH6 window safety, Bridge accepts only a window whose title, after trimming
outer spaces, exactly matches:

  Forza Horizon 6

and whose owning process image is:

  forzahorizon6.exe

Examples that are rejected include browsers, GitHub pages, Organizer/Bridge
windows whose titles merely contain the game name, and a different process even
if its window title has been changed to exactly "Forza Horizon 6". If more than
one window passes both identity checks, Bridge stops instead of choosing one.

Before each normal movement key, Bridge verifies that the same target HWND
still has the exact title and is still owned by the FH6 process, and also that
it is still foreground (when bringing FH6 to the front) or not minimized (when
sending without bringing it to the front). If any check fails, the next movement
key is not sent.

When the screen check is off, or the screen cannot be read, dropped key input,
unexpected screen state, system load, frame-rate changes, or window-switch delay
can cause the resulting cursor position to differ from the target. Increase the
key interval or waits if necessary and confirm the final position yourself.
When sending without bringing FH6 to the front, the time a key is held down (30 ms)
is part of the key interval. To avoid dropped keys, each key stays released for at
least 30 ms, so the default 50 ms sends a key about every 60 ms.


■ Recording creator names seen on the screen (Link Creator Names candidates)

The creator on an FH6 tile is the current online gamertag. The save data keeps
the name from the time of download. When "confirm and fix the position after
moving" reads a creator on the tile that differs from the save-data name,
Bridge counts "save-data name -> screen name" in this file (the same folder as
the navigation settings):

  %APPDATA%\Livery-Organizer-for-FH6\navigator-bridge-creator-sightings.json

To keep misread text out of the candidates, Bridge does not count:
  - readings where the title line was not read clearly (the creator line is unknown)
  - text that is not shaped like a gamertag (letters, digits and spaces)
  - names that equal or closely match the save-data name after folding easily
    confused characters (I and 1, O and 0, rn and m, and so on)
Link Creator Names in the Organizer offers only pairs read at least twice as
candidates. It never links them automatically.


■ Check all My Designs

"Check all My Designs" in the Bridge window (or from "Link Creator Names" in
Organizer) goes through My Designs in FH6 from #1 to the end and reads the
title, creator, and date of eight liveries per screen (about 2-3 minutes for
1,000 liveries). Open the My Designs screen in FH6 first.
  - It reports whether the order matches the save data (shifts or gaps) and
    which creators changed their name.
  - The name pairs appear as candidates in Organizer's "Link Creator Names" (they
    are never linked automatically).
  - It only sends Left and Right, plus the fixed ESC and RET that return to #1
    at the start.
  - If it is stopped partway, the next run starts again from #1.


■ Moving in My Vinyl Groups (from Livery Viewer for FH6)

Press "Move in FH6" (or the F key) in the Vinyl Groups tool of Livery Viewer
for FH6 to move to the selected vinyl group in FH6's My Vinyl Groups screen.
Open My Vinyl Groups in FH6 first and select any group.

  - The order is read from the vinyl groups (LayerGroup_*) in the save data,
    by the ID in the folder name (read only).
  - After moving, Bridge reads the title in the selection frame and compares it
    with the target (up to two resends, as in My Designs).
  - The screen-reading values for My Vinyl Groups (frame position, title band,
    frame color) have not yet been tuned against the real game. Unlike My
    Designs, Bridge therefore stops without sending keys when:
      - it cannot find the selection frame on the screen (no key is sent)
      - "confirm and fix the position after moving" is off (no key is sent)
      - it cannot confirm the position after moving (window and sound alert)
  - The keys are the same as for My Designs (Left, Right, Down, and the fixed
    ESC / RET).


■ Starting position #001U

Normal movement calculations use #001U as the starting point.

Return to #001U OFF:
Before running a move, make sure the FH6 My Designs cursor is at #001U, such as
immediately after opening the screen.

Return to #001U ON:
Before normal movement, Bridge sends one fixed Esc followed by one fixed Return
to reopen My Designs and make the starting point easier to align.

With "Screen check: after RET, wait for the selection frame" on, Bridge waits
after RET until the selection frame appears on #001U. When it is off, or the
screen cannot be read, the reset is a fixed input sequence with the configured
waits.


■ Move from the current position (optional, off by default)

With "Move from the current position (do not reopen My Designs)" on in the
Bridge window, Bridge does not reopen My Designs for every move and moves from
the current position instead. It is available only while "Screen check: confirm
and fix the position after moving" is on (otherwise it cannot be selected).

  1. Before moving, Bridge reads the title, creator, and date in the selection
     frame (leftmost column) and finds the current position in the save-data
     order.
  2. It sends only the difference to the target.
     - It picks the fewest keys among four ways: Right, Left, Right with the
       wrap (last column -> column #001), and Left with the wrap (column #001 ->
       last column). After a wrap it adds "Extra wait after left wrap" (also
       for the right wrap).
     - It sends Up once only to move from the lower row to the upper row (only
       when the frame is read on the lower row).
     - Wraps always go along the upper row (from the lower row the order is
       Up -> wrap -> Down, two more keys), because wrapping on the lower row has
       not been confirmed in the real game yet. Example: with 999 designs, #498D
       to #002D is Up, Right x4 (wrapping from the last column to #001), Down.
  3. After arriving, it confirms and fixes the position as before (up to twice).

When Bridge cannot confirm that the FH6 screen is My Designs, it stops without
sending any key, including the reopening Esc -> Return, and tells you why with a
window and a sound (Esc -> Return on another screen would do something else):
  - the selection frame cannot be found (another screen is open, the screen
    cannot be captured, and so on);
  - text is read in the selection frame but it has no date (every design in My
    Designs shows a date);
  - the save data folder is not known.
In the following cases, Bridge gives up moving in place and goes back to the usual
route (reopen and move from #001U when "Return to #001U" is on; otherwise assume
the cursor is at #001U):
  - designs with the same title and date (re-downloaded copies and so on) are
    next to each other, so the current position cannot be narrowed to one;
  - the target is not in the save data;
  - the selection frame is there, but its title and date do not match any design
    in the save data after trying again (three times in total);
  - the FH6 screen does not change after the first key (Left / Right is sent once
    more). Right after a design is deleted, FH6 may ignore keys even though the
    selection frame is shown.
When "Return to #001U" is off, Bridge does not count from #001U in the last two
cases. It stops and tells you with a window and a sound.
When bringing FH6 to the front, no key is sent if FH6 is not the foreground
window, as before. When sending without bringing it to the front, no key is
sent if FH6 is minimized.

When the next move arrives from Organizer while Bridge is moving, Bridge runs it
right after the current one. It then uses the position confirmed at the end of
the previous move as the current position and skips reading it again (only when
the row of the selection frame agrees; the check after arriving is still done).

The completion message tells which route was used ("Moved from the current
position (from #xx)" or "Reopened and moved from #001U (not moved from the
current position: ...)"). Moves from Organizer (no window) record
route=inplace / reopen / origin in the diagnostic log (the IPC / log folder
below).

The assumption is the same as for moves counted from #001U: the save-data order
must match the My Designs order in FH6 (mark designs deleted in FH6 as "Deleted
in FH6 (temporary)" in Organizer). Moves in My Vinyl Groups do not use this setting and
always reopen the screen and move from #1.


■ First-time Organizer integration

1. Start Navigator Bridge by itself.
2. Run Register integration once (or run "Register Both" in Organizer's
   "Integration…" window).
3. Open a report generated by Livery Organizer.
4. Click a #real-slot or #columnU/D number to select the FH6 move target.
5. Press F or click Move to Selected Design in FH6.
6. Bridge sends the calculated cursor sequence to FH6 (by default without
   bringing FH6 to the front).
7. Perform Load Design, review, deletion, or confirmation yourself in FH6.

Organizer/Bridge local integration uses:

  navigatorbridgeforfh6://

Your browser may ask for permission to open an external application. Review the
prompt before allowing it.

Bridge uses a single-instance design. If Bridge is already running, Organizer
passes the instruction to the existing instance instead of opening another
normal GUI window. When started by Organizer in Bridge mode, it normally runs
without showing the GUI.


■ Moving or renaming Bridge

The navigatorbridgeforfh6:// Windows registration stores Bridge's absolute path.

Register integration again if you:

- move Navigator-Bridge-for-FH6.exe (or navigator-bridge-for-fh6.py when
  running from source) to another folder;
- rename the Bridge file;
- switch between the EXE and running from source (Python);
- extract a newer release ZIP into a different folder and use it from there;
- registered Bridge with python\navigator-bridge-for-fh6-v028.py from the
  v0.4.62 release ZIP.

You do not need to remove the registration before moving it. After the
move/change, start the new Bridge and run Register integration again; the
registration is overwritten with the new absolute path.

If an EXE is replaced by a newer version at the same folder and filename, the
absolute path does not change and registration normally does not need to be
repeated.

Example: the v1.0.0 release ZIP (Livery-Organizer-for-FH6-v1.0.0.zip)
extracts into a folder named after the version
(Livery-Organizer-for-FH6-v1.0.0\), and Bridge is inside that folder.
The folder name changes with each version from v0.5.0 on, and release ZIPs up to
v0.4.62 did not have this folder, so Bridge's path changes even
if you extract the new ZIP to the same place as before. Start
Navigator-Bridge-for-FH6.exe in the new folder by itself and run Register
integration again.

Release ZIPs from v0.5.0 on do not include the Python version (python folder). If
you registered Bridge with python\navigator-bridge-for-fh6-v028.py from the
v0.4.62 release ZIP, start the EXE Bridge (Navigator-Bridge-for-FH6.exe) by
itself and run Register integration again.

The Bridge GUI displays the current execution type and registered integration
path so you can check whether re-registration is required.


■ Default navigation timing

Key interval                    50 ms
After switching to FH6         500 ms
Horizontal -> vertical         200 ms
Extra wait after left wrap     400 ms
Return to #001U                OFF
Wait after Esc                 500 ms
Wait after Return              1000 ms
Move from the current position OFF

PC/FH6 performance can require longer waits than the defaults.

Shared settings:
%APPDATA%\Livery-Organizer-for-FH6\navigator-bridge-settings.json


■ Fixed safety boundary

Normal FH6 position movement can send only these three cursor keys:

- Left
- Right
- Down

Only when "Move from the current position" is on and the FH6 selection frame is
read on the lower row, Bridge also sends Up to move from the lower row to the
upper row (at most once per move and once per resend). Moves counted from #001U
never send Up.

Only when Return to #001U is enabled, Bridge additionally sends this fixed
pre-movement sequence:

- Esc once
- Return once

Organizer and the external URI cannot specify arbitrary key codes, arbitrary key
names, or arbitrary key order (the "Move from the current position" setting
cannot be changed from the URI either). Up outside the case above, character
keys, function keys, and other keys are not available as movement commands.

Bridge selects a movement target only when:

1. its title, after trimming outer spaces, exactly matches "Forza Horizon 6";
2. its owning process image is forzahorizon6.exe; and
3. exactly one window satisfies both identity checks.

Before every Left / Right / Down / Up movement key, Bridge revalidates that the
same target HWND still passes the title + process checks, and that it is still
foreground (when bringing FH6 to the front) or not minimized (when sending
without bringing it to the front). If any check fails, the next movement key is
not sent. Even when sending without bringing FH6 to the front, keys go only to
the confirmed FH6 window, never to other windows.

Bridge uses the standard Windows input API. It does not modify game memory,
executable code, game files, or GameSave.

It is not intended to automate game progression, economy, rewards, rankings,
competition, deletion confirmation, or similar gameplay systems. Final review,
Load Design, selection, deletion, and confirmation remain user actions.


■ Unregistering / removing Bridge

Before permanently removing Navigator Bridge, start it by itself and use Remove
in the Livery Organizer for FH6 integration section to remove the
navigatorbridgeforfh6:// Windows registration.

Bridge IPC / log directory:
%LOCALAPPDATA%\Navigator-Bridge-for-FH6\

If you want to keep shared navigation settings, do not remove:
%APPDATA%\Livery-Organizer-for-FH6\navigator-bridge-settings.json


■ Unofficial tool

Navigator Bridge for FH6 is an unofficial, non-commercial fan-made operation
assistant. It is not affiliated with, endorsed by, sponsored by, or approved by
Microsoft, Xbox, Turn 10 Studios, Playground Games, or the Forza franchise.

Microsoft, Xbox, Forza, and related names, trademarks, and copyrighted material
belong to their respective owners. Users are responsible for reviewing applicable
rules, terms, and laws.

Reference: Xbox Game Content Usage Rules
https://www.xbox.com/en-US/developers/rules
