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
    ("apple", "яблоко", "A1"),
    ("table", "стол", "A1"),
    ("milk", "молоко", "A1"),
    ("city", "город", "A1"),
    ("street", "улица", "A1"),
    ("night", "ночь", "A1"),
    ("flower", "цветок", "A1"),
    ("bread", "хлеб", "A1"),
    ("child", "ребенок", "A1"),
    ("window", "окно", "A1"),
    ("door", "дверь", "A1"),
    ("green", "зеленый", "A1"),
    ("blue", "синий", "A1"),
    ("white", "белый", "A1"),
    ("black", "черный", "A1"),
    ("small", "маленький", "A1"),
    ("big", "большой", "A1"),
    ("good", "хороший", "A1"),
    ("bad", "плохой", "A1"),
    ("happy", "счастливый", "A1"),
    ("name", "имя", "A1"),
    ("work", "работа", "A1"),
    ("man", "мужчина", "A1"),
    ("woman", "женщина", "A1"),
    ("boy", "мальчик", "A1"),
    ("girl", "девочка", "A1"),
    ("hand", "рука", "A1"),
    ("head", "голова", "A1"),
    ("eye", "глаз", "A1"),
    ("ear", "ухо", "A1"),
    ("nose", "нос", "A1"),
    ("mouth", "рот", "A1"),
    ("family", "семья", "A1"),
    ("mother", "мать", "A1"),
    ("father", "отец", "A1"),
    ("sister", "сестра", "A1"),
    ("brother", "брат", "A1"),
    ("friend", "друг", "A1"),
    ("school", "школа", "A1"),
    ("teacher", "учитель", "A1"),
    ("student", "ученик", "A1"),
    ("pen", "ручка", "A1"),
    ("pencil", "карандаш", "A1"),
    ("paper", "бумага", "A1"),
    ("chair", "стул", "A1"),
    ("bed", "кровать", "A1"),
    ("room", "комната", "A1"),
    ("road", "дорога", "A1"),
    ("park", "парк", "A1"),
    ("river", "река", "A1"),
    ("mountain", "гора", "A1"),
    # A2 — Elementary
    ("travel", "путешествовать", "A2"),
    ("kitchen", "кухня", "A2"),
    ("bridge", "мост", "A2"),
    ("weather", "погода", "A2"),
    ("holiday", "праздник", "A2"),
    ("nature", "природа", "A2"),
    ("health", "здоровье", "A2"),
    ("garden", "сад", "A2"),
    ("spring", "весна", "A2"),
    ("summer", "лето", "A2"),
    ("winter", "зима", "A2"),
    ("autumn", "осень", "A2"),
    ("useful", "полезный", "A2"),
    ("forget", "забывать", "A2"),
    ("decide", "решать", "A2"),
    ("believe", "верить", "A2"),
    ("strong", "сильный", "A2"),
    ("simple", "простой", "A2"),
    ("careful", "осторожный", "A2"),
    ("change", "менять", "A2"),
    ("enough", "достаточно", "A2"),
    ("answer", "ответ", "A2"),
    ("begin", "начинать", "A2"),
    ("finish", "заканчивать", "A2"),
    ("invite", "приглашать", "A2"),
    ("maybe", "может быть", "A2"),
    ("often", "часто", "A2"),
    ("quiet", "тихий", "A2"),
    ("loud", "громкий", "A2"),
    ("clean", "чистый", "A2"),
    ("dirty", "грязный", "A2"),
    ("early", "рано", "A2"),
    ("late", "поздно", "A2"),
    ("cheap", "дешевый", "A2"),
    ("expensive", "дорогой", "A2"),
    ("easy", "легкий", "A2"),
    ("hard", "трудный", "A2"),
    ("slow", "медленный", "A2"),
    ("fast", "быстрый", "A2"),
    ("warm", "теплый", "A2"),
    ("cold", "холодный", "A2"),
    ("open", "открывать", "A2"),
    ("close", "закрывать", "A2"),
    ("remember", "помнить", "A2"),
    ("listen", "слушать", "A2"),
    ("speak", "говорить", "A2"),
    ("carry", "нести", "A2"),
    ("visit", "посещать", "A2"),
    ("helpful", "полезный", "A2"),
    ("friendly", "дружелюбный", "A2"),
    # B1 — Intermediate
    ("achieve", "достигать", "B1"),
    ("opportunity", "возможность", "B1"),
    ("consider", "рассматривать", "B1"),
    ("provide", "предоставлять", "B1"),
    ("suggest", "предлагать", "B1"),
    ("develop", "развивать", "B1"),
    ("require", "требовать", "B1"),
    ("maintain", "поддерживать", "B1"),
    ("discuss", "обсуждать", "B1"),
    ("experience", "опыт", "B1"),
    ("encourage", "поощрять", "B1"),
    ("advertise", "рекламировать", "B1"),
    ("benefit", "выгода", "B1"),
    ("challenge", "вызов", "B1"),
    ("customer", "клиент", "B1"),
    ("explore", "исследовать", "B1"),
    ("improve", "улучшать", "B1"),
    ("knowledge", "знание", "B1"),
    ("measure", "измерять", "B1"),
    ("opinion", "мнение", "B1"),
    ("protect", "защищать", "B1"),
    ("quality", "качество", "B1"),
    ("reduce", "уменьшать", "B1"),
    ("surface", "поверхность", "B1"),
    ("ancient", "древний", "B1"),
    ("century", "век", "B1"),
    ("comfortable", "комфортный", "B1"),
    ("dangerous", "опасный", "B1"),
    ("education", "образование", "B1"),
    ("environment", "окружающая среда", "B1"),
    ("especially", "особенно", "B1"),
    ("instead", "вместо", "B1"),
    ("manage", "справляться", "B1"),
    ("mention", "упоминать", "B1"),
    ("notice", "замечать", "B1"),
    ("prefer", "предпочитать", "B1"),
    ("publish", "публиковать", "B1"),
    ("reflect", "отражать", "B1"),
    ("respond", "отвечать", "B1"),
    ("select", "выбирать", "B1"),
    ("support", "поддерживать", "B1"),
    ("variety", "разнообразие", "B1"),
    ("wonder", "удивляться", "B1"),
    ("arrange", "организовывать", "B1"),
    ("compare", "сравнивать", "B1"),
    ("imagination", "воображение", "B1"),
    ("ingredient", "ингредиент", "B1"),
    ("regular", "регулярный", "B1"),
    ("result", "результат", "B1"),
    ("similar", "похожий", "B1"),
    # B2 — Upper-Intermediate
    ("consequence", "последствие", "B2"),
    ("demonstrate", "демонстрировать", "B2"),
    ("significant", "значительный", "B2"),
    ("negotiate", "договариваться", "B2"),
    ("acknowledge", "признавать", "B2"),
    ("sophisticated", "изощрённый", "B2"),
    ("emphasize", "подчёркивать", "B2"),
    ("circumstance", "обстоятельство", "B2"),
    ("elaborate", "подробный", "B2"),
    ("phenomenon", "явление", "B2"),
    ("ambiguous", "двусмысленный", "B2"),
    ("accurate", "точный", "B2"),
    ("broadcast", "трансляция", "B2"),
    ("capability", "способность", "B2"),
    ("distinguish", "различать", "B2"),
    ("efficient", "эффективный", "B2"),
    ("flexible", "гибкий", "B2"),
    ("generate", "генерировать", "B2"),
    ("hesitate", "колебаться", "B2"),
    ("influence", "влияние", "B2"),
    ("justify", "оправдывать", "B2"),
    ("limitation", "ограничение", "B2"),
    ("objective", "цель", "B2"),
    ("persuade", "убеждать", "B2"),
    ("reputation", "репутация", "B2"),
    ("analysis", "анализ", "B2"),
    ("assumption", "предположение", "B2"),
    ("concept", "понятие", "B2"),
    ("context", "контекст", "B2"),
    ("contrast", "контраст", "B2"),
    ("debate", "дебаты", "B2"),
    ("expand", "расширять", "B2"),
    ("feature", "особенность", "B2"),
    ("hypothesis", "гипотеза", "B2"),
    ("illustrate", "иллюстрировать", "B2"),
    ("interpret", "толковать", "B2"),
    ("justify", "обосновывать", "B2"),
    ("motive", "мотив", "B2"),
    ("period", "период", "B2"),
    ("priority", "приоритет", "B2"),
    ("procedure", "процедура", "B2"),
    ("signify", "означать", "B2"),
    ("strategy", "стратегия", "B2"),
    ("temporary", "временный", "B2"),
    ("theory", "теория", "B2"),
    ("ultimate", "окончательный", "B2"),
    ("widespread", "широко распространенный", "B2"),
    # C1 — Advanced
    ("ubiquitous", "вездесущий", "C1"),
    ("eloquent", "красноречивый", "C1"),
    ("meticulous", "скрупулёзный", "C1"),
    ("ephemeral", "мимолётный", "C1"),
    ("paradigm", "парадигма", "C1"),
    ("inevitable", "неизбежный", "C1"),
    ("perseverance", "упорство", "C1"),
    ("idiosyncrasy", "причуда", "C1"),
    ("contemplate", "размышлять", "C1"),
    ("serendipity", "счастливая случайность", "C1"),
    ("omniscient", "всезнающий", "C1"),
    ("abundant", "обильный", "C1"),
    ("adversity", "невзгоды", "C1"),
    ("benevolent", "благожелательный", "C1"),
    ("candid", "откровенный", "C1"),
    ("deceptive", "обманчивый", "C1"),
    ("elucidate", "разъяснять", "C1"),
    ("facilitate", "облегчать", "C1"),
    ("gregarious", "общительный", "C1"),
    ("hinder", "препятствовать", "C1"),
    ("impeccable", "безупречный", "C1"),
    ("lucid", "ясный", "C1"),
    ("malleable", "податливый", "C1"),
    ("oblivious", "забывчивый", "C1"),
    ("pragmatic", "прагматичный", "C1"),
    ("resilient", "стойкий", "C1"),
    ("scrutinize", "пристально изучать", "C1"),
    ("subtle", "тонкий", "C1"),
    ("transient", "преходящий", "C1"),
    ("venerated", "чтимый", "C1"),
    ("vivid", "яркий", "C1"),
    ("withstand", "выдерживать", "C1"),
    ("compelling", "убедительный", "C1"),
    ("comprehensive", "всесторонний", "C1"),
    ("discrepancy", "расхождение", "C1"),
    ("exemplify", "служить примером", "C1"),
    ("fluctuate", "колебаться", "C1"),
    ("intricate", "сложный", "C1"),
    ("notion", "понятие", "C1"),
    ("plausible", "правдоподобный", "C1"),
    ("substantiate", "подтверждать", "C1"),
    ("viable", "жизнеспособный", "C1"),
    ("coherent", "связный", "C1"),
    ("ambivalent", "двоякий", "C1"),
    ("articulate", "четко выражать", "C1"),
    ("diligent", "усердный", "C1"),
    ("erudite", "эрудированный", "C1")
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