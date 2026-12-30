# ScholarIQ

A privacy-first student life and academic OS. Its AI runs locally inside ScholarIQ with
llama.cpp and open-weight GGUF models. Student data and prompts stay on your laptop; no
Google AI Studio key or hosted AI service is used.

## Run it (Windows)

1. Double-click `ScholarIQ-Setup-Agent.bat` once. It installs the llama.cpp runtime and downloads a Qwen 3 4B chat model and Nomic embedding model into the `models` folder beside the app. The initial download is about 2.6 GB and needs internet access. This setup uses the project's private Python environment, pip cache, and model directory; it does not store these files on C:.
2. Double-click `ScholarIQ.bat`. Your browser opens at http://localhost:8000.
3. Optional: use `ScholarIQ-Group.bat` to share only the Study Group board with friends on your Wi-Fi.

Attendance report images and scanned PDF pages use offline OCR. Review and correct the editable preview before importing, since OCR can make mistakes. The launcher installs OCR dependencies into its private Python environment; Python versions below 3.15 use RapidOCR, while Python 3.15 on Windows uses Windows' built-in OCR and requires a compatible language pack.

ScholarIQ does not train a foundation model from scratch. It specializes the local model with ScholarIQ's feature instructions and retrieves relevant passages from your private library (RAG). This keeps answers grounded in your notes without retraining whenever you add or remove documents. The setup downloads public model weights; it never uploads your files or prompts. Models are served in-process with Vulkan GPU offload when available, with CPU fallback. A separate local vision model is not included in the starter setup, so picture/diagram understanding is not available yet; OCR for attendance reports still works offline.

## What it does

- Prof. Pilot: answers from your own library first, then general knowledge, with cited sources,
  live streaming, memory for long chats and an optional double-check mode.
- Knowledge library: PDF, PowerPoint (including flowchart arrows and speaker notes), Word, TXT, Markdown
  and CSV. Hybrid search (keywords plus meaning) and a built-in AI health check. Study-image understanding
  and OCR for scanned study documents are not included in the starter local model setup.
- Flashcards with spaced repetition that never repeat, practice quizzes, exam mode revision plans.
- Chrono-Regulator: deadlines, priority plan, deadline extraction from pasted messages.
- Wellbeing: daily check-in with burnout score, mood journal, habits, nutrition and water, focus timer, sleep wind-down.
- Campus life: day-by-day timetable, one-time present/absent/no-class lecture tracking, attendance-report PDF/image import with review, semester-aware safe-skip estimates (75% target), academic-calendar imports, hostel budget and placement prep.
- Today's dashboard greets you by name, shows your scheduled lectures and calendar events, and supports a local profile picture.
- Code: GitHub Sentinel and resume helper. Together: study group board and anonymous mentor view.

## Folders

- backend/  Python brain
- web/      the website
- library/  drop study files here, then press Scan in the app (core-pack is a starter knowledge base)
- data/     your private database (never uploaded to GitHub)
- demo/     test questions and the demo script
