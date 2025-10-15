import asyncio
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from polygon import RESTClient
from config import TOKEN, Poly_Key
import logging
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=TOKEN)
dp = Dispatcher()
client = RESTClient(Poly_Key)


# 1. Получение агрегированных данных (исторические данные)
def get_aggregates(ticker: str):
    try:
        # Используем даты за последнюю неделю
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)

        aggs = []
        for a in client.list_aggs(
                ticker=ticker,
                multiplier=1,
                timespan="day",
                from_=start_date.strftime("%Y-%m-%d"),
                to=end_date.strftime("%Y-%m-%d"),
                limit=5
        ):
            aggs.append(a)
        return aggs
    except Exception as e:
        logger.error(f"Ошибка получения исторических данных для {ticker}: {e}")
        return None


# 2. Получение справочной информации о тикере
def get_ticker_details(ticker: str):
    try:
        details = client.get_ticker_details(ticker=ticker)
        return details
    except Exception as e:
        logger.error(f"Ошибка получения информации о компании {ticker}: {e}")
        return None


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "📊 Привет! Я финансовый бот с работающими командами:\n\n"
        "/aggs [тикер] - исторические данные за неделю\n"
        "/details [тикер] - информация о компании\n\n"
        "🔍 Примеры:\n"
        "/aggs AAPL\n"
        "/details TSLA\n\n"
        "💡 Популярные тикеры: AAPL, TSLA, MSFT, GOOGL, AMZN"
    )


@dp.message(Command("aggs"))
async def cmd_aggs(message: Message):
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Укажите тикер: /aggs AAPL")
            return

        ticker = parts[1].upper()
        await message.answer(f"⏳ Загружаю исторические данные для {ticker}...")

        aggs = get_aggregates(ticker)

        if not aggs:
            await message.answer(f"❌ Не удалось получить данные по {ticker}. Проверьте тикер и попробуйте позже.")
            return

        response = f"📈 Исторические данные {ticker} (последние 5 дней):\n\n"
        for agg in aggs:
            if hasattr(agg, 'timestamp'):
                date = datetime.fromtimestamp(agg.timestamp / 1000).strftime('%Y-%m-%d')
                open_price = getattr(agg, 'open', 'N/A')
                close_price = getattr(agg, 'close', 'N/A')
                volume = getattr(agg, 'volume', 'N/A')

                # Определяем тренд
                trend = "🟢" if close_price > open_price else "🔴" if close_price < open_price else "⚪"

                response += f"{trend} {date}:\n"
                response += f"   Открытие: ${open_price}\n"
                response += f"   Закрытие: ${close_price}\n"
                response += f"   Объем: {volume:,.0f}\n\n"
            else:
                response += f"Данные: {agg}\n"

        await message.answer(response)

    except Exception as e:
        logger.error(f"Ошибка в cmd_aggs: {e}")
        await message.answer("❌ Произошла ошибка при обработке запроса")


@dp.message(Command("details"))
async def cmd_details(message: Message):
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Укажите тикер: /details AAPL")
            return

        ticker = parts[1].upper()
        await message.answer(f"⏳ Загружаю информацию о {ticker}...")

        details = get_ticker_details(ticker)

        if details is None:
            await message.answer(f"❌ Не удалось получить информацию по {ticker}. Проверьте тикер и попробуйте позже.")
            return

        response = f"🏢 Информация о {ticker}:\n\n"

        if hasattr(details, 'results'):
            results = details.results
            if hasattr(results, 'name'):
                response += f"📛 Название: {results.name}\n"
            if hasattr(results, 'market_cap'):
                market_cap = results.market_cap
                if market_cap > 1e9:
                    market_cap_str = f"{market_cap / 1e9:.2f} млрд"
                elif market_cap > 1e6:
                    market_cap_str = f"{market_cap / 1e6:.2f} млн"
                else:
                    market_cap_str = f"{market_cap:,.0f}"
                response += f"💰 Рыночная капитализация: ${market_cap_str}\n"
            if hasattr(results, 'total_employees'):
                response += f"👥 Количество сотрудников: {results.total_employees:,}\n"
            if hasattr(results, 'description'):
                desc = results.description
                if len(desc) > 200:
                    desc = desc[:200] + "..."
                response += f"📝 Описание: {desc}\n"

        elif hasattr(details, 'name'):
            response += f"📛 Название: {details.name}\n"
            if hasattr(details, 'market_cap'):
                market_cap = details.market_cap
                if market_cap > 1e9:
                    market_cap_str = f"{market_cap / 1e9:.2f} млрд"
                else:
                    market_cap_str = f"{market_cap:,.0f}"
                response += f"💰 Рыночная капитализация: ${market_cap_str}\n"
            if hasattr(details, 'total_employees'):
                response += f"👥 Количество сотрудников: {details.total_employees:,}\n"

        await message.answer(response)

    except Exception as e:
        logger.error(f"Ошибка в cmd_details: {e}")
        await message.answer("❌ Произошла ошибка при обработке запроса")


# Обработчик для любых других сообщений
@dp.message()
async def other_messages(message: Message):
    await message.answer(
        "🤖 Используйте команды:\n"
        "/aggs [тикер] - исторические данные\n"
        "/details [тикер] - информация о компании\n\n"
        "Пример: /aggs AAPL"
    )


async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == '__main__':
    try:
        print("✅ Бот запущен с работающими командами /aggs и /details")
        asyncio.run(main())
    except KeyboardInterrupt:
        print("⏹️ Бот остановлен")
    except Exception as e:
        logger.error(f"❌ Ошибка запуска бота: {e}")