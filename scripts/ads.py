"""Локальная сводка рекламы в рублях из агрегированных данных CSV."""
import argparse
import csv
from decimal import Decimal as D, InvalidOperation
from pathlib import Path

PLAN = 'Сценарий;Бюджет;Цена обращения;Оплата %;Маржа на клиента;Желаемый остаток'
REPORT = 'Период;Источник;Расход;Клики;Посетители;Звонки;Сообщения;Обращения;Записи;Визиты;Клиенты;Выручка;Маржа'


def number(raw, required=False, integer=False, signed=False):
    if not raw.strip() and not required:
        return None
    try:
        n = D(raw.strip().replace(',', '.'))
    except InvalidOperation:
        raise ValueError('Некорректное число или пропуск обязательного значения')
    if not n.is_finite() or (not signed and n < 0) or (integer and n != int(n)):
        raise ValueError('Проверьте знак, тип и величину числа')
    return n


def fmt(n):
    if n is None:
        return 'нет данных'
    return f'{n:,.2f}'.replace(',', ' ').replace('.', ',').removesuffix(',00')


def ratio(a, b):
    return a / b if a is not None and b else None


def table(header, rows):
    def line(row):
        return '| ' + ' | '.join(str(x).replace('|', '\\|') for x in row) + ' |'
    return '\n'.join([line(header), line(['---'] * len(header)), *map(line, rows)])


def plan(rows):
    out = []
    for name, *raw in rows:
        budget, price, pct, margin, keep = [number(x, True) for x in raw]
        if pct > 100 or not price or keep > margin:
            raise ValueError('Проверьте долю оплат, цену обращения и желаемый остаток')
        leads = budget / price
        clients = leads * pct / 100
        out.append([name, *map(fmt, [budget, price, pct, margin, keep, margin*pct/100,
                                    (margin-keep)*pct/100, leads, clients, clients*margin-budget])])
    return '# Сценарии рекламы, ₽\n\n' + table(PLAN.split(';') + [
        'Предел за обращение', 'Цель за обращение', 'Обращения', 'Клиенты', 'Маржа после рекламы'], out
    ) + '\n\nДробные значения отражают ожидание. Расчёт предполагает полное расходование бюджета и достаточное число свободных мест.'


def report(rows):
    if len({r[0] for r in rows}) != 1 or len({r[1] for r in rows}) != len(rows):
        raise ValueError('Укажите один период и уникальные источники')
    data = [[number(x, integer=1 <= i <= 8, signed=i == 10)
             for i, x in enumerate(r[2:])] for r in rows]
    totals = [sum(col) if None not in col else None for col in zip(*data)]
    if len(data) > 1:
        totals[2] = None  # один посетитель мог прийти из нескольких источников
    labels = [r[1] for r in rows] + ['Итого']
    base, result = [], []
    for name, row in zip(labels, data + [totals]):
        spend, clicks, visitors, calls, messages, leads, bookings, visits, clients, sales, margin = row
        net = margin-spend if None not in (margin, spend) else None
        roi = ratio(net, spend)
        base.append([name, *map(fmt, row[:9])])
        result.append([name, *map(fmt, [sales, margin, ratio(spend, leads), ratio(spend, bookings),
                                        ratio(spend, clients), net, None if roi is None else roi*100])])
    note = 'Нельзя оценить окупаемость без полных данных о расходах и марже или при нулевом расходе.'
    if totals[0] and totals[-1] is not None:
        note = 'Маржа после рекламы за период ' + fmt(totals[-1]-totals[0]) + ' ₽. Постоянные расходы не учтены.'
    if totals[8] == 0:
        note += ' Оплативших клиентов нет. Проверьте задержку оплат и учёт обращений.'
    return (f'# Результаты рекламы за период {rows[0][0]}\n\n{note}\n\n' +
            table(REPORT.split(';')[1:11], base) + '\n\n## Экономика, ₽\n\n' +
            table(['Источник','Выручка','Маржа','За обращение','За запись','За клиента',
                   'После рекламы','ROMI %'], result) +
            '\n\nОбращения считаются отдельно после исключения повторов. Посетители по разным источникам не складываются. При делении на ноль показатель недоступен.')


def generate(mode, path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        header, *rows = [list(map(str.strip, r)) for r in csv.reader(f, delimiter=';') if r]
    schema = PLAN if mode == 'plan' else REPORT
    if header != schema.split(';') or not rows or any(len(r) != len(header) or
            not all(r[:1 if mode == 'plan' else 2]) for r in rows):
        raise ValueError('Проверьте заголовок, строки и разделители по образцу CSV')
    return (plan if mode == 'plan' else report)(rows) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['plan','report'])
    parser.add_argument('input', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        text = generate(args.mode, args.input)
        if args.out:
            with args.out.open('x', encoding='utf-8') as f:
                f.write(text)
        else:
            print(text)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
