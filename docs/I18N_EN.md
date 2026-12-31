# Livery Organizer for FH6 Internationalization Policy

**Japanese / 日本語:** [I18N.md](I18N.md)

This document describes the localization architecture, documentation-language policy, and translation contribution rules used by Livery Organizer for FH6, Livery Viewer for FH6, and Navigator Bridge for FH6. Most sections describe Organizer; see [Livery Viewer for FH6 and Navigator Bridge for FH6](#livery-viewer-for-fh6-and-navigator-bridge-for-fh6) for the other two tools.

## Core rules

These rules apply to Organizer.

- Japanese (`ja`) is the fallback language.
- Japanese and English (`en`) are the minimum user-facing languages.
- Desktop GUI and CLI strings are obtained through `tr("key")` instead of embedding user-facing text directly in application logic.
- `src/organizer/locales/ja.py` and `src/organizer/locales/en.py` must contain matching translation-key sets.
- Format placeholders such as `{path}` and `{count}` must also match between languages.
- Unsupported or invalid language selections fall back to Japanese.
- Internationalization must not add external Python package dependencies (this is an Organizer rule; Livery Viewer for FH6 uses Pillow and other packages).

## Documentation languages

Japanese is the source and primary language for the project's main documentation. English is the common second documentation language.

- `README.md` is the primary GitHub README; `README_EN.md` is the English README.
- Normal release ZIPs contain both `README.txt` / `README_EN.txt` and `NAVIGATOR-BRIDGE-README.txt` / `NAVIGATOR-BRIDGE-README_EN.txt`.
- When Organizer runs from source, `i18n.py` and `locales/` in `src/organizer/` are required at runtime (the release EXE already includes them). Since v0.5.0, the release ZIP no longer includes the Python version (`python/` folder).
- `CHANGELOG.md` remains primarily Japanese. Separate changelogs are not maintained for every UI language.
- If additional UI languages are added later, the project does not plan to maintain a complete README, changelog, release notes, and Bridge guide for each language. Users who do not read Japanese should use the English documentation as the common reference.

## English translation feedback

Feedback about awkward wording, mistranslations, inconsistent terminology, or unclear English is welcome.

When possible, please propose the correction as a concrete change to:

- Organizer: `src/organizer/locales/en.py`
- Livery Viewer for FH6 settings window: the `I18N` table in `src/viewer/viewer_gui.py`
- Livery Viewer for FH6 preview window: `src/viewer/tools/livery-inspector/locales/en.js`
- Navigator Bridge for FH6: the `BRIDGE_EN` table in `src/navigator_bridge/navigator-bridge-for-fh6.py`

A pull request that changes the relevant locale entry is especially helpful because it makes the proposed wording and context easy to review.

Translation changes are not accepted solely on grammatical preference. Review may also check:

- whether the English matches the actual behavior and the Japanese source meaning;
- terminology consistency across the three tools;
- whether longer text affects buttons, dialogs, the generated HTML, or other layouts;
- translation-key and format-placeholder compatibility;
- existing localization and regression tests.

For these reasons, **reviewing and incorporating translation changes may take time**. Immediate incorporation of a reported translation change or pull request is not guaranteed.

## Language setting

- The Organizer GUI uses the language in the settings shared by the three tools (`ui.language` in `%APPDATA%\Livery-Organizer-for-FH6\desktop-suite-settings.json`) first. When you choose a language, Organizer saves it both there and as `language` in its own `settings.json` (`%APPDATA%\Livery-Organizer-for-FH6\settings.json`).
- If the shared settings are missing or unreadable (including running from source without `src/viewer/lo4fh6_desktop_suite`), Organizer uses `language` in `settings.json`.
- The CLI uses only `language` in `settings.json`; it does not read the shared settings.
- A language change in the main window takes effect immediately, without restarting. The main window's widgets are rebuilt in the new language; entered values, check boxes, and the log contents are kept. Open smaller windows (Quick Start Guide, Support Information, integration, Link creator names) are closed and reopened in the new language, and the window is resized to fit the rebuilt content.
- If the language is changed while a report is being created, the vehicle data update is being checked, or the integration is being registered/unregistered, only the setting is saved and the screen switches when that task finishes (so progress messages and the report language are not mixed).
- Navigator Bridge also rebuilds its window immediately. If the language is changed during a move to FH6, it switches when the move finishes. The Viewer settings window still switches immediately, and the other Viewer windows follow their own behavior.
- During development/testing, `FH6_ORGANIZER_LANG=en` can temporarily override the saved language (Organizer only).
- The environment-variable override does not rewrite the saved preference.
- Generated HTML and Excel reports use the Organizer language that is active when the report is generated.

## Livery Viewer for FH6 and Navigator Bridge for FH6

Since v0.5.0, Livery Viewer for FH6 and Navigator Bridge for FH6 are also available in Japanese and English. The three tools share the language and theme (Follow system / Light / Dark) through `ui.language` and `ui.theme` in `%APPDATA%\Livery-Organizer-for-FH6\desktop-suite-settings.json`. A theme change takes effect immediately in every tool.

| Tool / window | Strings | How the language is chosen | When a language change takes effect |
| --- | --- | --- | --- |
| Navigator Bridge | The `BRIDGE_EN` table in `src/navigator_bridge/navigator-bridge-for-fh6.py` (keyed by the Japanese text; text missing from the table stays Japanese) | Shared settings | Immediately (after the move finishes if a move is in progress) |
| Viewer settings window | The `I18N` table in `src/viewer/viewer_gui.py` | Shared settings | Immediately (also saved to the shared settings) |
| Viewer preview window (3D) | `src/viewer/tools/livery-inspector/locales/ja.js` / `en.js` (logic in `i18n.js` in the same folder) | The `lang` URL parameter (the language saved as `viewer_language` in the Viewer's `preview-settings.json`), otherwise the WebView2 language (`navigator.language`; English unless it is Japanese) | Immediately, through the Language selector in Display at the top right of the window (since v0.6.0, the chosen language is saved as `viewer_language` and used again the next time; it is not saved to the shared settings) |

- Missing strings fall back to Japanese in Navigator Bridge and the Viewer settings window, and to English in the preview window.
- The preview window uses a dark color scheme only; it has no theme setting.
- The loading and error pages of the preview window (`src/viewer/organizer_preview_bridge.py`) are currently Japanese only.

## Paths and presentation

- Japanese UI keeps the existing `¥`-style Windows path presentation.
- English UI uses the normal Windows `\` separator.
- General text such as `JSON / CSV` is not treated as a path and is not rewritten.
- Layouts should allow wrapping when translations are longer than the Japanese source.

## Dates and times

Dates and times shown on screen, in saved images and in reports use one form per language, and switch with the language.

| Language | Date | Date and time |
| --- | --- | --- |
| Japanese | `YYYY/MM/DD` (e.g. 2026/11/01) | `YYYY/MM/DD HH:MM` (e.g. 2026/12/08 23:38 JST) |
| English | `DD/MM/YYYY` (e.g. 01/11/2026) | `DD/MM/YYYY HH:MM` (e.g. 08/12/2026 23:38 JST) |

- Where seconds or a time zone (JST) are shown, they are kept (e.g. Acquired 01/11/2026 09:00:00 JST).
- The forms are made in one place: `src/organizer/i18n.py` for the Organizer (`format_display_date_text`, and `formatReportDateText` and friends in the report JavaScript), and `src/viewer/tools/livery-inspector/date-format.mjs` with `src/viewer/lo4fh6_desktop_suite/date_format.py` for the Viewer.
- The date in "FH6 My Designs" order and the "FH6 display date" of Deleted in FH6 (temporary) keep the in-game `DD/MM/YYYY` form.
- Logs, JSON, CSV, Excel, file names and values passed between the tools (such as `fh6_date_display` in `DD/MM/YYYY`) are not changed. Only the display is formatted.

## Data that must not be translated

Each tool's localization layer translates the tool's own UI/system text, not user or game data. The following values remain verbatim:

- livery title and description;
- creator name;
- vehicle/manufacturer/model data values, proper names, and internal names from FH6 assets;
- Car ID, Livery ID, fingerprints, and other internal identifiers;
- user-entered tags and notes;
- technical diagnostic values such as paths, exception text, signatures, and raw identifiers when those values are being displayed as data.

System-generated fallbacks such as `Unknown vehicle`, `No title`, unknown-date messages, empty-report messages, and JavaScript exception fallbacks are localized because they are Organizer-owned UI text.

## Generated HTML

Japanese HTML is the base report. For English (and the development pseudo-locale), Organizer embeds a self-contained translation layer generated from locale resources. It does not require an external JavaScript file or external library.

The translation layer covers static text and dynamic UI created after page load, including status messages, modal summaries, diagnostics, attributes such as `title` / `aria-label` / `placeholder`, and CSS-generated UI labels. User-data regions are explicitly protected from translation.

The report locale is `ja-JP` for Japanese and `en-US` for English-like development output.

## Excel localization

The Excel report follows the Organizer language active when it is generated. It is created only when "Also create Excel (.xlsx)" is ON (OFF by default).

- Japanese keeps the existing `ペイント一覧` sheet and Japanese system labels.
- English uses `Paint List` and English Organizer-generated labels.
- User/game data values are not translated.
- The existing report structure, embedded thumbnails, AutoFilter, frozen header row, and column layout are preserved.

## Development pseudo-locale (`qps`)

`qps` is a development-only pseudo-locale used to find untranslated strings and layout weaknesses caused by longer text.

- It is not shown in the normal language selector.
- It can be enabled only through the development environment override, for example `FH6_ORGANIZER_LANG=qps`.
- It expands English-based UI text while preserving format placeholders and inserted data values.
- Unsupported real language codes do not map to `qps`; they fall back to Japanese.
- HTML uses English-style locale behavior while the pseudo-localized UI stresses responsive layouts.

## Source layout

Localization code is organized as follows:

```text
src/organizer/i18n.py
src/organizer/locales/ja.py
src/organizer/locales/en.py
```

`i18n.py` contains language-independent selection, normalization, `tr()`, pseudo-localization, locale helpers, and generated-report translation-script construction. Locale-specific text and report translation resources live in the locale modules.

For maintainability, translation dictionary entries in `locales/en.py` are kept as one physical source line per entry, including long strings. Display line breaks are represented with `\n` instead of splitting one dictionary entry across multiple implicit Python string literals.

For the strings of Livery Viewer for FH6 and Navigator Bridge for FH6, see the table in [Livery Viewer for FH6 and Navigator Bridge for FH6](#livery-viewer-for-fh6-and-navigator-bridge-for-fh6).

## Testing

`tests/test_i18n.py` covers, among other things:

- matching Japanese/English translation keys and format placeholders;
- language normalization and Japanese fallback;
- saved-language and environment-override behavior;
- English and pseudo-localized CLI/GUI output;
- generated HTML language, dynamic translation coverage, user-data protection, and edge-case fallbacks;
- localized Excel system text while preserving user data;
- layout safeguards for longer translations;
- static checks for user-facing Japanese text that bypasses the localization layer;
- localization-module structure and translation-entry formatting;
- later report UX/search regression checks that must remain compatible with localization.

Additional development smoke tests exercise English and pseudo-localized GUI/report layouts at multiple window widths.

## Adding another UI language

If another UI language is added in the future:

1. Add it as an independent locale resource and preserve key/placeholder compatibility.
2. Preserve the boundary that prevents livery/user/game data from being translated.
3. Check desktop GUI, generated HTML, Excel, CLI, and error/edge-case paths.
4. Run long-text/layout validation comparable to the `qps` checks.
5. Do not assume a complete documentation set will be created for the new language; use the English documentation as the common non-Japanese reference.
6. To add it to Livery Viewer for FH6 and Navigator Bridge for FH6 as well, add the strings in the places listed in [Livery Viewer for FH6 and Navigator Bridge for FH6](#livery-viewer-for-fh6-and-navigator-bridge-for-fh6), and also update the language lists in code (`BRIDGE_LANGUAGES` in Bridge and the `ja` / `en` checks in the Viewer).
