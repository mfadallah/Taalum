# Taalum

Taalum is an AI-powered learning platform designed to support students in Qatar with personalized, bilingual study assistance. Whether you're reviewing for exams, revising a tough subject, or exploring a new concept, Taalum provides smart, curriculum-aligned tools tailored to your academic needs.

## Key Features
- 💬 **Ask AI Anything** – instant help with school subjects using ChatGPT-based support
- 🧠 **Curriculum-Based Modules** – study content aligned with the Qatar SEC curriculum
- 📚 **Smart Notes & Explanations** – AI-generated summaries, topic guides and revision notes
- 📊 **Progress Tracker** – see how you're doing and what to focus on next
- 🌐 **Bilingual Support** – switch between Arabic and English as needed
- 📝 **Flashcards & Quizzes** – generate custom practice materials in seconds
- 🎯 **Focused for Students in Qatar** – built around your exams, your classes, your future

## Who It's For
- High school students in Qatar (Grades 10–12)
- Students preparing for final exams, repeat years, or improving self-study
- Anyone looking for a smarter, faster, and more fun way to revise

## Tech Stack
Flask, SQLite, OpenAI API, HTML/CSS/JavaScript

## Project Structure
```
app.py            Flask app: auth, pages, AI endpoints
templates/        HTML pages (Jinja)
static/           style.css, app.js
requirements.txt  Python dependencies
.env.example      Copy to .env and fill in
```

## Run Locally
1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your OpenAI key and a random `SECRET_KEY`.
3. Start the app:
   ```
   python app.py
   ```
4. Open http://127.0.0.1:5000
