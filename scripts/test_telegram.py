"""Обезличенные ссылки без сети."""
import unittest
from urllib.parse import quote
from check_telegram import check

class TelegramChecks(unittest.TestCase):
    def setUp(self):
        self.text='Нужна консультация + расчёт\nА & Б #3'
        self.payload=dict(username='@Demo_chat',text=self.text)
        self.param='text='+quote(self.text,safe='')
        self.link='https://t.me/demo_chat?'+self.param

    def test_direct(self):
        for href in (self.link,'tg://resolve?domain=demo_chat&'+self.param):
            self.assertEqual(check(dict(self.payload,href=href))['status'],'пройдено')

    def test_draft_and_recipient(self):
        for href in (self.link.replace('demo_chat','other'),self.link+'&profile',
                     self.link+'&text=again',self.link.replace('%2B','+'),
                     self.link.replace('%26','&'),self.link.replace('%0A',''),
                     self.link.replace('%23','%2523'),'https://t.me/demo_chat'):
            with self.subTest(link=href):
                self.assertEqual(check(dict(self.payload,href=href))['status'],'ошибка')

    def test_unsupported(self):
        for href in ('https://t.me/share/url?'+self.param,'https://t.me@other.test/demo_chat',
                     'https://t.me/demo_chat?text=%FF',self.link+'#a','tg://resolve?domain=x&domain=y'):
            with self.assertRaises(ValueError):check(dict(self.payload,href=href))

if __name__=='__main__':unittest.main()
