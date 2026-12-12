#!/usr/bin/env python3
"""Сверить прямую ссылку Telegram с получателем и черновиком. Ввод JSON через stdin."""
import json
import re
import sys
from urllib.parse import parse_qs, urlsplit

LIMIT='Только проверка адреса. Открытие чата, право писать, появление черновика и отправка не проверены.'


def check(data):
    for field in ('href','username','text'):
        if not isinstance(data.get(field),str) or not data[field].strip():
            raise ValueError(f'Требуется непустая строка {field}')
    expected=data['username'].removeprefix('@').lower()
    if not re.fullmatch(r'[a-z0-9_]+',expected):
        raise ValueError('Указать ожидаемое имя пользователя без ссылки.')
    raw=data['href']
    if re.search(r'[\s\\#]|%(?![0-9A-Fa-f]{2})',raw):
        raise ValueError('Проверить экранирование ссылки, пробелов, знаков # и %.')
    url=urlsplit(raw)
    params=parse_qs(url.query,keep_blank_values=True,errors='strict',max_num_fields=16)
    host=url.netloc.lower()
    if url.scheme=='https' and host in ('t.me','telegram.me'):
        if not re.fullmatch(r'/[a-zA-Z0-9_]+/?',url.path):
            raise ValueError('Нужна прямая ссылка на имя. Ссылка «Поделиться» предлагает выбор чата.')
        target=url.path.strip('/')
    elif url.scheme=='tg' and host=='resolve' and not url.path:
        names=params.pop('domain',[])
        if len(names)!=1:
            raise ValueError('Указать получателя ровно один раз.')
        target=names[0]
    else:
        raise ValueError('Поддерживаются только прямые ссылки https://t.me/имя или tg://resolve.')
    errors=[]
    if target.lower()!=expected:errors.append('Получатель отличается от ожидаемого.')
    if 'profile' in params:errors.append('Параметр profile открывает профиль.')
    if set(params)-{'profile','text'}:errors.append('Есть дополнительные параметры. Проверить тип ссылки и экранирование &.')
    if params.get('text')!=[data['text']]:
        errors.append('Нужен один параметр text с точным текстом после декодирования.')
    return {'status':'ошибка' if errors else 'пройдено','errors':errors,'limits':LIMIT}


if __name__=='__main__':
    try:
        data=json.load(sys.stdin)
        if not isinstance(data,dict):raise ValueError('Нужен объект JSON.')
        report=check(data)
    except (ValueError,TypeError) as error:
        report={'status':'не проверено','errors':[str(error)],'limits':LIMIT}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['status']=='пройдено' else 1)
