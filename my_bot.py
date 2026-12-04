import json
import logging
import os
import random
from dotenv import load_dotenv
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

TOKEN = (os.environ.get("TOKEN") or "").strip()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "users.json")


def load_data() -> dict:
    """Читаем сохранённые данные из users.json при старте бота."""
    if not os.path.exists(DATA_FILE):
        return {}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_data() -> None:
    """Записываем словарь users в users.json с поддержкой кириллицы."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def ensure_user(user_obj) -> dict:
    """Гарантирует, что у пользователя по строковому user_id есть карточка с едиными полями."""
    user_id = str(user_obj.id)
    if user_id not in users:
        users[user_id] = {
            "name": user_obj.first_name,
            "last_topic": "ещё не выбрана",
            "score": 0,
        }
    elif user_obj.first_name:
        users[user_id]["name"] = user_obj.first_name
    return users[user_id]


users = load_data()

# --- НАСТРОЙКИ ДИАЛОГОВ И БАЗА ВОПРОСОВ ---

(
    SELECT_GRADE,
    SELECT_QUARTER,
    SELECT_TOPIC,
    CHOOSE_MODE,
    QUIZ_ANSWER,
    TRICKY_ANSWER,
    FEEDBACK,
) = range(7)

CURRICULUM = {
    "7 класс": {
        "1 четверть": ["Линейные уравнения", "Степень с натуральным показателем"],
        "2 четверть": ["Многочлены", "Треугольники и их признаки"],
    },
    "8 класс": {
        "1 четверть": ["Квадратные корни", "Четырехугольники"],
        "2 четверть": ["Квадратные уравнения", "Теорема Пифагора"],
    },
    "9 класс": {
        "1 четверть": ["Неравенства", "Векторы на плоскости"],
        "2 четверть": ["Арифметическая прогрессия", "Тригонометрия"],
    },
}

QUESTIONS_DB = {
    "quiz": {
        1: {
            "question": "Чему равен корень уравнения 2x + 6 = 14?",
            "options": ["x = 4", "x = 10", "x = 3", "x = 7"],
            "correct": "x = 4",
        },
        2: {
            "question": "Сколько корней имеет уравнение x² + 5x + 10 = 0?",
            "options": ["Два корня", "Один корень", "Нет корней", "Бесконечно много"],
            "correct": "Нет корней",
        },
        3: {
            "question": "Как изменится площадь квадрата, если его сторону увеличить в 3 раза?",
            "options": [
                "Увеличится в 3 раза",
                "Увеличится в 6 раз",
                "Увеличится в 9 раз",
                "Не изменится",
            ],
            "correct": "Увеличится в 9 раз",
        },
    },
    "tricky": [
        {
            "question": "Каверзный вопрос: На столе лежат 3 спички. Не ломая их, сделайте из них 4. Как?",
            "hint": "Подумайте о римских цифрах.",
            "answer": "Выложить римскую цифру IV (четыре).",
        },
        {
            "question": "Каверзный вопрос: Двое подошли к реке. Лодка выдерживает только одного, но оба переправились. Как это возможно?",
            "hint": "В условии не сказано, где они находились изначально.",
            "answer": "Они подошли к реке с разных берегов.",
        },
    ],
}

CAPABILITIES_TEXT = (
    "📚 **Что я умею:**\n\n"
    "1. **Мини-викторины** — тесты по выбранному классу, четверти и теме.\n"
    "2. **Повышение сложности** — если тест показался легким, можно сразу усложнить задачу.\n"
    "3. **Каверзные вопросы** — задачи на логику, где нужно написать ответ своими словами.\n"
    "4. **Помощь с выбором** — если не знаешь, что учить, я сам предложу актуальные темы.\n\n"
    "👉 Чтобы начать тренировку, введи /train\n"
    "👉 Чтобы посмотреть сохранённые данные, введи /profile\n"
    "👉 Чтобы прервать текущий диалог, введи /cancel"
)


def get_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Создает постоянную reply-клавиатуру внизу экрана."""
    keyboard = [["О себе", "Глобальный вопрос", "Сложное просто"]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


# --- СТАНДАРТНЫЕ КОМАНДЫ И КНОПКИ ---


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Команда /start: регистрация пользователя в users.json, приветствие и клавиатуры."""
    user_info = ensure_user(update.effective_user)
    save_data()

    user_name = user_info["name"]
    text = (
        f"Привет, {user_name}! 👋\n"
        f"Я твой персональный тренажер для подготовки к экзаменам и контрольным.\n\n"
        f"Нажми /train, чтобы начать тренировку, или /profile — чтобы проверить память:"
    )

    inline_keyboard = [
        [
            InlineKeyboardButton("💡 Умею", callback_data="btn_skills"),
            InlineKeyboardButton("📝 Отзыв", callback_data="btn_feedback"),
        ]
    ]

    await update.message.reply_text(
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard)
    )
    await update.message.reply_text(
        "Нижнее меню быстрого доступа активировано 👇",
        reply_markup=get_main_reply_keyboard(),
    )


async def handle_reply_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка нажатий на кнопки постоянной reply-клавиатуры через if/else."""
    ensure_user(update.effective_user)
    save_data()
    user_text = update.message.text

    if user_text == "О себе":
        reply_text = (
            "🤖 **О себе:**\n"
            "Я умный учебный бот-помощник, созданный на Python. "
            "Моя главная цель — помочь тебе подготовиться к экзаменам без скучной зубрежки: "
            "через короткие тесты, логические задачи и понятные объяснения."
        )
    elif user_text == "Глобальный вопрос":
        reply_text = (
            "🌍 **Глобальный вопрос дня:**\n"
            "Как думаешь, что важнее на экзамене: идеальное знание всех формул "
            "или умение логически вывести решение с нуля, если формула вылетела из головы?\n\n"
            "_(Потренировать логику можно через команду /train в режиме каверзных вопросов!)_"
        )
    elif user_text == "Сложное просто":
        reply_text = (
            "🧩 **Сложное — просто:**\n"
            "Что такое **дискриминант** простыми словами?\n"
            "Это «детектор» квадратного уравнения. Он заранее подсказывает, сколько ответов мы найдем:\n"
            "• Больше нуля ($D > 0$) — будет **2 ответа**.\n"
            "• Равен нулю ($D = 0$) — будет **1 ответ**.\n"
            "• Меньше нуля ($D < 0$) — **ответов нет** (в обычных числах)."
        )
    else:
        reply_text = (
            "Я не совсем понял это сообщение. 🤔\n"
            "Воспользуйся кнопками меню внизу или нажми /train для начала тренировки."
        )

    await update.message.reply_text(
        reply_text,
        parse_mode="Markdown",
        reply_markup=get_main_reply_keyboard(),
    )


async def show_skills_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка нажатия на inline-кнопку «Умею»."""
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(CAPABILITIES_TEXT, parse_mode="Markdown")


async def ask_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка нажатия на inline-кнопку «Отзыв»."""
    query = update.callback_query
    await query.answer()

    await query.message.reply_text(
        "📝 **Напиши свой отзыв или идею для улучшения бота!**\n"
        "Какие функции или предметы стоит добавить?\n\n"
        "_(Отправь текст сообщением ниже или нажми /cancel для отмены)_",
        parse_mode="Markdown",
    )
    return FEEDBACK


async def save_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение отзыва пользователя."""
    ensure_user(update.effective_user)
    save_data()
    feedback_text = update.message.text

    logging.info(
        f"НОВЫЙ ОТЗЫВ от {update.effective_user.first_name} ({update.effective_user.id}): {feedback_text}"
    )

    await update.message.reply_text(
        "Спасибо большое за обратную связь! 🙌 Твоя идея записана и поможет сделать бота лучше.\n\n"
        "Чтобы начать подготовку к экзаменам, нажми /train.",
        reply_markup=get_main_reply_keyboard(),
    )
    return ConversationHandler.END


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Команда /help: список возможностей бота."""
    await update.message.reply_text(
        CAPABILITIES_TEXT,
        parse_mode="Markdown",
        reply_markup=get_main_reply_keyboard(),
    )


async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Команда /profile: показывает, что бот запомнил о пользователе после перезапуска."""
    user_id = str(update.effective_user.id)
    user_info = users.get(user_id)

    if not user_info:
        await update.message.reply_text("Я тебя ещё не запомнил. Нажми /start!")
        return

    await update.message.reply_text(
        f"🧠 **Моя память о тебе (из users.json):**\n\n"
        f"👤 **Имя:** {user_info.get('name')}\n"
        f"📚 **Последняя тема:** {user_info.get('last_topic')}\n"
        f"🏆 **Правильных ответов:** {user_info.get('score', 0)}",
        parse_mode="Markdown",
    )


# --- НАЧАЛО ТРЕНИРОВКИ (ВЫБОР ПАРАМЕТРОВ) ---


async def start_training(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Шаг 1: Запрос класса."""
    ensure_user(update.effective_user)
    save_data()

    context.user_data.clear()
    context.user_data["difficulty"] = 1

    keyboard = [
        [InlineKeyboardButton(grade, callback_data=grade)]
        for grade in CURRICULUM.keys()
    ]
    keyboard.append(
        [InlineKeyboardButton("🤷‍♂️ Не знаю / Посоветуй сам", callback_data="auto_pick")]
    )

    await update.message.reply_text(
        "Выбери свой класс для подготовки:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
    return SELECT_GRADE


async def select_grade(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Шаг 2: Обработка класса и запрос четверти."""
    query = update.callback_query
    await query.answer()

    user_info = ensure_user(update.effective_user)

    if query.data == "auto_pick":
        recommended_grade = "8 класс"
        recommended_quarter = "2 четверть"
        recommended_topic = "Квадратные уравнения"

        context.user_data["grade"] = recommended_grade
        context.user_data["quarter"] = recommended_quarter
        context.user_data["topic"] = recommended_topic

        user_info["last_topic"] = recommended_topic
        save_data()

        await query.edit_message_text(
            f"Без проблем! Предлагаю начать с популярной базовой темы:\n"
            f"📌 **{recommended_grade}, {recommended_quarter} — «{recommended_topic}»**.\n\n"
            f"Выбери формат тренировки:",
            reply_markup=get_mode_keyboard(),
            parse_mode="Markdown",
        )
        return CHOOSE_MODE

    context.user_data["grade"] = query.data
    save_data()

    quarters = CURRICULUM[query.data].keys()
    keyboard = [[InlineKeyboardButton(q, callback_data=q)] for q in quarters]

    await query.edit_message_text(
        f"Выбран: **{query.data}**.\nТеперь выбери четверть:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )
    return SELECT_QUARTER


async def select_quarter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Шаг 3: Обработка четверти и запрос темы."""
    query = update.callback_query
    await query.answer()

    grade = context.user_data["grade"]
    quarter = query.data
    context.user_data["quarter"] = quarter

    topics = CURRICULUM[grade][quarter]
    keyboard = [[InlineKeyboardButton(t, callback_data=t)] for t in topics]
    keyboard.append(
        [InlineKeyboardButton("📚 Весь раздел (все темы)", callback_data="all_topics")]
    )

    await query.edit_message_text(
        f"Выбрано: **{grade}, {quarter}**.\nВыбери конкретную тему или весь раздел:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )
    return SELECT_TOPIC


async def select_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Шаг 4: Обработка темы и выбор режима."""
    query = update.callback_query
    await query.answer()

    topic = "Весь раздел" if query.data == "all_topics" else query.data
    context.user_data["topic"] = topic

    user_info = ensure_user(update.effective_user)
    user_info["last_topic"] = topic
    save_data()

    await query.edit_message_text(
        f"Отлично! Готовимся по теме: **{topic}**.\nКак будем тренироваться?",
        reply_markup=get_mode_keyboard(),
        parse_mode="Markdown",
    )
    return CHOOSE_MODE


def get_mode_keyboard() -> InlineKeyboardMarkup:
    """Кнопки выбора режима тренировки."""
    keyboard = [
        [InlineKeyboardButton("🎯 Мини-викторина (тест)", callback_data="mode_quiz")],
        [
            InlineKeyboardButton(
                "🧠 Каверзный вопрос (свой ответ)", callback_data="mode_tricky"
            )
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


# --- ЛОГИКА МИНИ-ВИКТОРИН ---


async def send_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отправка вопроса викторины."""
    query = update.callback_query
    await query.answer()

    ensure_user(update.effective_user)

    if query.data == "level_up":
        current_level = context.user_data.get("difficulty", 1)
        new_level = min(current_level + 1, 3)
        context.user_data["difficulty"] = new_level

    level = context.user_data.get("difficulty", 1)
    quiz_data = QUESTIONS_DB["quiz"][level]
    context.user_data["current_correct"] = quiz_data["correct"]

    options = quiz_data["options"].copy()
    random.shuffle(options)

    keyboard = [[InlineKeyboardButton(opt, callback_data=f"ans_{opt}")] for opt in options]

    await query.edit_message_text(
        f"🎯 **Мини-викторина** (Уровень сложности: {level}/3)\n"
        f"Тема: _{context.user_data.get('topic')}_\n\n"
        f"**Вопрос:** {quiz_data['question']}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )
    return QUIZ_ANSWER


async def handle_quiz_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Проверка ответа в викторине и сохранение счёта в users.json."""
    query = update.callback_query
    await query.answer()

    user_info = ensure_user(update.effective_user)
    user_answer = query.data.replace("ans_", "")
    correct_answer = context.user_data.get("current_correct")
    level = context.user_data.get("difficulty", 1)

    if user_answer == correct_answer:
        result_text = f"✅ **Верно!** Правильный ответ: `{correct_answer}`."
        user_info["score"] = user_info.get("score", 0) + 1
        save_data()
    else:
        result_text = (
            f"❌ **Неверно.** Ты выбрал: `{user_answer}`.\n"
            f"Правильный ответ: `{correct_answer}`."
        )

    keyboard = []
    if level < 3:
        keyboard.append(
            [
                InlineKeyboardButton(
                    "🔥 Повысить сложность", callback_data="level_up"
                )
            ]
        )
    keyboard.append(
        [
            InlineKeyboardButton(
                "🧠 Попробовать каверзный вопрос", callback_data="mode_tricky"
            )
        ]
    )
    keyboard.append(
        [InlineKeyboardButton("🏁 Завершить тренировку", callback_data="finish")]
    )

    await query.edit_message_text(
        f"{result_text}\n\nЧто делаем дальше?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )
    return CHOOSE_MODE


# --- ЛОГИКА КАВЕРЗНЫХ ВОПРОСОВ ---


async def send_tricky_question(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    """Отправка каверзного вопроса."""
    query = update.callback_query
    await query.answer()

    question_item = random.choice(QUESTIONS_DB["tricky"])
    context.user_data["tricky_item"] = question_item

    await query.edit_message_text(
        f"🧠 **Время подумать нестандартно!**\n\n"
        f"{question_item['question']}\n\n"
        f"✍️ _Напиши свой ответ сообщением ниже:_",
        parse_mode="Markdown",
    )
    return TRICKY_ANSWER


async def handle_tricky_answer(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    """Обработка текстового ответа на каверзный вопрос."""
    user_text = update.message.text
    question_item = context.user_data.get("tricky_item")

    response = (
        f"Твой ответ: «_{user_text}_».\n\n"
        f"💡 **Эталонный ответ:** {question_item['answer']}\n"
        f"_(Подсказка была: {question_item['hint']})_\n\n"
        f"Хочешь продолжить?"
    )

    keyboard = [
        [InlineKeyboardButton("🧠 Еще каверзный вопрос", callback_data="mode_tricky")],
        [InlineKeyboardButton("🎯 Вернуться к викторине", callback_data="mode_quiz")],
        [InlineKeyboardButton("🏁 Завершить", callback_data="finish")],
    ]

    await update.message.reply_text(
        response, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )
    return CHOOSE_MODE


# --- ЗАВЕРШЕНИЕ И ОТМЕНА ---


async def finish_training(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Завершение тренировки через кнопку."""
    query = update.callback_query
    await query.answer()

    await query.edit_message_text(
        "Отличная работа! 🎉 Чтобы начать заново, нажми /train."
    )
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена диалога командой /cancel."""
    await update.message.reply_text(
        "Действие прервано. Если захочешь начать тренировку — нажми /train.",
        reply_markup=get_main_reply_keyboard(),
    )
    return ConversationHandler.END


def main() -> None:
    """Запуск бота."""
    if not TOKEN:
        raise ValueError(
            "Не найден TOKEN. Создай файл .env рядом с my_bot.py со строкой TOKEN."
        )

    application = Application.builder().token(TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("train", start_training),
            CallbackQueryHandler(ask_feedback, pattern="^btn_feedback$"),
        ],
        states={
            SELECT_GRADE: [CallbackQueryHandler(select_grade)],
            SELECT_QUARTER: [CallbackQueryHandler(select_quarter)],
            SELECT_TOPIC: [CallbackQueryHandler(select_topic)],
            CHOOSE_MODE: [
                CallbackQueryHandler(send_quiz, pattern="^(mode_quiz|level_up)$"),
                CallbackQueryHandler(send_tricky_question, pattern="^mode_tricky$"),
                CallbackQueryHandler(finish_training, pattern="^finish$"),
            ],
            QUIZ_ANSWER: [CallbackQueryHandler(handle_quiz_answer, pattern="^ans_")],
            TRICKY_ANSWER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_tricky_answer)
            ],
            FEEDBACK: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_feedback)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(
        CallbackQueryHandler(show_skills_button, pattern="^btn_skills$")
    )
    application.add_handler(conv_handler)
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_reply_menu)
    )

    print("Бот успешно запущен...")
    application.run_polling()


if __name__ == "__main__":
    main()