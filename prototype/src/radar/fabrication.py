"""Проверка выдумок: суммы, даты, тип события и эмитент в объяснении должны быть в источнике."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {"января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6,
          "июля": 7, "августа": 8, "сентября": 9, "октября": 10, "ноября": 11,
          "декабря": 12}
_DATE_NUM = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
_DATE_WORD = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})")
_AMOUNT = re.compile(
    r"(\d[\d\s ]*(?:[.,]\d+)?)\s*(млрд|млн|тыс|руб|₽|р\.)", re.I)
_MULT = {"млрд": Decimal(10) ** 9, "млн": Decimal(10) ** 6, "тыс": Decimal(1000)}

# B4: чтобы подтвердить ЗАЯВЛЕННЫЙ тип события, в ИСТОЧНИКЕ должна найтись
# соответствующая формулировка. Иначе тип мог быть выдуман моделью.
_EVENT_EVIDENCE = {
    "technical_default": r"техническ\w* дефолт",
    "payment_default": r"не исполнил|не выплатил|не произв[её]л\w*|не произвед\w+|неисполнени",
    "payment_delay": r"задержк|задержив|перенос\w* выплат",
    "bankruptcy": r"банкротств|о намерении обратиться в арбитражн|заявлен\w+ иск",
    "covenant_breach": r"нарушен\w+ ковенант|ковенант\w+ наруш",
    "price_drop": r"снижени\w+ цен|просадк\w+ цен|цена облигаци\w+ сниз",
    "offer": r"оферт",
    "rating_action": r"рейтинг",
    "management_change": r"смен\w+ (генерального|руководител)|назначен\w+ нов",
    "terms_change": r"изменени\w+ условий|изменени\w+ параметров",
    "major_deal": r"существенн\w+ сделк|крупн\w+ сделк",
}

_LEGAL_FORM = re.compile(
    r"^(АО|ПАО|ЗАО|ОАО|ООО|ППК|МКПАО|НАО|АНО|АКБ|Банк)\s+", re.I)


def _issuer_core(name: str) -> str:
    """Ядро названия эмитента без орг-правовой формы и кавычек, для сверки."""
    s = (name or "").strip()
    s = _LEGAL_FORM.sub("", s)
    s = s.replace("«", "").replace("»", "").replace('"', "").strip()
    return s



def find_dates(text: str) -> list[tuple[int, str]]:
    """[(позиция, ISO-дата)] в порядке появления."""
    found = []
    for m in _DATE_NUM.finditer(text):
        found.append((m.start(), (int(m[1]), int(m[2]), int(m[3]))))
    for m in _DATE_WORD.finditer(text):
        found.append((m.start(), (int(m[1]), MONTHS[m[2]], int(m[3]))))
    res = []
    for pos, (d, mo, y) in sorted(found):
        try:
            res.append((pos, date(y, mo, d).isoformat()))
        except ValueError:
            res.append((pos, f"invalid:{d}.{mo}.{y}"))
    return res


def find_amounts(text: str) -> set[Decimal]:
    # сначала убираем даты, чтобы числа из них не считались суммами
    clean = _DATE_WORD.sub(" ", _DATE_NUM.sub(" ", text))
    out = set()
    for m in _AMOUNT.finditer(clean):
        raw = re.sub(r"[\s ]", "", m[1]).replace(",", ".")
        try:
            val = Decimal(raw)
        except InvalidOperation:
            continue
        out.add(val * _MULT.get(m[2].lower(), Decimal(1)))
    return out


def check_fabrications(explanation: str, source_text: str,
                       event_type: str | None = None,
                       issuer: str | None = None) -> list[str]:
    """Список замечаний; пусто = всё подтверждено источником.

    Проверяем: даты, суммы, заявленный тип события и упомянутого эмитента.
    Новые аргументы ``event_type``/``issuer`` необязательны (обратная совместимость).
    """
    issues = []
    src_dates = {d for _, d in find_dates(source_text)}
    for _, d in find_dates(explanation):
        if d not in src_dates:
            issues.append(f"дата {d} не найдена в источнике")
    src_amounts = find_amounts(source_text)
    for a in sorted(find_amounts(explanation)):
        if a not in src_amounts:
            issues.append(f"сумма {a} не найдена в источнике")
    # B4: тип события должен подтверждаться формулировкой в источнике
    if event_type and event_type in _EVENT_EVIDENCE:
        if not re.search(_EVENT_EVIDENCE[event_type], source_text or "", re.I):
            issues.append(f"тип события «{event_type}» не подтверждён источником")
    # B4: эмитент, названный в объяснении, должен быть в источнике
    core = _issuer_core(issuer or "")
    if core and core.lower() in (explanation or "").lower():
        if core.lower() not in (source_text or "").lower():
            issues.append(f"эмитент «{core}» упомянут в объяснении, но не найден в источнике")
    return issues
