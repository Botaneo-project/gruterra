# Statut / Status — 29 November 2026

The 8 November 0.1.8-dev preview is published; later local changes may be absent from that ZIP. [Public status](docs/STATUT_PUBLIC.md).

# Try Gruterra without hardware

This local guide may describe changes newer than the published 8 November preview.

## Start

Download and extract a verified project archive, run Installer_Gruterra.bat, then Lancer_Demo.bat. Python and dependencies are required; the installer can prepare them. An older installer candidate was tried in a VM without Python; a new installer and upgrade still require separate validation. See [installation](GUIDE_INSTALLATION.md).

The demo uses fictional plants and readings, separate settings and caches, and simulated discovery. It does not contact sensors, Home Assistant, Netatmo or the Raspberry, and never contributes data. Existing demo experiments are not automatically reset.

## Suggested tour

1. Home: alerts and compact weather overview; expand device details only when needed.
2. Plants: previous/next, filters and six views — summary, history, lighting, watering, connected sensors and photos.
3. History: units, time scale, gaps and watering markers; copy a selected day near the filters or copy selected rows with the context menu/Ctrl+C.
4. Lighting: configure local time windows and compare observed readings. Missing observations are not estimated; older timestamps without a timezone can be ambiguous when clocks change.
5. Watering: explicit recording, then complete observations later. Fractions remain separate; navigating never waters a plant.
6. Connected sensors: keep air humidity, soil moisture and illuminance distinct; Home Assistant states are not proof of a physical measurement time.
7. Photos: fictional previews; real import is disabled in demo. Real mode supports reduced local copies with dates and captions.
8. Add a sensor: simulated Bluetooth discovery, manual-address entry and Home Assistant guidance. Real mode offers an existing plant, a new plant or an unassigned sensor.

Check both languages and themes, and resize the window. Unsaved lighting edits require a deliberate choice before leaving. The 603-test campaign and demo checks passed locally; this does not validate every device or installation environment.

The local 0.1.8-dev development version includes a voluntary support diagnostic export; check whether it is included in the published version. See [support](docs/SUPPORT_UTILISATEUR.md), [photo journal](docs/JOURNAL_PHOTO.md) and [sensor setup](docs/AJOUT_CAPTEUR_BLUETOOTH.md). Do not share a private backup as a diagnostic.

## Support diagnostics

About → Support diagnostic… shows only demo events. Local export after preview, without upload. Real-mode logs remain separate.

## Compact weather overview

Weather values and icons stay visible. Expand “Sources and readings” to see stations, dates and explanations, then collapse for a shorter overview. Unavailable rain remains distinct from measured zero; an archived-rain summary does not establish whether it is raining now.

Pressure and CO₂ use clearer vector marks and theme colours. CO₂ belongs to indoor station readings, not the outdoor overview.

The +2 h forecast uses six balanced cards without empty placeholders (6, 3, 2 or 1 column), complete temperature range and natural height. Data and freshness rules are unchanged.

Station cards use one icon size and one label style for temperature, humidity, pressure, CO₂ and noise, replacing miniature emoji marks.

Netatmo rain cards read “Rain over 1 h” and “Rain over 24 h”, with a note explaining millimetre totals and unavailable versus zero.

## Readable diagnostics and direct launch

Direct interface.py launches also initialize the local journal. Restart after this fix; past events cannot be recovered. The default preview shows the period, event count and version; JSON stays under collapsed Technical details. Create ZIP remains the main action.

Light mode uses softer grey-green surfaces and consistent controls in Settings, mappings, tables and charts. Settings uses a simple vector sliders symbol instead of an emoji.

## Simplified home toolbar

Everyday actions stay visible. Open “More ▾” for Health, Maintenance and About. The automatic schedule appears below the buttons. Actions wrap when the window is narrow or text is enlarged. Opening More does not start network diagnostics or maintenance; only the selected command runs.

Weather-station detail cards no longer add empty placeholder cells. Their height follows the content and the grid adapts to the window and enlarged fonts. Measured zero remains distinct from unavailable data.

## Mapping draft protection

Home Assistant sensors show pending changes. Closing offers Save, Discard or Stay; a rejected save keeps the form open. Undo last removal restores a mapping before saving. Accepting the mapping editor changes the draft; Save preparation then applies it. Removing a mapping does not delete its history. Demo includes Try draft protection (simulation), without writing configuration. Force-quitting Gruterra does not automatically preserve drafts.


### Raspberry history completion (27 October 2026)
A confirmed current reading does not confirm history retrieval. The synchronization now distinguishes complete, pending, partial and unconfirmed history. Legacy Raspberry versions remain supported without claiming completion. Test with fictional pending/complete/partial states; no demo hardware collection.


### Raspberry web sign-in — 27 October 2026
The browser authentication popup is replaced by a standard POST sign-in form with username/current-password autocomplete fields. Existing credentials and password hash are preserved. Sign-out appears on the sensor, garden and weather pages. In-memory sessions expire after 30 minutes without authenticated requests or 8 hours total; automatic page polling counts as network activity. Restarting the web service ends sessions.

Unauthenticated pages redirect to sign-in; APIs reject requests without a Basic popup. Login/logout CSRF checks, existing operation CSRF checks, bounded bodies, local redirects, rate limiting and HttpOnly/SameSite cookies are tested. Secure cookies are used with TLS; the existing network and HTTP/HTTPS transport are unchanged. Basic-only clients must now use the form session.

Demo uses fictional credentials and a loopback-only preview, with no collection. 18 simulated tests and browser checks cover French/English sign-in and sign-out. Responsive light/dark styles are included; physical phone rendering and actual Dashlane autofill still need user confirmation. About text reviewed; no GitHub publication.


### Raspberry dashboard themes — 27 October 2026
Explicit Light/Dark choice shared by sign-in, sensors, plants and weather. The initial light palette is independent of browser/system settings. A non-sensitive per-browser preference lasts one year; it is not synchronized across devices. Fields, cards, alerts, SVG points, curves and axes follow the chosen palette. JavaScript switches appearance without reloading or losing form text; plain links are the fallback.
26 tests cover sessions, protected pages, two languages/themes across four pages, graph colors and text/button contrast. Browser checks confirm switching, draft preservation and theme persistence when changing language. Physical-phone validation remains pending. Fictional loopback preview uses shared pages, no collection, no credential or database changes. About wording reviewed. No GitHub publication.


### Sensor test tracking and assignment dates — 27 October 2026
From Add sensor, open unassigned sensors, select one and choose test tracking. Already synchronized receipts are copied into a separate private archive; no collection, watering or assignment takes place. Close and reopen after synchronization to refresh. Demo uses fictional data and no hardware.

New assignments and moves record an atomic UTC start date. Earlier Raspberry readings stay in unassigned receipts; earlier PC history is preserved separately. History estimated within two minutes of assignment also stays separate. The margin cannot guarantee a faulty clock. Existing assignments with unknown start dates are not backdated or changed. Preserve an already-used sensor’s history through the Move workflow. Test archives are never deleted or reassigned automatically.


Under System health → Raspberry backups, status and archive checks are simulated: no network access or real files.


The demo also shows whether a backup schedule is active and whether its last run is old.

The plant summary includes an optional imported indoor Netatmo environment section. Demonstration data and station links are fictional and do not access the network. Importing new files is not yet available in the interface.

The fictional indoor weather section can compare example watering sessions with air conditions before and after. Coverage and uncertainty are shown; no sensor, watering or network action is triggered.

Nearby fictional watering additions may be shown as a session. Follow-up markers are illustrative: demo mode does not start real sensor collection.

In demo mode, Netatmo environmental readings are fictional and no network refresh is started.

In demo mode, watering follow-up and light averages use only existing fictional data; no collection is triggered.

Pump monitoring is optional in demo mode; its configuration and readings are fictional and no device is controlled.

The unscheduled pump marker uses fictional demo readings only; no physical device is controlled or polled.

The optional zero-lux policy in demo mode affects fictional data only and can be disabled; real measurements are never changed.

The associated Environment panel displays a VPD chart using two fictional days. The Light chart indicates when the axis is zoomed. This illustration does not contact a real service.


### Sensor inventory
Under Add sensor, open Sensor inventory. Search, filters, private export and indicative comparison are available. PC record status does not indicate collector status. Exported addresses are private. Existing demo databases are not reset.

On the home screen, the fictional station reports a measured 1-hour total of 0 mm and an unavailable 24-hour total. In “Sources and readings”, values with matching source and time metadata are grouped. The fictional pressure reading has its own timestamp.

### History chart markers

Open the demo Crassula history for all dates and select a reading. The selected and latest readings appear above the chart. Open “Show events” for the times and details of the two close waterings and the return from the balcony. The default moisture axis is 0–100% for readings in that range. “Zoom vertical scale” helps read small changes. Turn it off when comparing charts on the same scale. Existing demos retain their events.

Pillow antialiases the chart line while keeping the readings and gaps in place.

In the history event list, click a row or select it with the arrow keys to highlight its time on the chart.

With focus in the event list, press Escape or click the same event again to clear the event highlight while keeping the selected reading.


### Check plant-view stability
In the fictional demo, scroll History, switch to Light and return. Navigation stays fixed and each view restores its scroll position. Another plant has an independent position. Repeat in light/dark, FR/EN and a narrow window.


### Candidate 2: first start
The demo now builds its own fictional schema without reading the real database schema. Failed creation leaves no partial database. Existing demo experiments remain preserved at startup; back up the demo folder before an explicit refresh.


### Cycles and environment

In Plants → Summary, expand “Cycles and environment”, then choose “Calculate report”. Demo uses entirely fictional in-memory data, including split additions, observed return and VPD. No real source, network or watering action. Use the keyboard to select a session and read details; the table scrolls horizontally in narrow windows. “Copy report” copies descriptive text.
