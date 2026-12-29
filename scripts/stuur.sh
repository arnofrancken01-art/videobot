#!/usr/bin/env bash
# Stuur een klare video (/tmp/<id>.mp4 en /tmp/<id>.timeline.json) met de knoppen naar Telegram.
# Gebruikt door render_one.sh en door stuur.yml (opnieuw sturen zonder nieuwe render).
set -euo pipefail
file="$1"; name=$(basename "$file" .json)
title=$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['title'])" "$file")
slot=$(python -c "import json,sys;print(json.load(open(sys.argv[1])).get('slot',''))" "$file")
send="/tmp/$name.mp4"; kind="Nieuwe video"
if [[ "$file" == long/* ]]; then
  kind="Nieuwe LANGE video (voorbeeld in lagere kwaliteit)"
  # Telegram neemt van een bot maximaal 50 MB aan: stuur een kleinere kopie ter controle.
  npx remotion ffmpeg -loglevel error -y -i "/tmp/$name.mp4" -vf scale=-2:540 -c:v libx264 -crf 31 -preset veryfast -c:a aac -b:a 64k out/preview.mp4 && send=out/preview.mp4
fi
dag=$(python -c "import json,sys;x=json.load(open(sys.argv[1])).get('datum','');print(' op '+x[8:]+'/'+x[5:7] if x else '')" "$file")
plan=""; [[ -n "$slot" && "$file" != long/* ]] && plan=$'\n'"<b>Gaat na jouw tik openbaar om $slot$dag</b> (Belgische tijd), op alle gekoppelde platformen"
voice=$(python -c "import json,sys;print({'fenrir':'Fenrir','aiden':'Aiden','kokoro':'Kokoro (reserve)'}.get(json.load(open(sys.argv[1])).get('narrator'),''))" "/tmp/$name.timeline.json")
[ -z "$voice" ] || plan="$plan"$'\n'"Stem: $voice"
python scripts/telegram.py video "$send" "<b>$kind:</b> $title$plan" "$name"
