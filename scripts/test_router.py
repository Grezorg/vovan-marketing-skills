#!/usr/bin/env python3
"""Регрессии выбора результата, отрицаний и команд."""
import importlib.util,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('router',ROOT/'scripts/os.py')
router=importlib.util.module_from_spec(spec);spec.loader.exec_module(router)

class RoutingChecks(unittest.TestCase):
    def test_method_is_not_the_result(self):
        for query in ('Проверь сайт по нашей системе и скажи, что улучшить',
                      'По Vovan OS проверь лендинг на телефоне',
                      'Проверь сайт с помощью нашей системы',
                      'Исправь кнопку на сайте по Вован ОС'):
            with self.subTest(query=query):
                result=router.route(query)
                self.assertEqual(result['primary'],'sites')
                self.assertNotIn('skill-management',result['supporting'])
                self.assertIn('references/modules/ru-webapp-testing.md',result['module_paths'])
        for query in ('Проверь нашу систему для сайтов','Обнови Vovan OS для проверки лендингов'):
            self.assertEqual(router.route(query)['primary'],'skill-management')

    def test_installation_on_a_service_site_is_not_video_editing(self):
        for query in ('Проверь сайт АБ Монтаж и кнопку Telegram на телефоне',
                      'Проверь сайт компании Монтаж', 'Собери лендинг для монтажа кровли',
                      'Проверь сайт Север Монтаж по нашей системе'):
            with self.subTest(query=query):
                result=router.route(query)
                self.assertEqual(result['primary'],'sites')
                self.assertNotIn('media',result['supporting'])
                self.assertNotIn('references/modules/ru-media-editing.md',result['module_paths'])
        for query in ('Сделай монтаж ролика для сайта','Смонтируй видео для лендинга'):
            self.assertEqual(router.route(query)['primary'],'media')
        mixed=router.route('Проверь сайт и сделай монтаж видео для обложки')
        self.assertIn('references/modules/ru-media-editing.md',mixed['module_paths'])

    def test_audit_cases(self):
        for case in json.loads((ROOT/'evals/routing-audit.json').read_text(encoding='utf-8')):
            with self.subTest(query=case['query']):
                self.assertEqual(router.route(case['query'])['primary'],case['expected'])
    def test_paraphrases_and_restrictions(self):
        cases=[
            ('Собери лендинг с карточками товара','sites'),
            ('Напиши пост о создании сайтов','marketing'),
            ('Сделай видео о создании Telegram-бота','media'),
            ('Создай бота для публикации постов','software'),
            ('Подготовь презентацию с фотографиями','documents'),
            ('Найди примеры лендингов','research'),
            ('Сравни видеогенераторы','research'),
            ('Не публикуй видео, подготовь пост','marketing'),
            ('Не надо видео сделай пост','marketing'),
            ('Напиши текст напоминания','marketing'),
            ('Каждый день проверяй заявки','automations'),
            ('Не напоминай завтра, нарисуй баннер','media'),
            ('Сделай баннер с текстом «напомни завтра»','media'),
            ('Покажи мои проекты','memory'),
            ('Проверь подключения','integrations'),
            ('Быстрый старт','dispatcher'),
            ('Покажи фактические затраты','context-budget'),
        ]
        for query,expected in cases:
            with self.subTest(query=query):self.assertEqual(router.route(query)['primary'],expected)
    def test_workflows(self):
        cases=[
            ('Разбери видео с рекламой, где пропадает звук?', 'media','media-editing'),
            ('Смонтируй ролик из трёх видео, ляпы заглуши', 'media','media-editing'),
            ('Не обрезай нужные фразы, заглуши оговорки', 'media','media-editing'),
            ('Проверь MP4 со звуком', 'media','media-editing'),
            ('Проанализируй аудиозапись и выдели главное', 'media','media-editing'),
            ('Сделай видеоурок с озвучкой для 7 класса', 'media','storyboard'),
            ('Сделай из этого видео пост для ВК', 'marketing','social'),
            ('Подготовь из записи встречи документ в Word','documents','document-check'),
            ('Проверь кнопку Telegram на телефоне','sites','webapp-testing'),
            ('Найди почему на сайте не работает кнопка','sites','webapp-testing'),
            ('Проверь сайт на телефоне и исправь ошибки','sites','webapp-testing'),
            ('Собери лендинг с квизом','sites','webapp-testing'),
            ('Проверь мобильную версию лендинга','sites','webapp-testing'),
            ('Продолжай','memory',None),
            ('Продолжи с последнего проверенного шага','memory',None),
            ('Обнови Vovan OS','skill-management',None),
            ('Найди видео на YouTube о ремонте','research',None),
            ('Напиши пост об обработке аудио','marketing','social'),
            ('Проверь кнопку в Telegram-боте','software','python-bot'),
            ('Сравни редакторы видео','research',None),
        ]
        for query,domain,module in cases:
            with self.subTest(query=query):
                result=router.route(query)
                self.assertEqual(result['primary'],domain)
                if module:
                    self.assertIn('references/modules/ru-'+module+'.md',result['module_paths'])
                if domain=='sites':
                    self.assertNotIn('software',result['supporting'])
    def test_multi_step_and_ambiguous_sources(self):
        for query,domain,module in [
            ('Посмотри эту запись и сделай по ней пост','marketing','social'),
            ('Разбери видео, сделай лендинг для этой услуги','sites','webapp-testing'),
            ('Сделай из нескольких видео один ролик','media','media-editing'),
            ('Проверь запись в базе данных','software','database'),
            ('Проверь мобильную кнопку Telegram с текстом заявки','sites','webapp-testing'),
            ('Проверь, что Telegram открывается с текстом','sites','webapp-testing'),
            ('Проверь ссылку на Telegram с текстом','sites','webapp-testing'),
        ]:
            with self.subTest(query=query):
                result=router.route(query)
                self.assertEqual(result['primary'],domain)
                self.assertIn('references/modules/ru-'+module+'.md',result['module_paths'])
                if query.startswith(('Посмотри','Разбери')):
                    self.assertIn('references/modules/ru-media-editing.md',result['module_paths'])
    def test_continuation_in_context(self):
        for query in ('Вован OS продолжай','Vovan OS: продолжай','Хорошо, давай продолжим с проверки','Продолжай работу над сайтом, но не публикуй'):
            with self.subTest(query=query):
                self.assertEqual(router.route(query)['primary'],'memory')
        self.assertEqual(router.route('Ваган ОС, сделай видео с озвучкой')['primary'],'media')
    def test_attachment_is_input(self):
        result=router.route('Сделай из этого видео пост для ВК')
        self.assertIn('references/modules/ru-media-editing.md',result['module_paths'])
        self.assertNotIn('references/modules/ru-storyboard.md',result['module_paths'])
    def test_edit_without_publishing(self):
        result=router.route('Смонтируй ролик и не публикуй его')
        self.assertEqual(result['primary'],'media')
        self.assertTrue(any('не публикуй' in x for x in result['excluded_clauses']))
    def test_paths_exist(self):
        for case in json.loads((ROOT/'evals/routing-audit.json').read_text(encoding='utf-8')):
            result=router.route(case['query'])
            self.assertLessEqual(len(result['supporting']),3)
            self.assertTrue(result['needs_semantic_check'])
            for path in result['core_paths']+result['module_paths']:
                self.assertTrue((ROOT/path).is_file(),path)
    def test_arena_explicit_only(self):
        self.assertEqual(router.route('Арена 3: сделай пост')['module_paths'][0],'references/extensions/arena-3.md')
        self.assertNotIn('references/extensions/arena-3.md',router.route('Объясни что такое Арена 3')['module_paths'])
    def test_only_prohibition(self):
        self.assertEqual(router.route('Не публикуй и не напоминай')['primary'],'dispatcher')
    def test_command_routes(self):
        commands=json.loads((ROOT/'references/commands.json').read_text(encoding='utf-8'))['commands']
        for command in commands:
            if command['say'].startswith('Арена 3'):continue
            with self.subTest(command=command['say']):
                self.assertEqual(router.route(command['say'])['primary'],command['core'])
if __name__=='__main__':unittest.main()

