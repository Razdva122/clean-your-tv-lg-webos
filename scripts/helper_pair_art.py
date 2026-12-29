"""Draw the native manual setup panel using the product font at build time."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont


def assets(root):
    font = str(root / 'launcher/fonts/NotoSans.ttf')
    heading, body = [ImageFont.truetype(font, size) for size in (42, 23)]
    languages = {
        'ru': ('Настройка Home Helper', 'Сопряжение с этим телевизором', [
            ('Проверяем защищённое хранилище…', '', ''),
            ('Первое согласие включает автозапуск. Повторное сопряжение', 'сохраняет ваш выбор после «Остановить».', 'Сопрячь с телевизором'),
            ('Подтвердите запрос в системном окне LG.', '', ''),
            ('Сопряжение не завершено.', 'Можно повторить запрос или выйти кнопкой «Назад».', 'Попробовать снова'),
            ('Хранилище Helper недоступно.', 'Для выхода нажмите «Назад».', '')]),
        'en': ('Home Helper setup', 'Pair with this TV', [
            ('Checking secure storage…', '', ''),
            ('First approval enables automatic startup. Pairing again', 'preserves your choice after Stop.', 'Pair with this TV'),
            ('Confirm the request in the LG dialog.', '', ''),
            ('Pairing did not complete.', 'Try again or press Back to leave.', 'Try again'),
            ('Helper storage is unavailable.', 'Press Back to leave.', '')])}
    files = {}
    for lang, (title, subtitle, rows) in languages.items():
        image = Image.new('RGB', (960, 125 + 146 * len(rows)), '#191a1f')
        draw = ImageDraw.Draw(image)
        draw.text((64, 0), title, font=heading, fill='white')
        draw.text((66, 65), subtitle, font=body, fill='#c3c5cd')
        for i, (first, second, button) in enumerate(rows):
            y = 125 + 146 * i
            draw.text((64, y), first, font=body, fill='white')
            draw.text((64, y + 32), second, font=body, fill='white')
            if button:
                draw.rounded_rectangle((64, y+85, 599, y+140), radius=9, fill='#e7e9f5')
                draw.text((86, y+94), 'OK   '+button, font=body, fill='#17191d')
        stream = BytesIO()
        image.save(stream, format='BMP')
        files['pair-'+lang+'.bmp'] = stream.getvalue()
    return files


def reviewed_assets(root):
    """Use the accepted panels for Homebrew and its desktop reference.

    Font rasterization differs across build hosts. For text or layout changes,
    regenerate both gzip files from assets(root) with mtime=0 and review them
    together with the affected packages.
    """
    import gzip
    folder = root / 'assets/helper-pair'
    return {name: gzip.decompress((folder / (name + '.gz')).read_bytes())
            for name in ('pair-en.bmp', 'pair-ru.bmp')}
