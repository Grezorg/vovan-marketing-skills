"""Регрессии команд и экономики без сетевых обращений."""
from pathlib import Path
import json
import runpy
from ads import generate, plan, report

root = Path(__file__).resolve().parents[1]
route = runpy.run_path(str(root/'scripts/os.py'))['route']
commands = json.loads((root/'references/commands.json').read_text(encoding='utf-8'))['commands']
system = json.loads((root/'references/system.json').read_text(encoding='utf-8'))
assert len(commands) == system['counts']['commands']
for name in 'директ аудит-рекламы креативы конверсия окупаемость конкуренты отчёт-клиенту оптимизация отчет-клиенту'.split():
    result = route('/'+name+' для сайта, не запускай рекламу')
    assert result['primary'] == 'marketing' and result['excluded_clauses'], result
    assert result['module_paths'][0] == 'references/extensions/direct.md'
    assert all((root/p).is_file() for p in result['module_paths'])
assert 'references/extensions/direct.md' not in route('Объясни слово «/директ»')['module_paths']
samples = root/'examples/ads'
assert '1 000 | 500 | 20 | 10 | 10 000' in generate('plan', samples/'plan.csv')
assert 'Итого | 30 000 | 20 000 | 500 | 714,29 | 1 000 | 10 000 | 100' in generate('report', samples/'report.csv')
row = ['Месяц','Поиск','0','0','','0','','0','','','0','','']
assert 'нет данных' in report([row]) and 'Нельзя оценить' in report([row])
assert 'Нельзя оценить' in report([row, ['Месяц','Сети']+['1']*11])
for func, data in [(report,[row,row]),(report,[row[:-1]+['NaN']]),
                   (plan,[['A','10','0','10','10','0']]),
                   (plan,[['A','10','1','101','10','0']])]:
    try:
        func(data)
    except ValueError:
        continue
    raise AssertionError(data)
print('Маршруты рекламы, ограничения, сценарии и сводка проверены.')
