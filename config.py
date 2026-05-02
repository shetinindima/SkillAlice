API_KEY = 'chad-4187f216d8a749f08cb059dd03531abavlymuott'
last_word = "sale"
last_cond = False
promt_for_make_word =     (f"Дай одно английское слово'. "
            f"Предыдущее слово было '{last_word}'. "
            f"Слово должно быть {'сложнее' if {last_cond} else 'легче'} предыдущего. "
             f"Нужно написать только слово! без запятых и других знаков")
promt2 = ("Reply with exactly one English word in lowercase. No punctuation, no code, no quotes, no emojis, no extra whitespace, no explanations. ")


system_content = 'ты должен вернуть JSON вида {"word": "apple", "translation": "яблоко"}'
