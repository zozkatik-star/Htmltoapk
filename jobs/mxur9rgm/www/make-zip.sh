#!/usr/bin/env bash
# يزامن نسخة providers-core.js للخادم ثم ينشئ ملف ZIP
set -e
cd "$(dirname "$0")"
cp js/providers-core.js functions/providers-core.js
cd ..
rm -f CodeLine-AI.zip
zip -r CodeLine-AI.zip CodeLine-AI -x "*/node_modules/*" "*/.DS_Store"
echo "تم إنشاء CodeLine-AI.zip"
