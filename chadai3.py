from flask import Flask, request, jsonify
import requests
from config import API_KEY
import threading
import json
import os
import random

app = Flask(__name__)

# ── Временное хранилище ответов ИИ (session_id → текст) ──
ai_results = {}

# ── Постоянное хранилище состояний пользователей ──────────
user_states = {}
STATES_FILE  = "user_states.json"

def load_states():
    global user_states
    if os.path.exists(STATES_FILE):
        try:
            with open(STATES_FILE, "r", encoding="utf-8") as f:
                user_states = json.load(f)
        except Exception:
            user_states = {}

def save_states():
    with open(STATES_FILE, "w", encoding="utf-8") as f:
        json.dump(user_states, f, ensure_ascii=False, indent=2)

load_states()

# ── Банк слов (>10 слов на каждом уровне, по возрастанию сложности) ──
WORD_POOL = [
    # A1 — Beginner
    ("cat",      "кошка",        "A1"),
    ("dog",      "собака",       "A1"),
    ("house",    "дом",          "A1"),
    ("book",     "книга",        "A1"),
    ("water",    "вода",         "A1"),
    ("sun",      "солнце",       "A1"),
    ("car",      "машина",       "A1"),
    ("friend",   "друг",         "A1"),
    ("food",     "еда",          "A1"),
    ("day",      "день",         "A1"),
    ("tree",     "дерево",       "A1"),
    # A2 — Elementary
    ("beautiful","красивый",     "A2"),
    ("morning",  "утро",         "A2"),
    ("always",   "всегда",       "A2"),
    ("together", "вместе",       "A2"),
    ("family",   "семья",        "A2"),
    ("school",   "школа",        "A2"),
    ("never",    "никогда",      "A2"),
    ("evening",  "вечер",        "A2"),
    ("different","другой",       "A2"),
    ("important","важный",       "A2"),
    ("journey",  "путешествие",  "A2"),
    # B1 — Intermediate
    ("achieve",     "достигать",      "B1"),
    ("opportunity", "возможность",    "B1"),
    ("consider",    "рассматривать",  "B1"),
    ("provide",     "предоставлять",  "B1"),
    ("suggest",     "предлагать",     "B1"),
    ("develop",     "развивать",      "B1"),
    ("require",     "требовать",      "B1"),
    ("maintain",    "поддерживать",   "B1"),
    ("discuss",     "обсуждать",      "B1"),
    ("experience",  "опыт",           "B1"),
    ("encourage",   "поощрять",       "B1"),
    # B2 — Upper-Intermediate
    ("consequence",  "последствие",     "B2"),
    ("demonstrate",  "демонстрировать", "B2"),
    ("significant",  "значительный",    "B2"),
    ("negotiate",    "договариваться",  "B2"),
    ("acknowledge",  "признавать",      "B2"),
    ("sophisticated","изощрённый",      "B2"),
    ("emphasize",    "подчёркивать",    "B2"),
    ("circumstance", "обстоятельство",  "B2"),
    ("elaborate",    "подробный",       "B2"),
    ("phenomenon",   "явление",         "B2"),
    ("ambiguous",    "двусмысленный",   "B2"),
    # C1 — Advanced
    ("ubiquitous",   "вездесущий",             "C1"),
    ("eloquent",     "красноречивый",          "C1"),
    ("meticulous",   "скрупулёзный",           "C1"),
    ("ephemeral",    "мимолётный",             "C1"),
    ("paradigm",     "парадигма",              "C1"),
    ("inevitable",   "неизбежный",             "C1"),
    ("perseverance", "упорство",               "C1"),
    ("idiosyncrasy", "причуда",                "C1"),
    ("contemplate",  "размышлять",             "C1"),
    ("serendipity",  "счастливая случайность", "C1"),
    ("omniscient",   "всезнающий",             "C1"),
]

# 10 вопросов теста: по 2 слова с каждого уровня (A1→C1)
def build_test_words():
    result = []
    for level in ["A1", "A2", "B1", "B2", "C1"]:
        words = [w for w in WORD_POOL if w[2] == level]
        random.shuffle(words)
        result.extend(words[:2])
    return result   # ровно 10 элементов

TEST_WORDS = build_test_words()


# ── Вспомогательные функции ───────────────────────────────
def determine_level(score: int) -> str:
    """Переводит кол-во правильных ответов (0–10) в уровень CEFR."""
    if score <= 2:   return "A1"
    elif score <= 4: return "A2"
    elif score <= 6: return "B1"
    elif score <= 8: return "B2"
    else:            return "C1"

def check_answer(user_answer: str, correct_ru: str, eng_word: str) -> bool:
    user_answer = user_answer.lower().strip()
    if not user_answer or user_answer == eng_word.lower():
        return False
    variants = [v.strip().lower()
                for v in correct_ru.replace("/", ",").split(",")]
    user_words = user_answer.split()

    for variant in variants:
        if not variant:
            continue

        if variant in user_words:
            return True

        for uword in user_words:
            if len(variant) >= 4 and len(uword) >= 4:
                if variant in uword or uword in variant:
                    return True
    return False

def call_ai(session_id: str, user_text: str, user_level):
    try:
        response = requests.post(
            url="https://ask.chadgpt.ru/api/public/gpt-5",
            json={
                "message": user_text,
                "api_key": API_KEY,
                "history": [
                    {
                        "role": "system",
                        "content": (
                            "Ты бот для изучения английского языка. "
                            "Твой текст будет воспроизведён в голосовом виде, учти это. "
                            "Отвечай суперкоротко (это важно) и быстро. "
                            "Если пользователь написал ready плавно меняй тему, спрашивая что он думает про что-нибудь."
                            f"Твой собеседник уровня {user_level}."
                        )
                    }
                ]

            },
            timeout=20
        )
        ai_results[session_id] = response.json()["response"]
    except Exception:
        ai_results[session_id] = "Sorry, something went wrong. Please try again."

def make_response(data: dict, text: str, end_session: bool = False):
    return jsonify({
        "version": data.get("version", "1.0"),
        "session": data["session"],
        "response": {
            "text": text,
            "end_session": end_session
        }
    })


@app.route('/alice', methods=['POST'])
def alice():
    data           = request.json
    session_id     = data['session']['session_id']
    # user_id — постоянный ID пользователя (не меняется между сессиями)
    user_id        = data['session'].get('user', {}).get('user_id') or session_id
    user_text      = data['request']['original_utterance'].strip()
    is_new_session = data['session'].get('new', False)

    # Инициализация нового пользователя
    if user_id not in user_states:
        user_states[user_id] = {
            "tested":  False,          # прошёл ли пользователь тест
            "level":   None,           # итоговый уровень A1–C1
            "phase":   "not_started",  # not_started | in_test | done
            "q_index": 0,              # индекс текущего вопроса (0–9)
            "score":   0               # счётчик правильных ответов
        }

    state = user_states[user_id]


    if "сброс" in user_text.lower() or "reset" in user_text.lower():
        user_states[user_id] = {
            "tested": False,
            "level": None,
            "phase": "not_started",
            "q_index": 0,
            "score": 0
        }
        save_states()
        return make_response(data, "Состояние сброшено! Начинаем заново.")

    #  БЛОК 1 — ТЕСТ УРОВНЯ (только для новых юзеров)

    if not state["tested"]:
        # Самый первый запуск → приветствие + вопрос 1
        if state["phase"] == "not_started":
            state.update({"phase": "in_test", "q_index": 0, "score": 0})
            save_states()
            return make_response(data,
                "Привет! Перед началом давай определим твой уровень английского. "
                "Я называю слово по-английски — ты переводишь на русский. "
                f"Вопрос 1 из 10: «{TEST_WORDS[0][0]}»"
            )

        # Тест прерван (пользователь вышел и зашёл снова) → напоминаем вопрос
        if state["phase"] == "in_test" and is_new_session:
            q = state["q_index"]
            return make_response(data,
                f"Продолжаем тест! Вопрос {q + 1} из 10: «{TEST_WORDS[q][0]}»"
            )

        # Обрабатываем ответ пользователя на текущий вопрос
        if state["phase"] == "in_test":
            q               = state["q_index"]
            eng, ru, _level = TEST_WORDS[q]
            is_correct      = check_answer(user_text, ru, eng)

            if is_correct:
                state["score"] += 1
                feedback = "Правильно!"
            else:
                feedback = f"Неверно. «{eng}» — это «{ru}»."

            next_q = q + 1

            # ── Все 10 вопросов отвечены ──
            if next_q >= len(TEST_WORDS):
                level = determine_level(state["score"])
                state.update({"tested": True, "level": level, "phase": "done"})
                save_states()
                return make_response(data,
                    f"{feedback} "
                    f"Тест завершён! Правильных ответов: {state['score']} из 10. "
                    f"Твой уровень английского: {level}. "
                    "Отлично! Теперь говори со мной на английском — начинаем!"
                )

            # ── Следующий вопрос ──
            state["q_index"] = next_q
            save_states()
            return make_response(data,
                f"{feedback} Вопрос {next_q + 1} из 10: «{TEST_WORDS[next_q][0]}»"
            )

    # ════════════════════════════════════════════════
    #  БЛОК 2 — ОБЩЕНИЕ С ИИ (тест уже пройден)
    # ════════════════════════════════════════════════

    # Пользователь вернулся в новой сессии → приветствие
    if is_new_session:
        return make_response(data,
            f"С возвращением! Твой уровень: {state['level']}. Ты можешь пройти тест заново, сказав reset "
            "Говори на английском — я отвечу!"
        )

    # Готовый ответ ИИ уже есть → возвращаем пользователю
    if session_id in ai_results:
        answer = ai_results.pop(session_id)
        return make_response(data, answer)

    # Ответа ещё нет → запускаем ИИ в фоне и просим подождать
    threading.Thread(
        target=call_ai,
        args=(session_id, user_text, state['level']),
        daemon=True
    ).start()

    return make_response(data,
        "Я думаю, что ответить. Скажи ready через 7 секунд, когда будешь готов услышать ответ. "
    )


if __name__ == '__main__':
    app.run(port=4000)

#голос
#сервер (replit, pythonanywhere)
#описать в проекте почему использую заранее заданные слова.
#text