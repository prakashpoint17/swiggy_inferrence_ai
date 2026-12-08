
import asyncio
import html
import os
import re

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from app.agents.graph import agent


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


# --------------------------------------------------
# MARKDOWN / TELEGRAM FORMATTERS
# --------------------------------------------------

def format_inline_markdown(text: str) -> str:
    """Convert basic Markdown formatting into Telegram HTML."""

    text = html.escape(text)

    # Bold: **text**
    text = re.sub(
        r"\*\*(.*?)\*\*",
        r"<b>\1</b>",
        text
    )

    # Italic: *text*
    text = re.sub(
        r"(?<!\*)\*(?!\*)(.*?)\*(?!\*)",
        r"<i>\1</i>",
        text
    )

    return text


def is_table_separator(line: str) -> bool:
    """Identify Markdown table separator rows."""

    return bool(
        re.match(
            r"^\s*\|?[\s:|-]+\|?\s*$",
            line
        )
        and "-" in line
    )


def format_telegram_answer(text: str) -> str:
    """
    Format the AI answer:
    - Markdown headings to bold headings
    - Markdown bullets to Telegram bullets
    - Markdown tables to mobile-friendly fields
    - Preserve paragraph spacing
    """

    lines = text.splitlines()
    formatted_lines = []

    i = 0

    while i < len(lines):
        line = lines[i].strip()

        # Skip horizontal separators
        if line == "---":
            formatted_lines.append("")
            i += 1
            continue

        # Preserve paragraph spacing
        if not line:
            formatted_lines.append("")
            i += 1
            continue

        # ------------------------------------------
        # Markdown table conversion
        # ------------------------------------------

        if (
            "|" in line
            and i + 1 < len(lines)
            and is_table_separator(lines[i + 1])
        ):
            headers = [
                cell.strip()
                for cell in line.strip("|").split("|")
            ]

            i += 2

            while i < len(lines) and "|" in lines[i]:
                cells = [
                    cell.strip()
                    for cell in lines[i].strip().strip("|").split("|")
                ]

                if not any(cells):
                    i += 1
                    continue

                formatted_lines.append("")
                formatted_lines.append("<b>📌 Result</b>")

                for header, value in zip(headers, cells):
                    if not value or re.match(r"^[-:]+$", value):
                        continue

                    formatted_lines.append(
                        f"<b>{format_inline_markdown(header)}:</b> "
                        f"{format_inline_markdown(value)}"
                    )

                i += 1

            formatted_lines.append("")
            continue

        # ------------------------------------------
        # Markdown headings
        # ------------------------------------------

        if line.startswith("#"):
            heading = re.sub(r"^#+\s*", "", line)

            formatted_lines.extend([
                "",
                f"<b>🔹 {format_inline_markdown(heading)}</b>",
                ""
            ])

            i += 1
            continue

        # ------------------------------------------
        # Markdown bullets
        # ------------------------------------------

        if line.startswith(("* ", "- ")):
            line = "• " + line[2:]

        elif re.match(r"^\d+\.\s+", line):
            # Keep numbered lists readable
            pass

        formatted_lines.append(
            format_inline_markdown(line)
        )

        i += 1

    formatted = "\n".join(formatted_lines)

    # Reduce excessive blank lines
    formatted = re.sub(
        r"\n{3,}",
        "\n\n",
        formatted
    )

    return formatted.strip()


def format_result_rows(rows: list) -> str:
    """Format SQL rows as compact mobile-friendly result cards."""

    if not rows:
        return ""

    result_lines = [
        "",
        "",
        "📊 <b>Query Results</b>",
        f"<i>{len(rows)} rows retrieved</i>",
        ""
    ]

    for index, row in enumerate(rows[:5], start=1):
        result_lines.append(
            f"<b>📌 Result {index}</b>"
        )

        if isinstance(row, dict):
            for column, value in row.items():
                column = html.escape(str(column))

                if value is None:
                    value = "NULL"
                else:
                    value = str(value)

                value = html.escape(value)

                result_lines.append(
                    f"<b>{column}:</b> {value}"
                )

        else:
            result_lines.append(
                html.escape(str(row))
            )

        result_lines.append("")

    if len(rows) > 5:
        result_lines.append(
            f"<i>Showing 5 of {len(rows)} rows.</i>"
        )

    return "\n".join(result_lines)


# --------------------------------------------------
# TELEGRAM COMMANDS
# --------------------------------------------------

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.message.reply_text(
        "🍽️ <b>Swiggy Insight AI</b>\n\n"
        "I'm online and ready to analyze your Swiggy data.\n\n"
        "Ask me a business question to get insights "
        "and query results.",
        parse_mode=ParseMode.HTML
    )


# --------------------------------------------------
# MESSAGE HANDLER
# --------------------------------------------------

async def echo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not update.message or not update.message.text:
        return

    question = update.message.text.strip()

    if not question:
        return

    # Initial status message
    status = await update.message.reply_text(
        "🔍 Analyzing your question..."
    )

    initial_state = {
        "question": question,
        "schema": {},
        "sql": "",
        "results": {},
        "answer": "",
        "error": "",
        "retry_count": 0,
        "chat_history": [],
    }

    config = {
        "configurable": {
            "thread_id": str(update.effective_chat.id)
        }
    }

    try:
        # Run existing LangGraph agent
        result = await asyncio.to_thread(
            agent.invoke,
            initial_state,
            config=config,
        )

        answer = result.get(
            "answer",
            "No answer generated."
        )

        result_data = result.get("results") or {}
        rows = result_data.get("rows", [])

        # Format business answer
        formatted_answer = format_telegram_answer(answer)

        # Format SQL result rows
        formatted_results = format_result_rows(rows)

        # Combine into ONE Telegram message
        response = (
            "💡 <b>Business Answer</b>\n\n"
            f"{formatted_answer}"
            f"{formatted_results}"
        )

        # Telegram message limit: 4096 characters
        if len(response) > 4000:
            response = response[:3900]
            response += "\n\n<i>Response shortened.</i>"

        # Edit the analyzing message instead of sending
        # multiple separate messages
        await status.edit_text(
            response,
            parse_mode=ParseMode.HTML
        )

    except Exception as error:
        print(f"[TELEGRAM ERROR] {error}")

        await status.edit_text(
            "⚠️ Something went wrong while processing "
            "your question. Please try again."
        )


# --------------------------------------------------
# BOT INITIALIZATION
# --------------------------------------------------

def main():
    if not TOKEN:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN is missing from .env"
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            echo
        )
    )

    print("Telegram bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()
